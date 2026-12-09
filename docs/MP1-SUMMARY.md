# Mini Project 1: summary of the process, the corrections and the results

Chad Josewski, December 2026. This summary pulls together the work recorded in
[`ITERATION_LOG.md`](../ITERATION_LOG.md) and the figures in the [README](../README.md).
Those two files are the detailed record; every figure here comes from them.

## In short

The project built a pipeline that generates help questions and answers for Bonsai, the
BIM add-on for Blender, from the official documentation. A first-pass gate checks the
items, a human reviewer and an LLM judge score them on six dimensions, and the generator
prompt is then corrected and the change measured.

- The pipeline works end to end. Items are schema-valid on the first attempt (99 to 100%),
  and the gate keeps 79 to 80 of 80 per run.
- The baseline failed every reviewer-labeled item. After two correction rounds, the
  reviewer passes 12% overall.
- **The two targets were not met.** The judge agrees with the reviewer at least 80% of
  the time on four of six dimensions, not all six. The failure rate fell by 0.12 against
  a target of 0.80.
- What held the results back was **missing source text, not prompt wording**. The judge
  and the generator see one section and part of its page. Several errors need text from
  elsewhere, and the documentation is thin in some categories. These limits are the first
  requirements for the retrieval (RAG) project.

## 1. The task

Each item has seven fields: question, answer, equipment problem, tools required, steps
(at least three), safety information and tips. It is written from one section of a
pinned source, for the software setup that source describes (Blender 5.2 with
Bonsai 0.9.0-post1, IFC4). The section, plus up to 600 words of the rest of its page, is
the only evidence the generator, the judge and the reviewer use.

Items fall into five categories, in equal shares: project setup, modeling, IFC data and
materials, model exploration, and files, versions and troubleshooting.

Quality is scored on six dimensions, pass or fail:

| Code | Dimension | Passes when |
| --- | --- | --- |
| D1 | Answer completeness | The steps cover every stage the section gives for this task (judged against the section alone) |
| D2 | Safety specificity | The safety note names a specific risk of these steps, taken from the source or a short hazard list |
| D3 | Tool realism | Every tool, panel, menu path and shortcut named appears in the source |
| D4 | Scope appropriateness | The item invents nothing the reader would rely on and contradicts nothing in the source |
| D5 | Context clarity | The question says what the user wants; the answer addresses it and states what must exist before step 1 |
| D6 | Tip usefulness | At least one tip is specific to the task and is not a step said again |

An item passes overall only when it passes all six.

## 2. The process

1. **Sources.** The main source is the Bonsai documentation pages at IfcOpenShell tag
   `bonsai-0.9.0post1` (25 pages, 86 task-like sections), included in `data/docs`.
   A purchased manual added 25 task-like sections as a second source. Its text is not
   in this repository.
2. **Generation.** One prompt, parameterized by category and section, writes each item.
   Runs use a fixed seed and an 80-slot plan (16 per category), so the baseline and the
   corrected runs draw the same sections. The generator is Qwen3.5-122B-A10B, run locally
   at temperature 0.7.
3. **Gate.** Code checks every item for its schema, length limits, duplicate questions,
   shortcuts its source does not give, and category balance.
4. **Human labels.** The reviewer (Chad) labeled 25 items per run on all six
   dimensions. An LLM was used as a verifier, by the instructor's permission for this
   exercise.
5. **LLM judge.** The same model, at temperature 0, labels every item the gate keeps.
6. **Analysis.** Pass rates by dimension and category, agreement with the reviewer,
   the improvement ratio, traces and charts.
7. **Phase A: judge calibration.** Revise the judge until it agrees with the reviewer.
8. **Phase B: generator correction.** Change the generator prompt, rerun on the same
   plan, label again and measure the improvement.

Every prompt is versioned and never edited once run. Each run records the prompt
versions and hashes, the model and settings, and a digest of the sources. A run cannot
be resumed with a different prompt or model.

## 3. Phase A: calibrating the judge

The judge went through sixteen versions. Each change was measured against the reviewer's
labels: 25 baseline items at first, then 50 once 25 pilot items had been labeled.

### What was changed, in order

| Version | Change | Effect |
| --- | --- | --- |
| `judge_v1` | The six anchors word for word, nothing else | Passed things it had not checked: "all steps covered" when a step was missing. D4 agreement 24% |
| `judge_v2` | A stated check for each dimension; the page context counts as source | D4 rose to 75%; D1 fell to 46% (failing items for leaving out parts the question did not ask about) |
| `judge_v3` | Narrower checks for D1, D3 and D4 in the same single prompt | D1 recovered, but D2 and D5 moved although their wording had not changed. **Six verdicts in one call interfere with each other** |
| `judge_v4` | One call per dimension, with findings listed before the verdict | D4 96%, D6 100%. On D1 and D3 the judge still vouched for things that were not there |
| `judge_v5` | The judge copies the words it relies on for D1 and D3, and code looks them up. A finding the code cannot confirm fails | Invented names were caught, but format quirks (missing quotation marks, short copies) caused false fails |
| `judge_v6` | A looser copy format | A change to one dimension no longer moved the others |
| `judge_v7` | D1 in two calls: list the stages from the section **before** seeing the item's steps, then match them. Code gives the D1 and D3 verdicts from the confirmed findings | **All six dimensions at 80% or more on the 25 baseline items** |
| (rubric-v2) | The pilot showed the old D4 anchor failed almost every item for rewording. With Chad's approval, D4 was redefined: fail for what is invented or contradicted, not for rewording, summarising or naming the starting point | The reviewer relabeled D4 and labeled 25 pilot items, so passes and fails could both be tested |
| `judge_v8` | D4 statements sorted into four kinds, with worked statements | D4 fell to 59%: the judge passed far more than the reviewer did |
| `judge_v9`, `v10` | Copied, code-checked evidence for D4, then a claim list followed by a check | Both reached 76% on D4, with different items wrong each time. That pointed to the model, not the prompt |
| `judge_v11` | Thinking on | D4 +8 points on the pilot, other dimensions −1 or −2, about 7 minutes per item |
| `judge_v12`, `v13` | A different model family (gpt-oss-120b) | 88% D4 agreement, but only because it **failed every item**. From here on, every figure is reported with the judge's hit rate on the reviewer's passes and fails |
| `judge_v14` | Three worked examples (one good item, two with faults), from sections no labeled item uses | Recognised 1 of 6 D4 passes |
| `judge_v15` | The same three examples, back on Qwen | **Frozen for Phase B.** 74 / 88 / 74 / 82 / 82 / 90% on the 50 labels |
| `judge_v16` | Five examples, with D5 checked strictly against the anchor's wording | A different four dimensions met 80%. It showed how the reviewer reads D5 ("select the wall" names an existing object; "activate the wall tool" does not), and `judge_v15`'s check matches that reading |

### What worked in Phase A

- **One call per dimension.** It stopped a change to one check from moving the others.
- **Copied evidence checked by code.** The judge could no longer pass a stage or a tool
  on its own word.
- **Code, not the model, giving the verdict when the rule is mechanical.** A pass when
  every finding is confirmed, so the verdict cannot contradict the judge's own findings.
- **Listing what to look for before looking.** Taking the D1 stages from the section
  before reading the item stopped the item's steps from shaping the list.
- **Reporting hit rates on passes and fails.** It exposed a judge that scored 88% by
  failing everything.

### What did not work

- **Adding rules to a single prompt.** Each fix moved other dimensions.
- **More prompt engineering on D4.** Two quite different designs both stopped at 76%, and
  no version got D4 past 82%. The remaining errors are fine distinctions such as "may"
  against "will", optional against required, and a recommendation turned into a rule.
  Judging those needs text the judge was not shown.
- **Thinking, or a different model.** Thinking gave small gains at a large time cost.
  The other model family judged worse.
- **Generalising.** `judge_v7` met the target on the items it was tuned on but fell to
  72 to 76% on pilot items it had never seen. `judge_v15` lost further agreement on the
  corrected runs, whose items were written differently (`corrected-002`: D4 48%).

## 4. Phase B: correcting the generator

### Pilots (`generator_v2`, `generator_v3`)

The baseline judge pass rate on D4 was 8%. The first corrections told the generator to
write only what the section or page context says, to name controls exactly as the source
spells them, to cover every action with its values and conditions, and to take the
safety risk from the source or the hazard list.

`generator_v2` asked for answers shorter than the gate allows, which lost items. With
that fixed, `generator_v3` raised the judge's D4 pass rate on the pilot from 12% to 28%
on the same sections, and improved five of six dimensions. Reading the fail reasons
showed that about 7 of 18 D4 fails were real faults. The rest were the old D4 anchor
penalising rewording, which led to rubric-v2.

### Round 1: `corrected-001` (`generator_v4`, `critic_v1`, check-and-rewrite loop)

- **Generator change:** a safety consequence only if the source states it, and one
  worked example.
- **New check-and-rewrite loop.** The instructor called this kind of loop a valid
  solution in the live lectures.
  - Code runs the gate's per-item checks and looks every tool up in the source.
  - A critic with its own prompt, separate from the judge, lists invented, contradicted
    and missing content.
  - The generator rewrites the item, up to twice.
  - Items still wrong are kept with their open problems recorded.
- **Results.**
  - D3 rose to 96% and D4 to 60%, but D5 fell to 36%. The prompt had asked for
    "what must already exist" in the Problem field, so the model left it out of the
    Answer.
  - The loop reported 37 items clean. On 17 of them the critic had run out of output
    tokens, and no answer had been counted as no problems.

### Round 2: `corrected-002` (`generator_v5`, `critic_v2`)

- **Generator change:** the Answer opens with what must exist before step 1, and keeps
  every condition the source attaches ("may" stays "may", optional stays optional).
- **Critic change:** a fifth check for a missing starting point, and its own limit of
  3,000 output tokens.
- **Loop fix:** a critic with no answer is now recorded as an open problem.
- **Results.**
  - D5 recovered to 76% and D3 reached 100%. Overall pass rose to 12%.
  - The stricter loop pushed safety notes toward general caution (D2 fell to 52%) and
    dropped stages (D1 fell to 64%).
  - The loop left 11 items clean. Another 27 failed because the critic still ran out of
    room, often arguing with itself.

### What worked in Phase B

- **Exact names, checked by code.** D3 went from 40% to 96 to 100%.
- **Telling the generator to stay inside its source.** D4 went from 0% to 60%.
- **Putting the starting point at the start of the Answer.** D5 went from 36% to 76%.

### What did not work

- **Overall pass stayed low.** Most items still fail one dimension or another. Each fix
  traded against another dimension.
- **The loop cleaned few items.** Its critic, like the judge, sees one section, misses
  fine conditions and runs out of room on long items.
- **The stricter second round cost D1 and D2.**

## 5. Results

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

**Judge agreement with the reviewer** (`judge_v15`, the 50 labels it was calibrated on):
D1 74%, D2 88%, D3 74%, D4 82%, D5 82%, D6 90%. The target is 80% on every dimension.

**Met:**
- schema validity and item counts
- the gate
- at least 20 labels per run
- a baseline failure rate of at least 15%
- a measurable drop in the human failure rate
- D5 by the judge on `corrected-002`

**Not met:**
- 80% agreement on every dimension
- an improvement of 0.80
- the other corrected-run thresholds

## 6. Why, and what carries forward

Nearly every remaining error traces back to the judge, the critic or the generator not
having the right text in front of them. These limits are recorded as findings, not
patched, and they are the first requirements for the RAG project:

1. **Reference material it is not shown.** D4 does not see the hazard list.
2. **Fine conditions.** Qualifiers are missed or overcalled by every judge tried.
3. **Pages longer than the window.** Context stops at 600 words.
4. **Support from the wrong place.** Same-topic words get accepted as support for a
   narrower claim.
5. **One page only.** The passage that settles a claim can be on another page.
6. **The same model at every stage.** Agreement between the stages may be the model
   agreeing with itself.
7. **Too little source text for some categories.** IFC data and materials has 13
   task-like sections, and files, versions and troubleshooting has 14. In Chad's
   assessment the documentation may be too sparse to answer every category correctly.
   A fuller reference, such as his open-source Bonsai book, is a candidate source.

## 7. Lessons

- **Measure the judge on passes and fails separately.** With lopsided labels, plain
  agreement hides a judge that has given up.
- **Let code check what code can check.** Copied quotes, tool lookups and mechanical
  verdicts removed whole classes of judge error.
- **Calibrate on items the prompts were not tuned on.** Agreement fell each time the
  judge met items written differently.
- **Get the rubric right before tuning against it.** The old D4 anchor sent effort into
  penalising rewording; rubric-v2 fixed the target, not the judge.
- **Treat a timeout as a result, not a pass.** The loop's early "clean" items were
  critics that never answered.
- **Prompting has a ceiling when evidence is missing.** Past a point, the fix is
  retrieval: getting the right text in front of the model.

## Instructor review, December 9, 2026

The instructor reviewed the project in the live project review session. His diagnosis is
that the core problem is the data: the project used a whole documentation manual as its
data set instead of a curated one. A manual used as it stands, without curation and
proper ingestion, will in all probability fail, however the prompts and the judge are
tuned.

That fits what the experiments showed:
- Sixteen judge versions and two generator rounds hit ceilings set by the evidence, not
  by the wording.
- The sections were cut mechanically from pages.
- Context stopped at 600 words.
- Coverage across categories was uneven.

The lesson for the projects that follow is to curate and ingest the data first, before
generating or judging anything. That means choosing and cleaning the passages, making
each one self-contained with what it depends on, and balancing coverage across the
categories.
