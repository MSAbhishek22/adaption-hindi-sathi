#!/usr/bin/env python3
"""Stage 3: before/after evaluation.

Part 1 (deterministic, no model): size, word counts, sentence length,
Devanagari share for seed_train vs improved_train.

Part 2 (LLM judge, Groq gpt-oss-120b, blind A/B order):
 - held-out 48 rows: original response vs rewritten response scored on
   simplicity (1-5) and language fit for a Hindi-speaking first-time
   smartphone user (1-5); plus a faithfulness check of the rewrite
   against the original (faithful / minor_addition / contradiction).
 - 40 sampled train rows: same simplicity scoring for a dataset-level
   quality number.
The judge is a single LLM judge; n and method are reported as limits.
"""
import json
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, "scripts")
from groq_client import chat

JUDGE = "openai/gpt-oss-120b"
DEVA = re.compile(r"[ऀ-ॿ]")


def load(path):
    with open(path) as f:
        return [json.loads(l) for l in f]


def resp(row):
    return row["messages"][1]["content"]


def det_metrics(rows):
    texts = [resp(r) for r in rows]
    words = [len(t.split()) for t in texts]
    sents = [max(1, len(re.findall(r"[.!?।]", t))) for t in texts]
    deva_share = []
    for t in texts:
        letters = [c for c in t if c.isalpha()]
        d = sum(1 for c in letters if DEVA.match(c))
        deva_share.append(d / len(letters) if letters else 0.0)
    return {
        "rows": len(rows),
        "avg_words_per_response": round(sum(words) / len(words), 1),
        "avg_words_per_sentence": round(
            sum(w / s for w, s in zip(words, sents)) / len(texts), 1),
        "pct_responses_with_devanagari": round(
            100 * sum(1 for s in deva_share if s > 0) / len(texts), 1),
        "pct_responses_mostly_devanagari": round(
            100 * sum(1 for s in deva_share if s >= 0.5) / len(texts), 1),
    }


def judge_pair(args):
    idx, user, before, after = args
    rng = random.Random(1000 + idx)
    if rng.random() < 0.5:
        a, b, a_is_before = before, after, True
    else:
        a, b, a_is_before = after, before, False
    prompt = (
        "You judge two answers to the same question for an assistant aimed "
        "at first-time smartphone users in India who are most comfortable "
        "in Hindi.\n\n"
        f"Question: {user}\n\nAnswer A: {a}\n\nAnswer B: {b}\n\n"
        "Score each answer 1-5 on:\n"
        "- simplicity: short sentences, everyday words, easy to follow.\n"
        "- language_fit: how well the language suits a Hindi-first user "
        "(simple Hindi in Devanagari scores high; dense English scores low).\n"
        "Reply with ONLY JSON: {\"A\": {\"simplicity\": int, \"language_fit\": int}, "
        "\"B\": {\"simplicity\": int, \"language_fit\": int}}"
    )
    out = chat([{"role": "user", "content": prompt}], model=JUDGE,
               temperature=0.0, max_tokens=900)
    m = re.search(r"\{.*\}", out, re.S)
    try:
        d = json.loads(m.group(0))
        before_scores = d["A"] if a_is_before else d["B"]
        after_scores = d["B"] if a_is_before else d["A"]
        return {"idx": idx, "before": before_scores, "after": after_scores}
    except Exception:
        return None


def faithfulness(args):
    idx, user, before, after = args
    prompt = (
        "Compare a rewritten answer against the original. The rewrite must "
        "keep the original's facts and add none.\n\n"
        f"Question: {user}\nOriginal: {before}\nRewrite: {after}\n\n"
        "Classify the rewrite as exactly one of: faithful (same facts, "
        "nothing added or lost that matters), minor_addition (small added "
        "detail or small loss), contradiction (a fact changed, invented or "
        "a key fact dropped). Reply with ONLY JSON: {\"label\": \"...\", "
        "\"note\": \"<short>\"}"
    )
    out = chat([{"role": "user", "content": prompt}], model=JUDGE,
               temperature=0.0, max_tokens=700)
    m = re.search(r"\{.*\}", out, re.S)
    try:
        d = json.loads(m.group(0))
        return {"idx": idx, "label": d["label"], "note": str(d.get("note", ""))[:200]}
    except Exception:
        return None


import hashlib
import os
import threading

_CACHE_PATH = "results/judge_cache.jsonl"
_cache_lock = threading.Lock()
_cache = {}
if os.path.exists(_CACHE_PATH):
    with open(_CACHE_PATH) as _f:
        for _line in _f:
            _d = json.loads(_line)
            _cache[_d["key"]] = _d["value"]


def _cached(key, fn, args):
    if key in _cache:
        return _cache[key]
    val = fn(args)
    if val is not None:
        with _cache_lock:
            _cache[key] = val
            with open(_CACHE_PATH, "a") as f:
                f.write(json.dumps({"key": key, "value": val},
                                   ensure_ascii=False) + "\n")
    return val


def _ukey(prefix, args):
    h = hashlib.md5(args[1].encode()).hexdigest()[:10]
    return f"{prefix}:{args[0]}:{h}"


def _safe_judge(args):
    try:
        return _cached(_ukey("pair", args), judge_pair, args)
    except Exception:
        return None


def _safe_faith(args):
    try:
        return _cached(_ukey("faith", args), faithfulness, args)
    except Exception:
        return None


def summarise(pairs):
    def mean(side, key):
        return round(sum(p[side][key] for p in pairs) / len(pairs), 2)
    wins = sum(1 for p in pairs if p["after"]["simplicity"] > p["before"]["simplicity"])
    ties = sum(1 for p in pairs if p["after"]["simplicity"] == p["before"]["simplicity"])
    return {
        "n": len(pairs),
        "simplicity_before": mean("before", "simplicity"),
        "simplicity_after": mean("after", "simplicity"),
        "language_fit_before": mean("before", "language_fit"),
        "language_fit_after": mean("after", "language_fit"),
        "simplicity_wins_after": wins,
        "simplicity_ties": ties,
    }


def main():
    seed = load("data/seed_train.jsonl")
    improved = load("data/improved_train.jsonl")
    held = load("data/heldout.jsonl")
    held_after = load("data/heldout_after.jsonl")

    results = {"deterministic": {"before": det_metrics(seed),
                                 "after": det_metrics(improved)}}

    held_args = []
    after_by_user = {a["messages"][0]["content"]: a for a in held_after}
    for i, h in enumerate(held):
        a = after_by_user.get(h["messages"][0]["content"])
        if a:
            held_args.append((i, h["messages"][0]["content"], resp(h), resp(a)))
    results["heldout_pairs_available"] = len(held_args)
    with ThreadPoolExecutor(max_workers=2) as ex:
        held_pairs = [p for p in ex.map(_safe_judge, held_args) if p]
    with ThreadPoolExecutor(max_workers=2) as ex:
        faith = [f for f in ex.map(_safe_faith, held_args) if f]
    results["heldout_judge"] = summarise(held_pairs)
    from collections import Counter
    results["heldout_faithfulness"] = dict(Counter(f["label"] for f in faith))
    results["heldout_faithfulness_notes"] = [
        f for f in faith if f["label"] != "faithful"]

    # train sample: match improved rows back to seed rows by user turn
    seed_by_user = {r["messages"][0]["content"]: r for r in seed}
    random.Random(7).shuffle(improved)
    sample = []
    for r in improved[:40]:
        s = seed_by_user.get(r["messages"][0]["content"])
        if s:
            sample.append((len(sample), r["messages"][0]["content"],
                           resp(s), resp(r)))
    with ThreadPoolExecutor(max_workers=2) as ex:
        train_pairs = [p for p in ex.map(_safe_judge, sample) if p]
    results["train_sample_judge"] = summarise(train_pairs)

    with open("results/evaluation.json", "w") as f:
        json.dump(results, f, indent=1, ensure_ascii=False)
    print(json.dumps(results, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
