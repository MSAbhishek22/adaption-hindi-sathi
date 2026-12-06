#!/usr/bin/env python3
"""Stage 1: build the seed slice from databricks-dolly-15k (CC BY-SA 3.0).

QA-style categories only (open_qa, closed_qa, general_qa). Deterministic
split: 320 train-pool rows, 48 held-out rows (never used in training data).
Output chat format: {"messages":[{user},{assistant}], "source": {...}}
"""
import json
import random
import re

SRC = "data/dolly-15k.jsonl"
CATS = {"open_qa", "closed_qa", "general_qa"}


def user_turn(row):
    if row.get("context"):
        return f"{row['instruction']}\n\nContext: {row['context']}"
    return row["instruction"]


def main():
    rows = []
    dropped = {"category": 0, "resp_len": 0, "empty": 0}
    with open(SRC) as f:
        for line in f:
            r = json.loads(line)
            if r["category"] not in CATS:
                dropped["category"] += 1
                continue
            resp = (r.get("response") or "").strip()
            instr = (r.get("instruction") or "").strip()
            if not resp or not instr:
                dropped["empty"] += 1
                continue
            if not (80 <= len(resp) <= 900):
                dropped["resp_len"] += 1
                continue
            rows.append(r)
    random.Random(42).shuffle(rows)
    heldout, train = rows[:48], rows[48:48 + 320]

    def dump(path, subset):
        with open(path, "w") as f:
            for r in subset:
                f.write(json.dumps({
                    "messages": [
                        {"role": "user", "content": user_turn(r)},
                        {"role": "assistant", "content": r["response"].strip()},
                    ],
                    "source": {
                        "dataset": "databricks/databricks-dolly-15k",
                        "licence": "CC BY-SA 3.0",
                        "category": r["category"],
                        "instruction": r["instruction"],
                    },
                }, ensure_ascii=False) + "\n")

    dump("data/seed_train.jsonl", train)
    dump("data/heldout.jsonl", heldout)
    print(json.dumps({"pool_after_filters": len(rows), "train": len(train),
                      "heldout": len(heldout), "dropped": dropped}, indent=1))


if __name__ == "__main__":
    main()
