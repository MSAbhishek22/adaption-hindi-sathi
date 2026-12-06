#!/usr/bin/env python3
"""Stage 4: demo of the assistant concept.

Honest demo: a hosted model (Groq qwen3.8-27b) answers three sample
questions twice - once plain (zero-shot) and once with six examples from
the improved dataset as few-shot context. The deliverable of this project
is the dataset; the demo shows what the improved data teaches the
assistant to sound like. No fine-tuned model is claimed.
"""
import json
import sys

sys.path.insert(0, "scripts")
from groq_client import chat

MODEL = "qwen/qwen3.8-27b"
QUESTIONS = [
    "What is the difference between a virus and a bacteria?",
    "How does a bank savings account earn interest?",
    "Why should I not share my OTP with anyone?",
]


def load(path):
    with open(path) as f:
        return [json.loads(l) for l in f]


def main():
    improved = load("data/improved_train.jsonl")[:6]
    fewshot = []
    for r in improved:
        fewshot.append({"role": "user", "content": r["messages"][0]["content"]})
        fewshot.append({"role": "assistant", "content": r["messages"][1]["content"]})

    lines = ["# Demo transcript", "",
             "Model: Groq qwen/qwen3.8-27b (hosted). 'Plain' = zero-shot. "
             "'With improved data' = same model with 6 examples from "
             "improved_train.jsonl as few-shot context.", ""]
    for q in QUESTIONS:
        plain = chat([{"role": "user", "content": q}], model=MODEL,
                     temperature=0.3, max_tokens=350).strip()
        adapted = chat(
            fewshot + [{"role": "user", "content": q}],
            model=MODEL, temperature=0.3, max_tokens=350).strip()
        lines += [f"## Q: {q}", "", f"**Plain:** {plain}", "",
                  f"**With improved data:** {adapted}", ""]
        print(f"done: {q}")
    with open("demo/demo_transcript.md", "w") as f:
        f.write("\n".join(lines))
    print("wrote demo/demo_transcript.md")


if __name__ == "__main__":
    main()
