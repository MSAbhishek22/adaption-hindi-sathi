# Submission — Adaption Dataset Challenge (Hackyard × Adaption Labs)

**Participant:** M S Abhishek, solo (Unstop team "Abhi Solo")
**Project:** HindiSathi — an instruction-tuning dataset that teaches an
assistant to answer everyday questions in simple Hindi (Devanagari), for
first-time smartphone users in India.

## Use case and who it is for

Hindi-first phone users get dense English answers from assistants trained
on English instruction data. HindiSathi adapts an open dataset so answers
come back short, simple and in the user's own script. Demo:
`demo/demo_transcript.md` (plain model vs the same model guided by the
improved data, on three everyday questions).

## The dataset

- **Before:** 320 English QA examples from databricks-dolly-15k
  (CC BY-SA 3.0) — `data/seed_train.jsonl`.
- **After:** 290 examples with answers rewritten into simple Devanagari
  Hindi and weak source rows removed — `data/improved_train.jsonl`.
- Pipeline: dedup → LLM quality screen (drop score ≤ 2) → rewrite →
  held-out evaluation. Every per-row decision is logged in
  `data/improve_log.jsonl`; the pipeline is fully scripted in `scripts/`.

## Evaluation results (held-out set, 48 pairs the training data never saw)

- Simplicity (judge, 1–5): **3.54 → 4.19**; after wins 28, ties 18, loses 2.
- Language fit for a Hindi-first user (1–5): **1.04 → 4.79**.
- Sentence length (all rows): **19.3 → 12.0 words**; answers mostly in
  Devanagari: **0% → 92.4%**.
- Faithfulness of rewrites: 40 faithful, 3 minor additions, 2
  contradictions out of 45 labelled — the 2 contradictions are named in
  `results/EVALUATION.md`, not hidden.

## How Adaption was used

> **To be completed at filing (see `FILING_STEPS.md`, Step 1).** The
> dataset files in this pack are in Adaption's chat format
> (`messages`: user/assistant). At filing, `data/seed_train.jsonl` is
> uploaded to the participant's Adaption account (active since 18 Nov,
> free credits) and run through **Adaptive Data**; the export is saved as
> `data/adaption_export.jsonl` and the Adaption dataset name/ID is added
> here. The improvement method, screening and evaluation in this pack are
> the participant's own documented pipeline; no result in this pack is
> claimed to come from Adaption until that export exists.

## Limitations (short version)

Rewrites occasionally bend a fact (~1 in 24 — verification needed before
production training); the quality screen never re-checked 119 rows;
scores come from one LLM judge on 48 held-out pairs; no model was
fine-tuned (training is optional in this challenge; the demo is a hosted
model with the improved data as few-shot context). Full list in
`README.md`.

## Links in this pack

README (approach, source, licence, results, limitations, team) ·
evaluation (`results/EVALUATION.md`, `results/evaluation.json`) ·
demo (`demo/demo_transcript.md`) · datasets (`data/`).
