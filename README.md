# HindiSathi — simple-Hindi instruction data for first-time smartphone users

An instruction-tuning dataset that teaches an assistant to answer everyday
questions in **simple Hindi (Devanagari script), in short, plain sentences** —
built for first-time smartphone users in India who are most comfortable in
Hindi and are poorly served by dense English answers.

- **Before dataset:** `data/seed_train.jsonl` — 320 English QA examples.
- **After dataset:** `data/improved_train.jsonl` — 290 examples, same
  questions, answers rewritten into simple Devanagari Hindi, with weak
  source rows removed.
- **Measured improvement:** average sentence length 19.3 → 12.0 words;
  judge-scored simplicity 3.54 → 4.19 and language fit 1.04 → 4.79 (1–5
  scale, held-out set, n = 48). Full numbers: `results/EVALUATION.md`.

## Use case and who it is for

India has hundreds of millions of users whose first computer is a phone and
whose strongest language is Hindi. General instruction datasets are almost
entirely English and often long-winded. An assistant trained on such data
answers a Hindi-first user with a wall of English. This dataset adapts a
well-known open dataset so the assistant instead answers briefly, simply,
and in the user's script — the style a helpful person would use when
explaining something to a family member. The demo (`demo/demo_transcript.md`)
shows the contrast on three everyday questions, including why you should
never share an OTP.

## Approach

1. **Seed.** 320 QA-style examples (open_qa, closed_qa, general_qa) sampled
   deterministically from databricks-dolly-15k, responses 80–900 characters.
   A separate 48 rows were held out and never entered the training data;
   they exist only to measure the improvement.
2. **Clean.** Exact and near-duplicate instructions removed (normalised
   token-set Jaccard ≥ 0.9): −2 rows.
3. **Screen.** An LLM judge scored every source answer 1–5 for correctness
   and clarity; answers scoring ≤ 2 were dropped. This ran in two passes —
   the first pass's verdicts mostly failed to parse and those rows were kept
   by a disclosed fallback; the second pass produced real verdicts for 199
   of 318 rows and dropped 26 (see `results/EVALUATION.md`, "The screen
   note", and `data/rescreen_drops.jsonl`).
4. **Rewrite.** Each kept answer was rewritten into simple Hindi in
   Devanagari script: short sentences, everyday words, every fact kept,
   nothing added. Questions were left in English on purpose, so the
   before/after comparison isolates the answer side; users in India very
   often type questions in English and read answers in Hindi.
5. **Evaluate.** Deterministic metrics (sentence length, script share) plus
   a blind LLM-judge comparison on the held-out set, including a
   faithfulness check of every rewrite against its source.

All steps are scripted and re-runnable: `scripts/01_build_seed.py`,
`02_improve.py`, `03_evaluate.py`, `04_demo.py`. Per-row decisions are in
`data/improve_log.jsonl`.

## Data source and licence

- Source: **databricks/databricks-dolly-15k** (Databricks Dolly 2.0),
  human-written instruction data, licence **CC BY-SA 3.0**.
  https://huggingface.co/datasets/databricks/databricks-dolly-15k
- This adapted dataset is shared under the same licence, **CC BY-SA 3.0**,
  with attribution to Databricks. No personal or confidential data; the
  seed is a public research dataset.
- Rewrites and judging were produced with hosted models via Groq
  (`qwen/qwen3.8-27b` for rewriting, `openai/gpt-oss-120b` /
  `openai/gpt-oss-20b` for judging). Model outputs were screened and
  measured as described above; they were not hand-edited.

## Results (summary)

| Measure | Before | After |
|---|---|---|
| Dataset rows | 320 | 290 |
| Avg words per sentence | 19.3 | 12.0 |
| Answers mostly in Devanagari | 0% | 92.4% |
| Judge simplicity, held-out (1–5) | 3.54 | 4.19 |
| Judge language fit, held-out (1–5) | 1.04 | 4.79 |
| Rewrites judged faithful to source | — | 40 of 45 labelled |

Full method, denominators and the failure cases: `results/EVALUATION.md`.

## Limitations — read before reusing this data

- **About 1 in 24 rewrites bent a fact.** The faithfulness check found
  2 contradictions and 3 minor additions in 45 labelled held-out rewrites
  (both contradictions are named in `results/EVALUATION.md`). Do not train
  a production model on this data without a verification pass.
- **The quality screen is incomplete.** 119 of the 318 deduped rows carry
  only the first pass's fallback keep and were never re-screened; some
  weak rows may remain. The screen script is resumable
  (`data/screen_cache.jsonl`).
- **One LLM judge, no human raters; held-out n = 48.** Scores show
  direction, not proof.
- **No model was fine-tuned for this submission.** The optional AutoScientist
  training step was not run — the build machine had ~150 MB of free RAM,
  far too little for local training. The evaluation therefore measures the
  *dataset*, which is what this challenge scores; the demo uses a hosted
  model with improved-data examples as few-shot context and is labelled
  as such.
- **Topic coverage is inherited from dolly** (general English-language QA).
  It is not yet India-specific content (schemes, exams, local services);
  that is the obvious next dataset to build with the same pipeline.
- The local improvement pipeline in this repo is what produced the numbers
  above. The Adaption-platform step for this entry is described in
  `SUBMISSION.md` and `FILING_STEPS.md`.

## Team

- **M S Abhishek** — solo participant (Unstop team "Abhi Solo"). Design,
  pipeline, evaluation and write-up.

## Files

- `SUBMISSION.md` — one-page summary of this entry.
- `FILING_STEPS.md` — the exact remaining filing steps.
- `data/` — seed, improved and held-out datasets, per-row logs.
- `results/` — `evaluation.json`, `EVALUATION.md`.
- `demo/` — `demo_transcript.md`.
- `scripts/` — the full pipeline.
