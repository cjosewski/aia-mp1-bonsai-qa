# Bonsai help Q&A: synthetic data and evaluation (Mini Project 1)

A course example. The pipeline generates help questions and answers for
[Bonsai](https://bonsaibim.org/), the BIM add-on for Blender, checks them, has a human
and an LLM judge label them on six quality dimensions, and then corrects the generation
prompt and measures the improvement.

Each item is written from one section of a reference source, for the software setup
that source describes. That section, with the rest of its page as context, is the only
evidence the generator, the judge and the human reviewer use.

## Status

Finished on 2026-12-07. The pipeline runs end to end and every step of the brief was
carried out. The calibration target and the improvement targets were **not met**; the
Results section says by how much, and why.
[`docs/MP1-SUMMARY.md`](docs/MP1-SUMMARY.md) summarises the process, what was changed,
what worked, what did not, and the results.
[`docs/REQUIREMENTS-CHECK.md`](docs/REQUIREMENTS-CHECK.md) checks each item of the course's final
checklist against this repository, with evidence and what the redo must do.

| Step | What it does | State |
| --- | --- | --- |
| 1 | Generate items from one prompt, set by category and section | `baseline-001`, `corrected-001` and `corrected-002`: 80 slots each, 99% to 100% schema-valid on the first attempt |
| 2 | First-pass gate | All three passed: 79, 79 and 80 of 80 items kept |
| 3 | Human labels | 25 items per run, under rubric-v2 (see Step 3 for how they were made) |
| 4 | LLM judge on every item | `judge_v15`, frozen for Phase B, has labeled every gated item of all three runs |
| 5 | Metrics, traces and charts | Run; the charts compare `baseline-001` with `corrected-002` |
| 6 | Judge calibration, then generator correction | Sixteen judge versions; the frozen one meets 80% agreement on four of six dimensions. Two correction rounds, with a check-and-rewrite loop |

## Results

Figures as of 2026-12-07, from `mp1 analyze --baseline baseline-001 --corrected
corrected-002` and the label files. An item passes overall only when it passes all six
dimensions.

**Human labels, 25 items per run, rubric-v2:**

| Run | Overall pass | D1 | D2 | D3 | D4 | D5 | D6 | Improvement |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `baseline-001` | 0% | 72% | 68% | 40% | 0% | 84% | 92% | |
| `corrected-001` | 4% | 76% | 76% | 96% | 60% | 36% | 80% | 0.04 |
| `corrected-002` | 12% | 64% | 52% | 100% | 60% | 76% | 76% | 0.12 |

**LLM judge (`judge_v15`), every gated item:**

| Run | Items | Overall pass | D1 | D2 | D3 | D4 | D5 | D6 | Improvement |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `baseline-001` | 79 | 1% | 71% | 80% | 49% | 5% | 96% | 82% | |
| `corrected-001` | 79 | 18% | 73% | 86% | 76% | 44% | 89% | 84% | 0.17 |
| `corrected-002` | 80 | 18% | 79% | 84% | 84% | 38% | 95% | 81% | 0.16 |
| Brief's target | | 80% | 85% | 90% | 95% | 95% | 90% | 85% | 0.80 |

**Judge calibration.** On the 50 labeled items it was calibrated against (25 baseline,
25 pilot), `judge_v15` gives the reviewer's label on 74% (D1), 88% (D2), 74% (D3), 82%
(D4), 82% (D5) and 90% (D6) of items; the target is 80% on every dimension. On the
corrected runs, whose items were written differently, agreement falls (`corrected-002`:
D1 60%, D2 64%, D3 76%, D4 48%, D5 76%, D6 76%), so the judge's corrected-run pass rates
are less trustworthy than its baseline ones. Where labels are lopsided, agreement
flatters a judge: a judge that fails every item scores 88% on D4 when the reviewer fails
44 of 50, so each figure in `ITERATION_LOG.md` comes with the judge's hit rate on the
reviewer's passes and fails.

**Met:** schema validity, item counts, the gate, at least 20 labels per run, a baseline
failure rate of at least 15%, a measurable drop in the human failure rate, and D5 by the
judge on `corrected-002`.
**Not met:** 80% agreement on every dimension, an improvement of 0.80, and every other
corrected-run threshold.

**What worked.** Naming controls exactly as the source does, with the code looking each
tool up, took D3 from 40% to 96 to 100% by the reviewer's labels. Telling the generator to
stay inside its source took D4 from 0% to 60%. Putting what must exist first at the
start of the Answer recovered D5 (36% to 76%).

**What did not.** Most items still fail on one dimension or another, so overall pass
stays low. The second round's stricter loop cost D1 and D2. The check-and-rewrite loop
cleaned few items: its critic, like the judge, sees one section and runs out of room on
long items.

## Limits found, for the RAG project

Each of these comes from the judge or the critic not having the right text in front of
it. They are the first requirements for the retrieval work that follows this project.

1. **Reference material it is not shown.** The D4 check does not see the hazard list,
   so a safety note taken from that list is judged unsupported.
2. **Fine conditions.** Both judge models miss or overcall qualifiers: "may" against
   "will", optional against required, a recommendation turned into a rule. No prompt
   revision lifted D4 agreement past 82%, and thinking or a second model family did
   not either.
3. **Pages longer than the window.** Page context stops at 600 words, so steps and
   warnings further down a page never reach the generator, the critic or the judge.
4. **Support from the wrong place.** The judge accepts source words on the same topic
   as support even when they say something narrower.
5. **One page only.** Quotes are looked up in the item's own section and page; the
   passage that supports or contradicts a claim can be on another page. Whether "an
   IFC project must be open" is a real prerequisite depends on how Bonsai works across
   many pages.
6. **The same model at every stage.** Generator, critic and judge are all Qwen3.5-122B,
   so agreement between them may be the model agreeing with itself; the reviewer's
   labels are the independent measure.
7. **Too little source text for some categories.** The pinned documentation has 86
   task-like sections across 25 pages, unevenly spread: 13 for IFC data and materials,
   14 for files, versions and troubleshooting, 16 for project setup, 20 for modeling
   and 23 for model exploration. The owner's assessment is that this may be too sparse
   to answer every category correctly; it has not been measured item by item. A fuller
   reference, such as the owner's open-source
   [Bonsai book](https://github.com/cjosewski/bonsai-book), is a candidate source for
   the retrieval work.

**Instructor review, December 9, 2026.** The instructor's diagnosis is that the root
problem is the data. A whole documentation manual was used as the data set without
curation or proper ingestion, and that approach will in all probability fail, however
the prompts are tuned. Limits 3, 5 and 7 are symptoms of it. See
[`docs/MP1-SUMMARY.md`](docs/MP1-SUMMARY.md).

## What is in this repository

| Path | Contents |
| --- | --- |
| `results/<run-id>/` | The run outputs behind every figure here, for `baseline-001`, `pilot-gen-v3` (25 of the 50 items the judge was calibrated on), `corrected-001` and `corrected-002`: items, gate decisions, every human and judge label with its reasons, per-item traces, the reviewer loop's record and the metrics |
| `analysis/comparison.json` | The baseline against `corrected-002`, threshold by threshold |
| `visualizations/` | The five charts |
| `ITERATION_LOG.md` | Every change to a prompt, a check or the rubric, with what it was expected to do and what it did |

`results/` is copied from `runs/` (which Git ignores) by `tools/export_results.py`,
which leaves out the raw judge logs and checks that no local address or machine name
is copied. Runs store prompt versions and hashes, not prompt text, so no source section
is stored anywhere in `results/`; the only source words there are the short phrases the
judge and the critic copied as evidence in their findings, a few of them from the
manual.

The Bonsai documentation pages and their section pack are in the repository
(`data/docs/` and `data/sections.jsonl`), so every item can be checked against the text
it was written from. The pages are an unmodified copy from the pinned IfcOpenShell tag,
distributed under the GNU GPL v3 or later; `data/docs/NOTICE.md` gives the source and
`data/docs/COPYING` the licence. The manual is a purchased book: its text and its
section pack are not in the repository.

## Reference sources

| Source | Setup its items are written for | Task-like sections |
| --- | --- | --- |
| Bonsai documentation, IfcOpenShell tag `bonsai-0.9.0post1`, 25 pages | Blender 5.2 with Bonsai 0.9.0-post1, IFC4 | 86 |
| Construye Mejor "Blender & Bonsai" manual, English translation, chapters 7 to 12 | Blender 5.0, Bonsai version not stated, IFC4 | 25 |

The documentation is the main source. The manual adds worked procedures, mostly for
IFC data and materials, where the documentation has the fewest task sections.

The documentation pack is in the repository. The manual is a purchased book, so its
pack (`data/sections_manual.jsonl`) stays local and Git ignores it; without it the
pipeline runs on the documentation alone.

## Setup

Needs [uv](https://docs.astral.sh/uv/) and Python 3.11 or later.

```bash
uv sync
cp config.example.toml config.toml   # then set the endpoints and model names
uv run pytest                        # offline; no model needed
```

Any OpenAI-compatible endpoint works (llama-server, Ollama, LM Studio or a hosted API).

## Section packs

```bash
# data/docs already holds the pages at the pinned tag. To fetch them again:
git clone --depth 1 --branch bonsai-0.9.0post1 --filter=blob:none --sparse \
    https://github.com/IfcOpenShell/IfcOpenShell.git ifcopenshell-docs
git -C ifcopenshell-docs sparse-checkout set src/bonsai/docs
mkdir -p data/docs && cp -r ifcopenshell-docs/src/bonsai/docs/. data/docs/

# Cut the docs pages under data/docs into sections and pick the task-like ones.
uv run mp1 sections --list

# Optional second source: cut the manual PDF by its heading sizes.
uv sync --extra pdf
uv run mp1 manual-sections --pdf path/to/manual.pdf --list
```

A section is task-like when a how-to question can be written from it alone: a numbered
procedure of at least 40 words, or a list or instruction-heavy passage of at least 80
words, and no more than 900 words either way. Each section also carries up to 600
words of context: the nearest other sections of the same page, whole sections only.
`config.toml` lists the packs a run draws on (`run.sections_paths`).

## Step 1: generate

```bash
# A five-item trial, one per category, then the full run (16 slots per category).
uv run mp1 generate --run-id trial-001 --prompt prompts/generator_v1.md --limit 5
uv run mp1 generate --run-id baseline-001 --prompt prompts/generator_v1.md
```

A run writes to `runs/<run-id>/`:

| File | Contents |
| --- | --- |
| `run.json` | Prompt version and hash, model, temperature, seed and the digest of the section packs |
| `plan.json` | The slot plan: category, section and source for every slot |
| `generation.jsonl` | One record per slot: every attempt's raw response, validation errors, timing |
| `items.jsonl` | The valid items with their category, section, source and prompt version |
| `generation_summary.json` | First-attempt validity, retry recovery and failures |

The slot plan depends only on the seed and the section packs, so a baseline run and a
corrected run use the same sections. A run can be stopped and started again, and
extended with `--per-category`: a longer plan starts with the shorter one. A run id
cannot be reused with a different prompt, model, temperature or section pack.
`--category`, `--source` and `--limit` choose which planned slots a call works on.

## Step 2: gate

```bash
uv run mp1 gate --run-id baseline-001    # exit code 1 when the gate fails
```

An item is dropped when it fails any per-item check. The pre-checks are cheap rules
that screen out obviously bad items; they are not the six-dimension evaluation.

| Check | Dimension | An item is dropped when |
| --- | --- | --- |
| `schema` | | a field is missing or empty, or there are fewer than 3 steps, no tool or no tip |
| `d1_answer_length` | D1 | the answer has fewer than 40 words |
| `d1_step_detail` | D1 | a step has fewer than 3 words |
| `d2_safety_length` | D2 | `safety_info` is shorter than 80 characters |
| `d2_generic_safety` | D2 | fewer than 5 content words are left once stock warnings ("be careful", "stay safe") are cut out |
| `d3_out_of_scope_tools` | D3 | `tools_required` names other software or scripting that the source does not mention |
| `d3_hotkeys_in_evidence` | D3 | the item names a keyboard shortcut that the source does not give |
| `d4_hedging` | D4 | the item hedges about the software ("in some versions", "may be called") |
| `d5_question_form` | D5 | the question has no question mark or fewer than 6 words |
| `d5_addresses_problem` | D5 | the answer and steps share fewer than 2 content words with the question and the problem |
| `d6_specific_tip` | D6 | no tip is 40 characters or longer with 5 content words left once stock advice is cut out |
| `d6_tip_not_step` | D6 | every such tip repeats one of the steps |

Then, across the batch:

- **Duplicates.** A question that shares 80% or more of its words with an earlier one
  is dropped, and the count is reported.
- **Balance.** Each of the five categories must be at least 18% of the generated set
  (the 20% target with a small tolerance) and of the kept set. If the kept set is out
  of balance, items are taken from the largest category, latest slot first, until the
  smallest category holds its share.
- **Size.** At least 50 items must be kept. This is the project's own floor; the
  course brief asks for 50 generated.

The gate passes when at least 95% of slots gave a schema-valid item on the first
attempt, the distribution holds and the floor is met. It writes:

| File | Contents |
| --- | --- |
| `gate.jsonl` | One record per slot: every check's result, and why the item was dropped if it was |
| `retained.jsonl` | The items that go on to labeling |
| `gate_report.json` | Validity, pass rates, drops per check and per dimension, duplicates, category shares, and what each category still needs when the gate fails |

Thresholds and block-lists are in `config/gate.toml`. The report records that file's
SHA-256, so two runs can be shown to have passed the same gate. When a category is
short, extend the run and gate it again:

```bash
uv run mp1 generate --run-id baseline-001 --prompt prompts/generator_v1.md --per-category 20
uv run mp1 gate --run-id baseline-001
```

## Step 3: human labels

```bash
uv run mp1 label --run-id baseline-001             # label, or carry on where you stopped
uv run mp1 label --run-id baseline-001 --status    # progress so far
uv run mp1 label --run-id baseline-001 --redo baseline-001-017   # label one item again
```

The reviewer labels a fixed sample of the items that cleared the gate: five from each
category, 25 in all (the brief asks for at least 20). The sample is drawn by a hash of
the seed and the trace id, so it does not depend on the reviewer, and stopping early
leaves the categories even.

For each item the tool shows the item, the section it was written from and the page
context around that section. The context is part of the source for five of the six
dimensions, so it is printed without being asked for. The tool then asks for a pass
or a fail on each dimension, with that dimension's anchor from `config/rubric.toml`
on screen. A fail can carry a one-line reason. Each finished item is saved at once, so
a session can stop anywhere.

**How the baseline labels were made.** The reviewer labeled the 25 items of
`baseline-001` on 2026-12-04 and used ChatGPT (Astra High) as a verifier while doing
so. The course instructor allowed an LLM for this step of the exercise and said it
would not be acceptable when preparing real training data. The labels are therefore
LLM-assisted, not unaided human judgments, and the agreement figures for this run
compare the judge with a reviewer who was assisted by a different model.

**Rubric versions.** rubric-v1 was approved on 2026-12-04. rubric-v2, approved on
2026-12-05, changes the D4 anchor only; rubric-v1 is kept unchanged as
`config/rubric_v1.toml`. `mp1 label --only D4` re-asks D4 on items labeled under the
earlier rubric and keeps the other five labels, after checking that their anchors, the
evidence rule and the hazard list are word for word the same. The baseline's D4 was
relabeled that way. The corrected runs were first labeled against the old D4 wording
by mistake; those labels are kept as `human_labels.old-criteria-20261207.jsonl` and both
runs were labeled again in full under rubric-v2.

**How D5 is read.** "States what must exist before step 1" is applied as *states or
clearly implies*: an answer that starts from an existing object ("select the wall")
passes, one that starts from nothing ("activate the wall tool") does not.

The tool refuses to start when:

- the rubric is not approved (`approved = true` in `config/rubric.toml`);
- the run has not passed the gate;
- the section packs are not the ones the run was generated from;
- the run already has labels and the rubric has changed since they were made.

| File | Contents |
| --- | --- |
| `human_labels.jsonl` | One record per item: trace id, labeler, six 0/1 labels, `overall_pass`, timestamp, rubric version, reasons |
| `labeling.json` | The sample, the seed, and the rubric version and hash |
| `human_labels_superseded.jsonl` | Earlier labels that `--redo` replaced |

## Step 4: LLM judge

```bash
uv run mp1 judge --run-id baseline-001 --prompt prompts/judge_v1.md                  # every gated item
uv run mp1 judge --run-id baseline-001 --prompt prompts/judge_v15.toml --only-labeled  # a calibration pass
```

The judge gets the item, the section it was written from, the page context and the
anchors from `config/rubric.toml`, word for word as the reviewer sees them. It answers
with a reason and a verdict for each dimension, as structured output (Instructor and
Pydantic), at the `[judge]` temperature, which must be lower than the generator's.
Like the reviewer, it does not run before the rubric is approved.

A judge prompt file has one of two shapes:

- A Markdown file (`judge_v1.md` to `judge_v3.md`) is one template that asks for all
  six verdicts in one call.
- A TOML file (from `judge_v4.toml`) asks about one dimension per call. Each call
  shows that dimension's anchor and check and nothing about the other five. D1 is
  judged against the section alone, so its call does not show the page context. The
  judge writes what the check found, as a list, before it gives the verdict, and the
  findings are kept with the reason. An item gets a label only when all six calls
  have answered.

Each judge prompt version writes to its own folder,
`runs/<run-id>/judge/<prompt-version>/`:

| File | Contents |
| --- | --- |
| `labels.jsonl` | One record per item in the shape of the human labels, with `labeler: "llm_judge"`, the judge prompt version and a reason for each dimension |
| `log.jsonl` | One record per item: every attempt's raw response and validation errors, the dimension it was about, timing |
| `run.json` | Prompt version and hash, rubric version and hash, model, temperature |
| `summary.json` | Coverage, failed calls and the pass rate for each dimension |

A call that gives no valid verdict leaves its item without a label, and the next call
of the same command asks for it again. A prompt file is not edited once it has been
used: a revision is a new file, and the run refuses a changed prompt under an old
name. `--only-labeled` judges only the items the reviewer has labeled, which is all a
calibration pass needs.

## Step 5: metrics and charts

```bash
uv sync --extra analysis        # Matplotlib, once
uv run mp1 analyze --baseline baseline-001
uv run mp1 analyze --baseline baseline-001 --corrected corrected-001 --judge judge_v15
```

Nothing here calls a model, so it can be rerun at any time. An item passes overall
when all six dimensions pass; the failure rate is the share of items that do not; the
improvement is the drop in the failure rate from the baseline run to the corrected
run, as a share of the baseline's.

`--judge` names the judge prompt version to trust for pass rates. It defaults to the
newest version that has labeled every gated item of the baseline run. A version that
has labeled only part of a run, as after a calibration pass with `--only-labeled`,
gives agreement figures but no pass rates: a rate over part of a run is not the run's
rate, so those checks stay open and the command says how far the version has got.

| File | Contents |
| --- | --- |
| `runs/<run-id>/traces.jsonl` | One record per generation slot: the prompt that produced it, its gate result, the human label and every judge label |
| `runs/<run-id>/disagreements.jsonl` | Every dimension on which a judge prompt version and the human differ, with both reasons: the work list for judge calibration |
| `runs/<run-id>/metrics.json` | Pass rates for the human and for each judge prompt version, overall and by category and source; how many gated items each judge prompt version has labeled; human/judge agreement for each dimension, with the direction of every disagreement; the gate figures |
| `analysis/comparison.json` | Baseline against corrected: failure rates, the improvement, and every threshold of the brief as pass, fail or open |

The command prints the same thresholds and draws the charts into `visualizations/`.
A chart whose data does not exist yet is skipped and named.

| Chart | Shows |
| --- | --- |
| `pass_rate_by_dimension.png` | The judge's pass rate on each dimension, before and after correction, against the brief's targets |
| `segment_heatmap.png` | The judge's pass rate for each run and category on each dimension |
| `human_llm_agreement.png` | Human/judge agreement on each dimension for each judge prompt version, against the 80% target |
| `category_distribution.png` | Items per category, generated and kept, against the benchmark's even split |
| `before_after_by_dimension.png` | Baseline against corrected on each dimension and overall, for the judge and for the human reviewer |

## Step 6: calibrate the judge, then correct the generator

**Phase A: the judge.** The reviewer's labels are the reference. `mp1 analyze` prints,
for each judge prompt version, how often the judge gives the reviewer's label on each
dimension, and writes every difference to `runs/<run-id>/disagreements.jsonl` with
the reason each side gave. A revision is a new prompt file, run on the labeled items
only:

```bash
uv run mp1 judge --run-id baseline-001 --prompt prompts/judge_v15.toml --only-labeled
uv run mp1 analyze --baseline baseline-001
```

This repeats until the judge gives the reviewer's label on at least 80% of the labeled
items on every dimension. The calibrated prompt then labels every gated item:

```bash
uv run mp1 judge --run-id baseline-001 --prompt prompts/judge_v15.toml
```

Three rules keep the calibration honest:

- The rubric does not change while the judge is calibrated. A changed anchor is a new
  rubric, and labels made under the old one no longer apply.
- A revision says how to read an anchor. It names no item, and a worked example in a
  judge prompt never comes from the items the prompt is scored on.
- The reviewer's labels on the corrected run are a second check, on items the judge
  prompt was never adjusted against.

**Phase B: the generator.** With a calibrated judge on every baseline item,
`metrics.json` and the heatmap show which dimension fails most and in which category.
The corrected prompt is a new file written against those failures. It runs on the same
slot plan, so each corrected item is written from the same section as the baseline item
in its slot:

```bash
uv run mp1 generate --run-id corrected-001 --prompt prompts/generator_v4.md --critic prompts/critic_v1.toml
uv run mp1 gate --run-id corrected-001
uv run mp1 judge --run-id corrected-001 --prompt prompts/judge_v15.toml
uv run mp1 label --run-id corrected-001
uv run mp1 analyze --baseline baseline-001 --corrected corrected-001
```

**The check-and-rewrite loop.** With `--critic`, every generated item is checked
before it is kept: the code runs the gate's per-item checks and looks up every tool in
the source, and a critic prompt (`critic_v1`, `critic_v2`) lists invented, contradicted
and missing content. The generator gets its item back with the problems listed and
writes it again, up to `--rounds` times. An item still wrong after the last round is
kept, with its open problems in `generation.jsonl`, so the run is not cleaned by
dropping what the loop could not fix. The critic is not the judge: its prompt is its
own and the judge never sees the loop.

```bash
uv run mp1 generate --run-id corrected-002 --prompt prompts/generator_v5.md \
    --critic prompts/critic_v2.toml --rounds 2 --critic-max-tokens 3000
```

The comparison reports the drop in the failure rate for the judge and for the
reviewer, and every threshold of the brief as met, missed or open. Each change to a
prompt, with what it was expected to do and what it did, is recorded in
`ITERATION_LOG.md`.

## Layout

| Path | Contents |
| --- | --- |
| `src/mp1/schemas.py` | The seven-field item, the six-dimension label record and the log records |
| `src/mp1/sections.py` | Cuts documentation pages into sections and attaches page context |
| `src/mp1/manual.py` | Cuts the PDF manual into sections |
| `src/mp1/llm.py` | One structured call through Instructor, with every attempt recorded |
| `src/mp1/generate.py` | Step 1 |
| `src/mp1/gate.py` | Step 2 |
| `src/mp1/rubric.py` | The six dimensions and their anchors, read by the reviewer and the judge |
| `src/mp1/label.py` | Step 3 |
| `src/mp1/judge.py` | Step 4 |
| `src/mp1/refine.py` | Phase B: the check-and-rewrite loop |
| `src/mp1/analyze.py` | Step 5: metrics, traces and the before/after comparison |
| `src/mp1/charts.py` | Step 5: the five charts |
| `src/mp1/runs.py` | Reading and writing a run directory |
| `prompts/` | Prompt versions, one file each |
| `ITERATION_LOG.md` | Each change to a prompt or a check: what changed, why, and what it did |
| `config/categories.toml` | The documentation source, the five categories and their pages |
| `config/manual.toml` | The manual source: chapters, categories and heading sizes |
| `config/gate.toml` | Gate thresholds and block-lists |
| `config/rubric.toml` | The rubric (rubric-v2): evidence rule, hazard list and one anchor per dimension |
| `config/rubric_v1.toml` | rubric-v1, kept unchanged |
| `prompts/judge_examples_v1.py`, `_v2.py` | The worked examples for `judge_v14` to `judge_v16`; each writes its prompt file and a review sheet in `docs/` |
