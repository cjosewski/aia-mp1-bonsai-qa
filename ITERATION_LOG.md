# Iteration log

One entry for each change to a prompt, a check or the evidence the pipeline works
from: what changed, what it was expected to do, and what it did. Figures come from the
run files named in each entry.

### Iteration 1: Page context for the generator

- **Date:** 2026-12-04
- **Change:** Each section now carries up to 600 words of the rest of its page, nearest
  sections first, whole sections only. The generator prompt shows that context under
  the section, and the gate's shortcut check reads the same evidence. Two more things
  changed between the two trials: the manual was added as a second source, and each
  source now states its own setup.
- **Hypothesis:** A section on its own leaves gaps, such as where a step starts or a
  shortcut given two paragraphs earlier. The model fills a gap by inventing or by
  hedging. With the page around the section it has less to fill.
- **Result:** `trial-001`, five items written from the section alone: the gate kept
  three. One item gave Ctrl+Z, which its source does not; one hedged ("if available in
  your Bonsai version"). `trial-002`, ten items written with page context: the gate
  kept all ten. The trials differ in size and in sections, and three things changed at
  once, so this shows a direction and measures nothing.
- **Decision:** Keep the page context. The prompt as it stood for `trial-002` is the
  baseline prompt, `generator_v1` (SHA-256 `aae0b297…`), and is not edited again.
- **Next step:** Run the baseline: 80 slots, 16 for each category.

### Iteration 2: Baseline run and the first judge pass

- **Date:** 2026-12-04
- **Change:** First full run, `baseline-001`: 80 slots, 16 for each category, 66 from
  the documentation and 14 from the manual, with `generator_v1` on Qwen3.5 122B at
  temperature 0.7. Gate `gate-v1`. Rubric `rubric-v1`, approved by the reviewer.
  `judge_v1` holds the six anchors word for word and no other guidance; it ran on the
  same model at temperature 0 and labeled every item the gate kept.
- **Hypothesis:** A prompt that only describes the seven fields gives well-formed items
  that miss what the rubric asks for and the prompt does not: a risk taken from the
  source, tools named as the source names them, what must exist before step 1. The
  baseline should fail well above the 15% the brief needs.
- **Result:** Generation: 80 of 80 slots schema-valid on the first attempt. Gate:
  passed, 79 of 80 kept; the one item dropped named a shortcut its source does not
  give; no duplicate questions; 16, 16, 16, 16 and 15 items by category. `judge_v1`:
  79 of 79 items labeled, no failed calls. It passes 26 items on all six dimensions
  (33%), so 67% fail. By dimension: D1 94%, D2 52%, D3 66%, D4 85%, D5 100%, D6 94%.
  These are the figures of a judge that has not been checked against the reviewer.
  Two of them stand out: 36 of its 38 fail reasons on D2 cite the hazard list, and it
  passes every item on D5, where 23 of its 79 reasons say the prerequisite is implied
  or assumed although the anchor asks for it to be stated.
- **Decision:** No change to the generator yet. The judge is calibrated first, so that
  the correction is aimed with a judge that has been checked.
- **Next step:** The reviewer labels 25 items. Compare `judge_v1` with those labels on
  each dimension, and revise the judge prompt where agreement is under 80%.

### Iteration 3: A stated check for each dimension (judge_v2)

- **Date:** 2026-12-04
- **Change:** `judge_v2` keeps the six anchors and adds, for each dimension, the check to
  carry out and what fails it. It says that the page context is source for D2 to D6,
  and it asks for a reason that reports what the check found. The judge's output limit
  went from 1000 to 1500 tokens. The reference changed too: the reviewer labeled 25
  items with an LLM as verifier (see the README), and seven of those labels were made
  again because the first pass had not used the page context. The labeling tool
  printed the context only on request; it now prints it with every item.
- **Hypothesis:** `judge_v1` passes what it has not checked. It writes "all steps
  covered" where a step is missing and "all tools in the source" where a name is not,
  and it reads the D2 anchor as if only the hazard list counted. Naming the check
  should bring it to the reviewer's labels on D1, D2, D3 and D4.
- **Result:** Agreement with the reviewer, `judge_v1` on 25 items and `judge_v2` on
  24, since one `judge_v2` call ran out of output tokens: D1 68% to 46%, D2 84% to 88%,
  D3 52% to 62%, D4 24% to 75%, D5 84% to 83%, D6 84% to 83%. D4 improved most and D2
  now clears 80%. D1 got worse: `judge_v2` fails nine items the reviewer passes, for
  leaving out parts of the section the question did not ask about, for merging two
  stages into one step, or for adding a step. On D3 it fails six items the reviewer
  passes, mostly by treating a name found only in the page context as missing or a
  reworded name as a new one. On D4 it still passes six items in which the reviewer
  found an unsupported statement.
- **Decision:** `judge_v2` is not calibrated: D1, D3 and D4 are under 80%. Keep its
  wording for D2, D5 and D6 and revise the other three.
- **Next step:** `judge_v3`: D1 limited to the task the question asks about, D3 with
  the page context counted and rewordings accepted, D4 read part by part, and a word
  limit on each reason.

### Iteration 4: Narrower checks in the single prompt (judge_v3)

- **Date:** 2026-12-04
- **Change:** `judge_v3` rewrites three of the six checks. D1 counts only the stages of
  the task the question asks about, accepts two stages merged into one step, and no
  longer faults an added step. D3 says that a name found only in the page context is
  in the source, accepts a reworded name, and compares menu paths level by level. D4
  is read in four parts (answer, steps, safety note, tips) and counts a dropped
  condition. Each reason has a fixed shape and a limit of 60 words. D2, D5 and D6 are
  word for word as in `judge_v2`. Output limit 2500 tokens.
- **Hypothesis:** `judge_v2` was too strict on D1 because it counted everything in
  the section, and on D3 because it ignored the page context. It missed D4 faults
  because it stopped reading before the safety note and the tips.
- **Result:** All 25 items labeled. Agreement, `judge_v2` to `judge_v3`: D1 46% to
  72%, D2 88% to 80%, D3 62% to 60%, D4 75% to 68%, D5 83% to 72%, D6 83% to 88%. D1
  recovered but now passes six items the reviewer fails, and in doing so reports
  stages as covered that the numbered steps do not contain: on one item it places
  "Create Aggregate" in step 3 of a three-step list that never mentions it. D5 lost 11
  points and D2 lost 8 although their wording had not changed.
- **Decision:** Stop revising the single prompt. With six verdicts in one call, a
  change to one check moves the others, and the judge reports checks it has not made.
- **Next step:** `judge_v4`: one call for each dimension, each showing only that
  dimension's anchor and check, with the findings written before the verdict.

### Iteration 5: One judge call for each dimension (judge_v4)

- **Date:** 2026-12-04
- **Change:** `judge_v4` is a new kind of prompt file. The judge is called six times
  for an item, once for each dimension. A call shows the source, the item, that one
  dimension's anchor and its check; the D1 call does not show the page context. The
  judge writes its findings as a list before the verdict: for D1 each stage with the
  step that covers it, for D3 each name with "found" or "not found", for D4 each
  statement that goes beyond the source.
- **Hypothesis:** Six verdicts in one call interfere with each other. Asked about one
  dimension at a time, with the evidence listed first, the judge will stop moving on
  dimensions that were not changed and will stop passing what it has not checked.
- **Result:** 24 of 25 items labeled; on one item the D3 list fell into repeating a
  single entry until the output limit. Agreement, `judge_v3` to `judge_v4`: D1 72% to
  79%, D2 80% to 79%, D3 60% to 58%, D4 68% to 96%, D5 72% to 75%, D6 88% to 100%. D4
  and D6 are calibrated. On D1 and D3 the judge still vouches for what is not there:
  it quotes the answer paragraph as if it were a numbered step, and it marks names
  the item invents as "found". On D2 it fails risks the source states because the
  steps do not trigger them, which the reviewer accepts. On D5 it fails items that
  start outside a project for naming no starting point, which the reviewer accepts.
- **Decision:** Keep one call for each dimension. A listed finding is not proof, so
  the judge's quotes have to be checked.
- **Next step:** `judge_v5`: show each dimension only the parts of the item it is
  about, have the judge copy the words it relies on for D1 and D3 and look them up in
  code, loosen D2 and D5 to the reviewer's reading, cap the D4 list, and ask again when
  an answer is cut off.

### Iteration 6: Evidence the code can check (judge_v5)

- **Date:** 2026-12-04
- **Change:** `judge_v5` shows each dimension only the parts of the item it is about;
  the D1 call sees the question and the numbered steps and nothing else. For D1 and D3
  the judge copies the words it relies on, and the code looks them up: in the steps for
  D1, in the source for D3. A finding the code cannot confirm fails the dimension
  whatever verdict the judge gave. D2 no longer fails a risk the source states because
  the steps do not trigger it. D5 fails only an item that works in a project or model
  it never mentions. The D4 list stops at three findings. An answer cut off at the
  output limit is asked for once more with a note. Output limit 1500 tokens per call.
- **Hypothesis:** A judge that must copy its evidence, with the copy looked up, cannot
  pass a stage or a name on its own say-so. D2 and D5 will meet the reviewer once
  they stop asking for more than the reviewer does.
- **Result:** All 25 items labeled, no failed calls. Agreement, `judge_v4` to
  `judge_v5`: D1 79% to 72%, D2 79% to 88%, D3 58% to 68%, D4 96% to 92%, D5 75% to
  84%, D6 100% to 88%. Four dimensions clear 80%. On D3 the invented names that
  `judge_v4` waved through now fail, but six items the reviewer passes fail as well:
  the judge left out the quotation marks the code was looking for, single keys were
  too short to count as a copy, and the third answer, "different place", was used
  where the place was the same. On D1 the item that quoted the answer paragraph is
  now caught, but a shortened copy was refused, and on sections that are reference
  lists the judge took the item's own steps for the section's stages.
- **Decision:** Keep the checked evidence. The faults are in the format the judge was
  asked for, so relax the format and leave the check.
- **Next step:** `judge_v6`, changing D1 and D3 only: copied words without quotation
  marks, a shortened copy accepted when its words stand in one step, stages taken from
  the section alone, two answers for a control instead of three, and shortcuts left to
  the gate, which has already checked them.

### Iteration 7: A looser format for D1 and D3 (judge_v6)

- **Date:** 2026-12-04
- **Change:** `judge_v6` is `judge_v5` with D1 and D3 changed and the other four
  checks word for word the same. Copied words no longer need quotation marks; for D1
  a shortened copy counts when four fifths of its words stand in one step. D1 says
  stages come from the section only, and that a reference list has none. D3 has two
  answers for a control, found or none, and leaves keyboard shortcuts to the gate.
- **Hypothesis:** With the format relaxed, the checked evidence keeps catching
  invented names and missing stages without failing items over how a copy is written.
- **Result:** All 25 items labeled. D2, D4, D5 and D6 gave the same agreement as
  under `judge_v5` (88%, 92%, 84%, 88%), so a change to one dimension's call no longer
  moves the others. D3 rose from 68% to 72%; D1 fell from 72% to 68%. On D3 the
  remaining false fails come from the product itself: the judge listed "Bonsai
  Add-on" as a control the source does not name (two items), listed a key, and on one
  item failed the dimension although every finding it wrote was confirmed. On D1 the
  judge built its list of stages while reading the item's steps: it missed the stage an
  item left out (four items the reviewer fails pass), took descriptive sentences and a
  list of shortcuts for stages, counted operations the question does not ask about,
  and wrote "no Step" for a stage that a step repeats almost word for word.
- **Decision:** Keep D2, D4, D5 and D6 as they are. Change D1 so the stages are listed
  before the steps are seen, and let the code apply the rule each check already
  states, so the judge's verdict cannot contradict its own confirmed findings.
- **Next step:** `judge_v7`: D1 in two calls (stages from the section with only the
  question in view, then each stage matched to a step; a stage whose words stand in one
  step counts as covered); D3 says Blender, Bonsai and the add-on are not controls, and
  the code leaves out findings about them and about keys; for D1 and D3 the code gives
  the verdict from the confirmed findings.

### Iteration 8: Stages listed before the steps are read (judge_v7)

- **Date:** 2026-12-05
- **Change:** `judge_v7` is `judge_v6` with D1 and D3 changed and the other four
  checks word for word the same. D1 takes two calls. The first sees the section and the
  question only, and lists the stages of the task asked about: instructions, not
  descriptions, and only for the operation asked about. The second matches each listed
  stage to a step, and a stage whose own words stand in one step counts as covered. D3
  says Blender, Bonsai and the add-on are not controls, and the code leaves out
  findings about them and about keys. For D1 and D3 the code gives the verdict by the
  rule the check states: pass when every finding is confirmed.
- **Hypothesis:** A list of stages made before the steps are read cannot be shaped by
  the item, and a verdict taken from the confirmed findings cannot contradict them.
- **Result:** All 25 items labeled, no failed calls. Agreement: D1 84% (from 68%), D2
  88%, D3 84% (from 72%), D4 92%, D5 84%, D6 88%. Every dimension meets the 80% target
  on the labeled baseline items. Remaining D1 disagreements: three items the reviewer
  passes fail, two of them on sections that list shortcuts or show what the top bar
  displays, which the first call still took for stages; one item the reviewer fails
  passes. On D3 one reviewer pass fails and three reviewer fails pass; the latter are
  the reviewer's fine distinctions (where a control sits, an operation named like a
  control, a path that skips a level).
- **Decision:** Stop revising the judge on these items. The target is met, and every
  revision so far was measured on the same 25 items, so further tuning would fit those
  items more than it would improve the judge. Two limits stay recorded: the reviewer
  passes no baseline item on D4, so the judge's handling of a D4 pass is untested until
  the corrected run is labeled; and the agreement figures come from the items the
  prompts were revised against.
- **Next step:** With Chad's go, run `judge_v7` on all 79 gated baseline items (about
  75 minutes at the pace of this pass, seven calls per item) for the baseline judge figures, then start
  Phase B with a corrected generator prompt. Check `judge_v7` against the reviewer's
  labels of the corrected run, D4 above all, before its corrected-run figures are used.

### Iteration 9: The first corrected prompts, tried on pilots (generator_v2, generator_v3)

- **Date:** 2026-12-05
- **Change:** `judge_v7` on all 79 baseline items passed 3 overall; D4 passed 8%,
  close to the reviewer's 0 of 25. `generator_v2` told the model to write only what the
  section or page context says, to name every control as the source spells it, to cover
  every action of the section with its value and condition, and to take the safety risk
  from the source or the hazard list. It ran on a 15-slot pilot (`pilot-gen-v2`);
  `generator_v3` fixed a length conflict with the gate and ran on a 25-slot pilot
  (`pilot-gen-v3`).
- **Hypothesis:** D4 fails because the generator was never told to stay inside its
  source, not because the source is missing.
- **Result:** `generator_v2` asked for answers and safety notes shorter than the gate
  allows, so 3 of 15 items were dropped and balance trimming left 5. On `pilot-gen-v3`
  the judge's D4 pass rate rose from 12% to 28% on the same sections, and five of six
  dimensions improved. Reading the D4 fail reasons, about 7 of 18 were real faults
  (invented shortcuts, consequences the source does not give) and about 10 were the
  judge failing rewording, page-context support or the starting point the anchor
  excuses. The reviewer had failed all 25 baseline items on D4, so `judge_v7`'s 92% D4
  agreement had never been tested on a passing item.
- **Decision:** Rework D4 itself (Iteration 10) and have the reviewer label the 25
  pilot items, which hold both passes and fails.
- **Next step:** Draft a D4 anchor that fails what misleads a reader, not every
  sentence the source words differently.

### Iteration 10: A new D4 anchor and the judge that applies it (rubric-v2, judge_v8)

- **Date:** 2026-12-05
- **Change:** Chad approved rubric-v2, which changes the D4 anchor only: an item fails
  D4 when it invents a control, shortcut, menu level, value, version, location,
  behaviour or consequence the source does not give, or contradicts the source;
  rewording, summarising and naming the starting point are not faults. rubric-v1 is
  kept unchanged as `config/rubric_v1.toml`. `mp1 label --only D4` re-asks D4 and
  carries the other five labels over after checking their anchors are word for word
  the same. The reviewer relabeled D4 on the 25 baseline items and labeled all six on
  the 25 pilot items. `judge_v8` (D4 only) sorts each statement into matches, starting
  point, contradicts or invented, with nine worked statements from one section no item
  uses.
- **Hypothesis:** With a looser anchor and worked statements, the judge recognises a
  D4 pass.
- **Result:** On the 49 labeled items D4 agreement fell to 59% (36% on the pilot): the
  judge now passed 22 items the reviewer passed 6. It missed dropped conditions
  ("optional" turned into "required", a recommendation into a limit) and wrote
  "invented" findings beside a pass verdict on four items. `judge_v7` held up worse on
  the pilot items it was never tuned on: D1 76%, D3 72%, D5 76%.
- **Decision:** Make D4 checkable the way D1 and D3 are.
- **Next step:** `judge_v9`.

### Iteration 11: Copied evidence for D4 (judge_v9) and a claim list (judge_v10)

- **Date:** 2026-12-05
- **Change:** `judge_v9`: for each claim, the judge copies the source words that support
  it, and the code looks them up; a claim marked "none", or "changed" when the source's
  words carry a condition the claim drops, fails, and the code gives the verdict.
  `judge_v10`: D4 in two calls, the first listing every claim, the second checking each.
- **Hypothesis:** Evidence the code checks fixed D1 and D3; it should fix D4.
- **Result:** D4 rose to 76% on the 50 labeled items under both (`judge_v9`: 64% on the
  pilot; `judge_v10`: 64%), with different items wrong each time. Combined agreement
  under `judge_v10`: D1 80%, D2 86%, D3 78%, D4 76%, D5 80%, D6 88%.
- **Decision:** Two different designs landing on the same figure point to the model,
  not the prompt. Try the model next.
- **Next step:** Thinking on, then another judge model.

### Iteration 12: Thinking on, then a different judge model (judge_v11 to judge_v14)

- **Date:** 2026-12-05 to 2026-12-06
- **Change:** `judge_v11`: `judge_v10` with Qwen's thinking on (reasoning budget 1500).
  `judge_v12` and `judge_v13`: `judge_v10` on gpt-oss-120b (MXFP4), a different model
  family from the generator, with 3500 and then 6000 output tokens. `judge_v14`:
  `judge_v13` plus three worked examples, one good item and two with faults, written
  from sections no item uses and approved by Chad.
- **Hypothesis:** A judge that reasons first, or one from another family, separates
  fine conditions better.
- **Result:** Thinking moved D4 on the pilot from 64% to 72% and cost D1, D2 and D5 an
  item or two each; about 7 minutes per item. gpt-oss with 3500 tokens lost 5 of 25
  pilot items to cut-off answers. With 6000 it labeled all 50 and showed 88% D4
  agreement, but it failed D4 on every item, all 6 of the reviewer's passes included:
  agreement alone hid that it could not tell a good item from a bad one. With the
  examples it recognised 1 of 6 passes, D1 rose to 80% and D3 fell to 64%. From here
  on, every agreement figure is reported with the judge's hit rate on the reviewer's
  passes and on the reviewer's fails.
- **Decision:** Back to Qwen with the examples. No mixed judge (Chad ruled it out).
- **Next step:** `judge_v15`.

### Iteration 13: The examples on Qwen (judge_v15, frozen) and five examples (judge_v16)

- **Date:** 2026-12-06
- **Change:** `judge_v15`: `judge_v14`'s three examples on Qwen, no thinking. `judge_v16`:
  five examples (one more good item worded its own way, one more with D4 and D5 faults),
  and the D5 check brought back to the anchor's wording, that the Answer itself states
  what must exist before step 1. From `judge_v5` to `judge_v15` the check had accepted
  it anywhere in the item.
- **Hypothesis:** Worked examples show where each line falls better than rules do.
- **Result:** On the 50 labeled items (agreement, reviewer's passes caught, fails
  caught):

  | | D1 | D2 | D3 | D4 | D5 | D6 |
  |---|---|---|---|---|---|---|
  | `judge_v10` | 80% (34/40, 6/10) | 86% (38/38, 5/12) | 78% (26/32, 13/18) | 76% (3/6, 35/44) | 80% (38/41, 2/9) | 88% (42/45, 2/5) |
  | `judge_v15` | 74% (30/40, 7/10) | 88% (37/38, 7/12) | 74% (25/32, 12/18) | 82% (3/6, 38/44) | 82% (40/41, 1/9) | 90% (41/45, 4/5) |
  | `judge_v16` | 82% (34/40, 7/10) | 86% (36/38, 7/12) | 68% (23/32, 11/18) | 82% (3/6, 38/44) | 62% (27/41, 4/9) | 90% (41/45, 4/5) |

  Each version meets 80% on four dimensions, a different four each time. The
  anchor-wording D5 check exposed how the reviewer reads D5: an answer that starts from
  an existing object ("select the wall") passes, one that starts from nothing
  ("activate the wall tool") fails. That is `judge_v15`'s check.
- **Decision:** Freeze `judge_v15` for Phase B (Chad, 2026-12-06), with D5 read as
  "states or clearly implies by naming an existing object". Stop calibrating: the
  remaining errors need text the judge is not shown, which is work for the RAG project.
- **Next step:** The corrected run.

### Iteration 14: Phase B round 1, with a reviewer loop (generator_v4, critic_v1)

- **Date:** 2026-12-06
- **Change:** `generator_v4` is `generator_v3` with a corrected safety rule (a
  consequence only if the source states it) and one worked example from a section no
  item uses. Each generated item goes through a check-and-rewrite loop (`refine.py`):
  the code runs the gate's per-item checks and looks every tool up in the source, a
  critic (`critic_v1`, Qwen, its own prompt, not the judge) lists invented,
  contradicted and missing content, and the generator rewrites the item up to twice.
  An item still wrong after the last round is kept with its open problems recorded.
  The instructor had said in the live lectures that such a loop is a valid solution.
  Run `corrected-001`: same seed and 80-slot plan as the baseline.
- **Hypothesis:** A second pass against the source removes the invented content that
  fails D4.
- **Result:** All 80 items schema-valid on the first attempt; the gate kept 79. The loop
  reported 37 items clean, but on 17 of them the critic's answer had hit its 1500-token
  limit and the loop counted no answer as no problems, so about 20 were really clean.
  Judge: overall pass 18%, D4 44%, failure 98.7% to 82.3% against the baseline
  (improvement 0.17). Reviewer (relabeled 2026-12-07 under rubric-v2): overall 4%,
  D3 96%, D4 60%, but D5 fell to 36%. `generator_v4` asked for "what must already exist"
  in the Problem field, and the model left it out of the Answer, as the reviewer's D5
  reasons say. The judge's agreement with the reviewer fell on this run (D5 36%,
  D4 68%): its calibration did not carry over to items written differently.
- **Decision:** One more round, fixing D5 and the loop.
- **Next step:** `generator_v5` and `critic_v2`.

### Iteration 15: Phase B round 2 (generator_v5, critic_v2)

- **Date:** 2026-12-06 to 2026-12-07
- **Change:** `generator_v5`: the Answer opens with what must exist before step 1, and
  every condition the source attaches is kept ("may" stays "may", optional stays
  optional). `critic_v2` adds a fifth check, an Answer without a starting point. The
  loop now records a critic that gave no answer as an open problem, and the critic has
  its own 3000-token limit. Run `corrected-002`, same plan.
- **Hypothesis:** D5 recovers, D4 improves further, and the loop's figures become
  honest.
- **Result:** 79 of 80 items schema-valid on the first attempt, gate 80 of 80. The loop:
  11 items clean, 69 with open problems, 27 of them because the critic still ran out of
  room, often arguing with itself. Judge: overall 18%, D5 95% (meets its target), D1 79%,
  D3 84%, D4 38%; improvement 0.16. Reviewer: overall 12% (improvement 0.12), D3 100%,
  D4 60%, D5 76%, but D2 fell to 52% and D1 to 64%: the stricter loop pushed safety notes
  toward general caution and dropped stages. The judge's agreement with the reviewer on
  this run: D4 48%, D1 60%, D2 64%.
- **Decision:** End the experiments and write up. The brief's improvement target (0.80)
  and corrected-run thresholds are not met; what is met, what is not and why are in the
  README.
- **Next step:** The RAG project, starting from the limits list in the README.

### Note: the corrected runs were labeled twice

The reviewer first labeled `corrected-001` and part of `corrected-002` against the
rubric-v1 wording of D4. Those labels are kept as
`runs/corrected-00N/human_labels.old-criteria-20261207.jsonl`, and both runs were labeled
again in full under rubric-v2 on 2026-12-07. Every human figure above and in the README
comes from the second labels.
