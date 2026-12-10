# Requirements check: the course checklist against this repository

Chad Josewski, December 9, 2026.

Each item on the course's final checklist for Mini Project 1 is listed here, with:
- whether the first run (finished December 7, 2026) met it;
- where the evidence is;
- what the redo on the curated Bonsai book must do.

The items are paraphrased; the course brief has the exact wording.

**Status key:**
- **Met:** the item is satisfied, and the evidence is named.
- **Partly met:** some of the item is satisfied; the column says what is missing.
- **Not met:** the item is not satisfied.

**Evidence paths:**
- `results/<run>/` holds the exported run files for `baseline-001`, `pilot-gen-v3`,
  `corrected-001` and `corrected-002`.
- `src/mp1/` holds the code.

## Step 1: Data generation

| Item | First run | Evidence | Redo |
| --- | --- | --- | --- |
| A data set of 100 Q&A pairs per run, without crashing (Chad's reading of the instructions, 2026-12-10; this check first read it as at least 50) | **Redo:** the first runs generated 80 slots. `book-baseline-002` extends to 120 slots and gate-v2 keeps exactly 100, 20 per category | `results/*/generation_summary.json`, `gate_report.json` | Every run from `book-baseline-002` on keeps 100 |
| All 7 fields on every item | Met | `QAItem` in `src/mp1/schemas.py` | Keep |
| At least 95% pass Pydantic validation | Met: 99–100% on the first attempt | `generation_summary.json` | Keep |
| All 5 categories represented | Met: 16 slots each | `results/*/plan.json`, `gate_report.json` | Categories come from the curated book (see Categorization below) |
| Malformed responses handled without crashing | Met: Instructor retries and transport retries, each failure logged | `src/mp1/llm.py`, `attempts` in `generation.jsonl` | Keep |

## Step 2: Data quality gate

| Item | First run | Evidence | Redo |
| --- | --- | --- | --- |
| Pydantic validation per item; failures dropped | Met | `src/mp1/gate.py`, `gate.jsonl` | Keep |
| Per-dimension pre-checks on all 6 dimensions; failures dropped | Met: D1 to D6 checks | `config/gate.toml`, `gate.jsonl` | Retune the thresholds to the book's text, as a new gate version |
| Deduplication, with the count removed reported | Met | `gate_report.json` | Keep |
| Category distribution computed | Met | `gate_report.json`, `visualizations/category_distribution.png` | Keep |
| Each category at least 20% (benchmark-aligned, within tolerance); otherwise iterate and regenerate | Met: 20% each of the generated set. gate-v1 kept down to 18%; gate-v2 keeps exactly 20% of the kept set too | `gate_report.json` | The 20% reference stands. If the gate fails it, regenerate rather than continue |
| Gate pass rate and drop counts per check reported | Met | `gate_report.json` | Keep |
| Only items that clear the gate go to labeling and judging | Met | `retained.jsonl` | Keep |

## Step 3: Human labeling (CLI)

| Item | First run | Evidence | Redo |
| --- | --- | --- | --- |
| Python CLI collects pass/fail on all 6 dimensions | Met: `mp1 label` | `src/mp1/label.py` | Keep |
| At least 20 items labeled | Met: 25 per run | `results/*/human_labels.jsonl` | Keep |
| Labels saved with a trace_id | Met | `human_labels.jsonl` | Keep. Labels stay recorded as LLM-assisted |

## Step 4: LLM-as-judge

| Item | First run | Evidence | Redo |
| --- | --- | --- | --- |
| Judge scores all 6 dimensions for every item | Met | `results/*/judge/judge_v15/labels.jsonl` | Keep |
| Structured output (Instructor / Pydantic) | Met | `src/mp1/judge.py` | Keep |
| Lower temperature than the generator | Met: 0 against 0.7 | `run.json`, `judge/*/run.json` | Keep |
| Labels saved with a trace_id | Met | `judge/*/labels.jsonl` | Keep |

## Step 5: Analysis and visualization

| Item | First run | Evidence | Redo |
| --- | --- | --- | --- |
| Per-dimension pass rate per segment, for the human reviewer and the judge | Met | `results/*/metrics.json` (`by_category`, `by_source`) | Keep |
| Per-dimension agreement per segment and overall | Met | `metrics.json` | Keep |
| Segments by category and by prompt variant | **Partly met.** Segments within a run are by category and by source. The prompt variant (generator version) is compared only between runs | `metrics.json`, the comparison in `mp1 analyze` | Add the generator prompt version as a segment, so one table holds every variant |
| All charts saved | Met (see Visualizations below) | `visualizations/` | Keep |

## Step 6, Phase A: judge calibration

| Item | First run | Evidence | Redo |
| --- | --- | --- | --- |
| Worst-agreement dimension identified | Met | `ITERATION_LOG.md`, iterations 2 to 13 | Keep |
| Judge prompt revised with a documented reason (dimension, agreement before and after) | Met | `ITERATION_LOG.md` | Keep |
| Judge re-run and agreement recomputed | Met | `judge/*/summary.json` | Keep |
| **All 6 dimensions at 80% or more before Phase B** | **Not met.** `judge_v15` reached 74 / 88 / 74 / 82 / 82 / 90%. Phase B was started anyway, by owner decision (D-PLAN.63) | `README.md` Results, `ITERATION_LOG.md` iteration 13 | **Gate.** Do not start Phase B until all six reach 80% |

## Step 6, Phase B: generator correction

| Item | First run | Evidence | Redo |
| --- | --- | --- | --- |
| Worst segment × worst dimension identified with the calibrated judge | **Partly met.** The worst dimension was named (D4, then D5), but no worst segment was, and the judge was not calibrated | `ITERATION_LOG.md`, iterations 9, 14 and 15 | Name the category and dimension, with their pass rates, from a calibrated judge |
| Generator prompt revised with a documented reason (segment, dimension, pass rate) | **Partly met.** The dimension and pass rate were documented; the segment was not | `ITERATION_LOG.md` | Document all three |
| Steps 1 to 5 re-run with the corrected prompt | Met: `corrected-001`, `corrected-002` | `results/corrected-00*/` | Keep |
| Baseline overall failure rate at least 15% | Met: 99% by the judge, 100% by the reviewer | `README.md` Results | Keep |
| Post-correction failure rate at most 20% of the baseline (more than an 80% reduction) | **Not met:** a reduction of 0.16 by the judge, 0.12 by the reviewer | `README.md` Results | Must meet |
| Post-correction overall pass rate at least 80% on all 6 dimensions | **Not met:** 18% by the judge | `README.md` Results | Must meet |
| Before/after comparison per dimension | Met | `README.md` Results, `visualizations/before_after_by_dimension.png` | Keep |

## Visualizations

| Item | First run | Evidence |
| --- | --- | --- |
| Per-dimension pass rate, before and after | Met | `pass_rate_by_dimension.png`, `before_after_by_dimension.png` |
| Segment heatmap (segments × 6 dimensions) | Met | `segment_heatmap.png` |
| Human against judge agreement, before and after Phase A | Met: agreement across judge versions | `human_llm_agreement.png` |
| Category distribution against the benchmark | Met | `category_distribution.png` |
| All charts saved as PNG in `visualizations/` | Met | `visualizations/` |

## Logging and evidence

| Item | First run | Evidence |
| --- | --- | --- |
| Step 1 log: prompt variant, category, timestamp, model, raw response | Met | `generation.jsonl` (`prompt_version`, `variation`, `category`, `timestamp`, `model`, `attempts[].raw_response`) |
| Step 2 log: per-item gate result; dedup and distribution outcome | Met | `gate.jsonl`, `gate_report.json` |
| Step 3 log: trace_id, labeler, 6 labels, timestamp | Met | `human_labels.jsonl` |
| Step 4 log: trace_id, judge prompt version, 6 labels, timestamp | Met | `judge/*/labels.jsonl` |
| Step 5 log: segment metrics JSON and chart PNGs | Met | `metrics.json`, `visualizations/` |
| Step 6 log: an iteration-log entry for every prompt change | Met | `ITERATION_LOG.md` |
| Per-item trace across Steps 1 to 4 | Met | `traces.jsonl` |

## Iteration log and code quality

| Item | First run | Evidence |
| --- | --- | --- |
| Iteration log with structured entries | Met | `ITERATION_LOG.md` |
| Each cycle has a hypothesis, result and decision | Met | `ITERATION_LOG.md` |
| At least 4 entries | Met: 15 | `ITERATION_LOG.md` |
| Modular code, one module per step | Met | `src/mp1/` (`generate`, `gate`, `label`, `judge`, `analyze`, `charts`, `refine`) |
| Pydantic models for the Q&A schema and the label record | Met | `src/mp1/schemas.py` |
| Error handling for LLM calls (rate limits, malformed responses) | Met | `src/mp1/llm.py` |

## Summary

The first run meets every structural, logging and documentation item. It misses:
- the three quality targets: judge agreement of 80% on every dimension, an overall pass
  rate of 80%, and a failure reduction of more than 80%;
- the order Phase A requires (Phase B started before the judge was calibrated);
- two documentation details: naming the worst segment, and a prompt-variant segment.

## Rules for the redo

1. **Curate first.** The book's sections are chosen, cleaned and made self-contained
   before any generation.
2. **Categorization.** Each section carries its category, so the five categories are
   defined by the source rather than inferred, and each makes up at least 20% of the
   generated set. What else the instructor means by categorization is still open
   (D-PLAN.76).
3. **The gate on Phase A.** Phase B starts only when all six dimensions reach 80%
   agreement, measured on items the judge prompt was not tuned on.
4. **Named targets in every Phase B entry.** Each entry names the worst category, the
   worst dimension and the pass rate it starts from.
5. **One table for every variant.** The generator prompt version is a segment, so
   every variant appears in one table and one heatmap.
6. **Done means every item above is Met,** including the three quality targets.
