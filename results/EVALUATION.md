# Evaluation — before vs after

All numbers below come from `results/evaluation.json`, produced by
`scripts/03_evaluate.py` on 6 Dec 2026. Models used through Groq:
rewrite `qwen/qwen3.8-27b`, judge `openai/gpt-oss-120b`, screen
`openai/gpt-oss-20b` / `gpt-oss-120b` (see the screen note).

## The pipeline in numbers

| Step | Rows | What happened |
|---|---|---|
| Seed slice (dolly QA categories, length-filtered) | 320 | train pool; a separate 48 rows held out |
| Dedup (exact + near-duplicate instructions, Jaccard ≥ 0.9) | 318 | 2 dropped |
| Quality screen + rewrite to simple Devanagari Hindi | 316 | 1 dropped (score 1, "Incorrect and confusing"), 1 lost to a persistent API error |
| Pass-2 re-screen with real verdicts, drop score ≤ 2 | **290** | 26 dropped (list in `data/rescreen_drops.jsonl`) |

## Deterministic metrics (no model involved)

| Metric | Before (320 rows) | After (290 rows) |
|---|---|---|
| Avg words per sentence | 19.3 | **12.0** |
| Responses containing Devanagari | 0% | **100%** |
| Responses mostly Devanagari (≥50% of letters) | 0% | **92.4%** |
| Avg words per response | 57.1 | 61.5 |

## Judge evaluation — held-out set (48 question/answer pairs never in the training data)

The judge compared the original English answer with the rewritten Hindi
answer for the same question, blind (A/B order randomised per row),
scoring 1–5. All 48 pairs were scored.

| Metric (mean, 1–5) | Before | After |
|---|---|---|
| Simplicity | 3.54 | **4.19** |
| Language fit for a Hindi-first user | 1.04 | **4.79** |

Simplicity head-to-head: after wins 28, ties 18, before wins 2.

## Faithfulness of the rewrites (held-out, 45 of 48 labelled)

The judge checked each rewrite against its source answer:

- **Faithful: 40** — same facts, nothing material added or lost.
- **Minor addition: 3** — small added detail or small loss (listed in
  `results/evaluation.json`).
- **Contradiction: 2** — named here, not hidden: one rewrite changed a
  definition (repetition at the start of *words* became start of the
  *sentence*); one swapped lime juice for lemon juice in a recipe.

So about 1 in 24 rewrites bent a fact. The rewrite step needs a
verification pass before this data is used to train a production model.

## Judge evaluation — train sample (40 rows, measured on the 316-row rewritten set, before the pass-2 drops)

| Metric (mean, 1–5) | Before | After |
|---|---|---|
| Simplicity | 3.48 | **4.20** |
| Language fit | 1.02 | **4.92** |

Simplicity head-to-head: after wins 27, ties 11, before wins 2.

## The screen note (read this before trusting the pipeline)

The quality screen ran twice. Pass 1 used a small model with a tight
output budget; most of its verdicts came back unparseable and those rows
were kept by a fallback rule — that is recorded per row in the data, not
hidden. Pass 2 re-ran the screen with a fixed parser and a larger budget
and produced real verdicts for 199 of the 318 deduped rows (scores:
5×75, 4×56, 3×41, 2×16, 1×11); the 26 rows scoring ≤ 2 were dropped.
The remaining 119 rows were never re-screened — they carry only the
pass-1 fallback keep. Groq rate limits (HTTP 429) are why pass 2 stopped
at 199; the screen script is resumable and can finish the rest.

## Method limits

- One LLM judge, no human raters. Judge scores show direction, not truth.
- Held-out n = 48; faithfulness labels were obtained for 45 of 48
  (3 judge calls failed after retries).
- The judge scored the *data*, not a trained model. No model was
  fine-tuned in this project (see README, Limitations).
