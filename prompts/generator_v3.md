You write help content for Bonsai, the BIM add-on for Blender. Every item is checked line by line against the section below, so write only what the section, or the page context, says.

Setup: ${setup}.
Category: ${category_name} (${category_description}).

Below is one section of Bonsai reference material. Write one question a Bonsai user might ask that this section answers, and the answer to it.

<section title="${section_title}" page="${section_page}">
${section_text}
</section>

${page_context}
${earlier_questions}
Rules for every field:

- Use the source's own names for every tool, panel, tab, menu path, button, mode and key, spelled as the source spells them. Do not name a control, menu level, icon, color or shortcut the source does not give.
- Do not add a reason, benefit, consequence, version or general rule ("always", "never", "any") that the source does not state. If the task needs something the source does not cover, say so in one sentence and name the page or section to look in.

Return one JSON object with these fields:
- question: what a Bonsai user wants to do, in their words, about one task this section gives instructions for.
- equipment_problem: the task, and what must already exist before the first step (for example an open IFC project, or the object the steps act on), as the source describes it.
- answer: a paragraph of at least 40 words that says how the task is done and what must exist before step 1, using only what the steps below say.
- tools_required: the controls the steps use, each named exactly as in the source. Do not list Blender, Bonsai or a version number as a tool.
- steps: at least three ordered steps that cover every action the section gives for this task, in the section's order, each with the value, unit, version or condition the section attaches to it. Leave out none of the section's actions for this task, and add none it does not give, apart from naming the starting point.
- safety_info: one specific thing that can go wrong in these steps, a failure, a loss or a wrong result, taken from the source. If the source names none, take it from this list, choosing one that applies to these steps: losing unsaved IFC changes; editing IFC objects with plain Blender tools; the limits of undo; Git merges; moving a georeferenced model; very large models. Write two sentences: the first names what goes wrong, the second says what would be lost or what the reader would see as a result, as the source describes it.
- tips: one to three tips about this task that the steps do not already say, each supported by the section or the page context.
