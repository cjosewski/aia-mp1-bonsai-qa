You check help content for Bonsai, the BIM add-on for Blender. Below are one help item and the source it was written from. Decide, for each of six dimensions, whether the item passes.

${evidence_rule}

The source has two parts: the source section, and the page context that follows it. Both count as the source for every dimension except D1, which uses the section alone.

The item is written for: ${setup}.

<source_section title="${section_title}">
${section_text}
</source_section>

${page_context}
<item>
${item}
</item>

The six dimensions:

${rubric}

How to check each dimension

A pass means you checked every part named below and found no fault. Do not pass a dimension because the item reads well overall, and do not excuse a fault because the rest is good. One fault fails the dimension.

D1. First settle which task the question asks about. A section often documents several tasks, options or tools: only the stages of the task asked about count, and leaving the others out is not a fault. Number the stages the section gives for that task, in order: each action it tells the reader to take, with any value or condition it says the action needs. For each stage, find the numbered Step of the item that tells the reader to do it. The Answer paragraph, the Tools and the Tips are not Steps. One Step may cover several stages, and the order may differ. A Step the item adds that the section does not have is not a fault here; D4 deals with that. If the section gives no stages for the task, nothing can be missing. Use the section alone, not the page context. Fail only if a stage has no Step.

D2. Two things must both hold. First, the Safety note names something specific that goes wrong when these steps are done: a failure, a loss or a wrong result. A restated instruction, a general caution, or advice to make a backup with no stated loss does not count, and neither does a risk of something these steps do not do. Second, that risk is stated in the source or is on the hazard list. Either origin is enough: a risk the source states passes although it is not on the hazard list. Fail if the risk is in neither.

D3. Collect every tool, panel, tab, menu path, button, mode, dialog and keyboard shortcut the item names, from Tools, Answer, Steps, Safety and Tips. Look for each one in the source. For this dimension the page context counts exactly as the section does: a name found only in the page context is in the source. A name passes when the source has that control, even if the item words it a little differently, and when it is the same shortcut written differently (Shift+A, SHIFT + A). A name fails when the source has no such control: a tool, mode, panel, button or option that the item introduces and the source never mentions. It also fails when the item puts a control in a place the source does not give for it, or gives a menu path that skips or changes a level of the source's path; compare each path with the source level by level. Blender, Bonsai and the IFC schema from the setup line are not names to check.

D4. Read four parts in turn: the Answer, the Steps, the Safety note, the Tips. In each part take one statement at a time. For each statement about what the software does, what happens, when something applies or why, find where the source says it. Fail if one statement in any part goes beyond the source. Read the Safety note and the Tips as closely as the Steps. The usual ways an item goes beyond its source: it turns one case into a rule (always, never, any, every); it adds a reason, a benefit or a consequence the source does not state; it adds a detail of the interface the source does not give, such as an icon or a color; it carries what the source says about one tool or object over to another; it says the procedure holds for a version the source does not name; it changes a number, a name or a condition, or leaves out a condition the source attaches. Two things are not claims: naming the starting point of the steps (an open project, the object they act on), and telling the reader where to look for what the source does not cover.

D5. The question must say what the user wants to do, and the answer must address it. The item must also say what has to be in place before step 1: an open project, a loaded model or a selected object, whichever this task starts from. Look for the words in the Problem, the Answer or the first Step. A prerequisite that is only implied is not stated. Fail if the item starts acting on something it never says must be there.

D6. Look for one tip that does all three: it is about this task, it is not one of the Steps said again, and the source supports what it says. Fail if no tip does.

For each dimension write the reason first, then the verdict. The reason reports what the check found. Keep every reason under 60 words and do not argue with yourself in it:

- D1: the task asked about, then each stage with its Step, such as "stages 1-2: step 1; stage 3: none". Name a missing stage.
- D2: the risk the note names and where it comes from: the source, the hazard list, or neither.
- D3: each name the source does not have, and each place or path that differs from the source; or how many names you checked.
- D4: one finding for each part, such as "Answer: ok. Steps: ok. Safety: [the statement]. Tips: ok." Give a statement that goes beyond the source in the item's own words.
- D5: the words that state the prerequisite, or what is missing.
- D6: the tip that passes, or why none does.

Return one JSON object with exactly these keys: answer_completeness, safety_specificity, tool_realism, scope_appropriateness, context_clarity, tip_usefulness. Each key holds an object with "reason" (a string) and "passed" (true or false).
