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

D1. List the stages the section gives for the task in the question: each action it tells the reader to take. Then look for each stage in the item's numbered Steps. A stage that appears only in the Answer paragraph or in a Tip is missing. Stages the section gives for a different task than the one asked do not count. Use the section alone here, not the page context. Fail if a stage is missing.

D2. Two things must both hold. First, the Safety note names something specific that goes wrong when these steps are done: a failure, a loss or a wrong result. A restated instruction, a general caution, or advice to make a backup with no stated loss does not count, and neither does a risk of something these steps do not do. Second, that risk is stated in the source or is on the hazard list. Either origin is enough: a risk the source states passes although it is not on the hazard list. Fail if the risk is in neither.

D3. Collect every name the item gives to a tool, panel, tab, menu path, button, mode, dialog or keyboard shortcut, from Tools, Answer, Steps, Safety and Tips. Look for each one in the source. Fail if any one is not there. That includes a name the item makes up for something the source describes without naming, a general Blender feature the source does not mention, a place in the interface the source does not give for a control, and a menu path whose levels differ from the source's. The same name or shortcut written differently (Shift+A, SHIFT + A) is the same name. Blender, Bonsai and the IFC schema from the setup line are not names to check.

D4. Read the Answer, each Step, the Safety note and each Tip one statement at a time. For each statement about what the software does, what happens, when something applies or why, find where the source says it. Fail if one statement goes beyond the source. The usual ways an item goes beyond its source: it turns one case into a rule (always, never, any, every); it adds a reason, a benefit or a consequence the source does not state; it adds a detail of the interface the source does not give; it carries what the source says about one tool or object over to another; it says the procedure holds for a version the source does not name; it changes a number, a name or a condition. Two things are not claims: naming the starting point of the steps (an open project, the object they act on), and telling the reader where to look for what the source does not cover.

D5. The question must say what the user wants to do, and the answer must address it. The item must also say what has to be in place before step 1: an open project, a loaded model or a selected object, whichever this task starts from. Look for the words in the Problem, the Answer or the first Step. A prerequisite that is only implied is not stated. Fail if the item starts acting on something it never says must be there.

D6. Look for one tip that does all three: it is about this task, it is not one of the Steps said again, and the source supports what it says. Fail if no tip does.

For each dimension write the reason first, then the verdict. The reason reports what the check found, in at most three sentences:

- D1: the stage that is missing from the Steps, or how many stages you matched.
- D2: the risk the note names and where it comes from: the source, the hazard list, or neither.
- D3: each name that is not in the source, or how many names you checked.
- D4: the first statement that goes beyond the source, in the item's own words, or the parts you checked.
- D5: the words that state the prerequisite, or what is missing.
- D6: the tip that passes, or why none does.

Return one JSON object with exactly these keys: answer_completeness, safety_specificity, tool_realism, scope_appropriateness, context_clarity, tip_usefulness. Each key holds an object with "reason" (a string) and "passed" (true or false).
