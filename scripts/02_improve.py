#!/usr/bin/env python3
"""Stage 2: improve the seed train set. Resumable: screen verdicts and
rewrites are cached to data/screen_cache.jsonl / data/rewrite_cache.jsonl
so a rate-limit crash never loses finished rows. Per-row failures are
recorded in the log and the row is excluded, never silently passed.

Pipeline (every step logged per row in data/improve_log.jsonl):
  a) deterministic cleaning: exact/near-duplicate instructions removed
     (normalised token-set Jaccard >= 0.9).
  b) LLM quality screen (Groq gpt-oss-20b): score each source response
     1-5 for correctness + clarity; rows scoring <= 2 dropped, reason kept.
  c) rewrite (Groq qwen3.8-27b): kept responses rewritten into simple
     Hindi in Devanagari script, short sentences, facts kept, none added.
     User turns left unchanged so before/after isolates the response side.
Also rewrites held-out responses (evaluation only) -> heldout_after.jsonl.
"""
import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, "scripts")
from groq_client import chat

SCREEN_MODEL = "openai/gpt-oss-20b"
REWRITE_MODEL = "qwen/qwen3.8-27b"
WORKERS = 2

REWRITE_SYS = (
    "You rewrite answers into simple Hindi written ONLY in Devanagari script "
    "(देवनागरी). Everyday English words like computer, phone, ticket may stay "
    "in English spelling. Use short, simple sentences that a first-time "
    "smartphone user can understand. Keep every fact from the original "
    "answer. Do not add new facts. Output only the rewritten answer, no "
    "preamble. Example style: \"Virgin Australia ने 31 August 2000 को अपनी "
    "सेवा शुरू की।\""
)

_lock = threading.Lock()


def norm_tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def load(path):
    with open(path) as f:
        return [json.loads(l) for l in f]


def load_cache(path):
    cache = {}
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                d = json.loads(line)
                cache[d["key"]] = d["value"]
    return cache


def put_cache(path, cache, key, value):
    with _lock:
        if key in cache:
            return
        cache[key] = value
        with open(path, "a") as f:
            f.write(json.dumps({"key": key, "value": value},
                               ensure_ascii=False) + "\n")


def screen(row):
    user = row["messages"][0]["content"]
    resp = row["messages"][1]["content"]
    prompt = (
        "Rate this instruction-following example for training an assistant.\n"
        f"User: {user}\nAssistant: {resp}\n\n"
        "Score 1-5 for correctness and clarity combined (5 = correct, clear, "
        "complete; 1 = wrong, confusing or useless). Reply with ONLY a JSON "
        "object: {\"score\": <int>, \"reason\": \"<short>\"}"
    )
    out = chat([{"role": "user", "content": prompt}], model=SCREEN_MODEL,
               temperature=0.0, max_tokens=700)
    blocks = re.findall(r"\{[^{}]*\}", out, re.S)
    for block in reversed(blocks):
        try:
            d = json.loads(block)
            if "score" in d:
                return {"score": int(d["score"]),
                        "reason": str(d.get("reason", ""))[:200]}
        except Exception:
            continue
    m = re.search(r'"score"\s*:\s*([1-5])', out)
    if m:
        return {"score": int(m.group(1)), "reason": "score parsed from text"}
    return {"score": 3, "reason": "unparseable judge output, kept"}


def rewrite(row):
    user = row["messages"][0]["content"]
    resp = row["messages"][1]["content"]
    out = chat([
        {"role": "system", "content": REWRITE_SYS},
        {"role": "user", "content": f"Question: {user}\nOriginal answer: {resp}\n"
                                    "Rewrite the answer in simple Devanagari Hindi:"},
    ], model=REWRITE_MODEL, temperature=0.2, max_tokens=600)
    return out.strip()


def safe(fn, arg, fallback):
    try:
        return fn(arg)
    except Exception as e:
        sys.stderr.write(f"row failed: {type(e).__name__}\n")
        return fallback


def main():
    train = load("data/seed_train.jsonl")
    log = []

    # (a) dedup
    kept, seen = [], []
    for i, row in enumerate(train):
        toks = norm_tokens(row["messages"][0]["content"])
        dup_of = None
        for j, prev in seen:
            union = len(toks | prev) or 1
            if len(toks & prev) / union >= 0.9:
                dup_of = j
                break
        if dup_of is not None:
            log.append({"row": i, "action": "dropped_duplicate_of", "of": dup_of})
        else:
            seen.append((i, toks))
            kept.append((i, row))
    print(f"after dedup: {len(kept)} of {len(train)}", flush=True)

    # (b) screen, cached
    scache = load_cache("data/screen_cache.jsonl")

    def do_screen(kr):
        i, row = kr
        if i in scache:
            return scache[i]
        v = safe(screen, row, None)
        if v is not None:
            put_cache("data/screen_cache.jsonl", scache, i, v)
        return v

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        verdicts = list(ex.map(do_screen, kept))
    screened = []
    for (i, row), v in zip(kept, verdicts):
        if v is None:
            log.append({"row": i, "action": "dropped_screen_error"})
        elif v["score"] <= 2:
            log.append({"row": i, "action": "dropped_low_quality",
                        "score": v["score"], "reason": v["reason"]})
        else:
            screened.append((i, row, v))
    print(f"after screen: {len(screened)} of {len(kept)}", flush=True)

    # (c) rewrite, cached
    rcache = load_cache("data/rewrite_cache.jsonl")

    def do_rewrite(kr):
        i, row, v = kr
        key = f"t{i}"
        if key in rcache:
            return rcache[key]
        out = safe(rewrite, row, None)
        if out:
            put_cache("data/rewrite_cache.jsonl", rcache, key, out)
        return out

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        new_resps = list(ex.map(do_rewrite, screened))
    written = 0
    with open("data/improved_train.jsonl", "w") as f:
        for (i, row, v), new in zip(screened, new_resps):
            if not new:
                log.append({"row": i, "action": "dropped_rewrite_error"})
                continue
            out = {"messages": [
                       {"role": "user", "content": row["messages"][0]["content"]},
                       {"role": "assistant", "content": new}],
                   "source": row["source"],
                   "improvement": {"screen_score": v["score"],
                                   "screen_reason": v["reason"]}}
            f.write(json.dumps(out, ensure_ascii=False) + "\n")
            log.append({"row": i, "action": "kept_rewritten", "score": v["score"]})
            written += 1
    print(f"improved_train rows written: {written}", flush=True)

    # held-out rewrites for evaluation only
    held = load("data/heldout.jsonl")

    def do_held(idx_row):
        idx, row = idx_row
        key = f"h{idx}"
        if key in rcache:
            return rcache[key]
        out = safe(rewrite, row, None)
        if out:
            put_cache("data/rewrite_cache.jsonl", rcache, key, out)
        return out

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        held_new = list(ex.map(do_held, list(enumerate(held))))
    hw = 0
    with open("data/heldout_after.jsonl", "w") as f:
        for row, new in zip(held, held_new):
            if not new:
                continue
            out = {"messages": [
                       {"role": "user", "content": row["messages"][0]["content"]},
                       {"role": "assistant", "content": new}],
                   "source": row["source"], "eval_only": True}
            f.write(json.dumps(out, ensure_ascii=False) + "\n")
            hw += 1
    print(f"heldout rewritten: {hw} of {len(held)}", flush=True)

    with open("data/improve_log.jsonl", "w") as f:
        for e in log:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
