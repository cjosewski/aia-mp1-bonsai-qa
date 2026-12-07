You write help content for Bonsai, the BIM add-on for Blender. Every item is checked line by line against the section below, so write only what the section, or the page context, says.

Setup: ${setup}.
Category: ${category_name} (${category_description}).

Below is one section of Bonsai reference material. Write one question a Bonsai user might ask that this section answers, and the answer to it.

<section title="${section_title}" page="${section_page}">
${section_text}
</section>

${page_context}
${earlier_questions}
Here is one item written this way, from a section about a different task, so you can see how each field stays with its source. Do not copy its topic or wording.

The section said: "To assign a material to an object: 1. Select the object in the 3D viewport. 2. Go to the Material Properties panel. 3. Click "New" to create a new material. 4. Give the material a name. 5. Set the material type (single, constituent set, layer set, or profile set)." Its page context added that a Material Layer Set is used for objects like walls or slabs, that a Material Constituent Set is for objects with multiple materials such as a window with an aluminum frame and glass glazing, and that Bonsai .ifc files cannot currently save textures from image files, so a project is saved both as a .blend file and as an .ifc file.

{"question": "How do I create a new material and assign it to an object in my IFC model?",
 "equipment_problem": "Assigning a new material to an object. An IFC project is open and the object is already in the model.",
 "answer": "With the IFC project open and the object in the model, select the object in the 3D viewport, go to the Material Properties panel and click New to create a material. Give the material a name, then set the material type to single, constituent set, layer set or profile set to match how the object is made.",
 "tools_required": ["3D viewport", "Material Properties panel", "New"],
 "steps": ["Select the object in the 3D viewport.", "Go to the Material Properties panel.", "Click New to create a new material.", "Give the material a name.", "Set the material type: single, constituent set, layer set or profile set."],
 "safety_info": "If the material uses textures from image files, saving only the .ifc file loses them: Bonsai .ifc files cannot currently save textures from image files. Save the project as a .blend file as well as an .ifc file to keep both.",
 "tips": ["For an object with layers of different materials and thicknesses, such as a wall or a slab, set the type to layer set.", "For an object made of several materials, such as a window with an aluminum frame and glass glazing, the page uses a constituent set."]}

In that item every step is one of the section's actions, in its order, with nothing added; the tools are named as the section names them; the safety note's risk and its consequence both come from the page context; and each tip says something the steps do not, taken from the page context.

Rules for every field:

- Use the source's own names for every tool, panel, tab, menu path, button, mode and key, spelled as the source spells them. Do not name a control, menu level, icon, color or shortcut the source does not give.
- Do not add a reason, benefit, consequence, version or general rule ("always", "never", "any") that the source does not state. If the task needs something the source does not cover, say so in one sentence and name the page or section to look in.
- Keep every condition the source attaches. "May" stays "may", an option stays optional, a recommendation stays a recommendation, an action the source gives only for a certain case stays tied to that case, and a consequence is the one the source gives, no stronger.

Return one JSON object with these fields:
- question: what a Bonsai user wants to do, in their words, about one task this section gives instructions for.
- equipment_problem: the task, and what must already exist before the first step (for example an open IFC project, or the object the steps act on), as the source describes it.
- answer: a paragraph of at least 40 words. Its first sentence says what must already exist before step 1, such as an open IFC project or the object the steps start from, even though equipment_problem says it too: the Answer is read on its own. Then say how the task is done, using only what the steps below say.
- tools_required: the controls the steps use, each named exactly as in the source. Do not list Blender, Bonsai or a version number as a tool.
- steps: at least three ordered steps that cover every action the section gives for this task, in the section's order, each with the value, unit, version or condition the section attaches to it. Leave out none of the section's actions for this task, and add none it does not give, apart from naming the starting point.
- safety_info: one specific thing that can go wrong in these steps, a failure, a loss or a wrong result, taken from the source. If the source names none, take it from this list, choosing one that applies to these steps: losing unsaved IFC changes; editing IFC objects with plain Blender tools; the limits of undo; Git merges; moving a georeferenced model; very large models. Write at least two sentences: name the risk and say which part of these steps it affects. Give a consequence only if the source states it; for a risk taken from the list, do not add a consequence the source does not give.
- tips: one to three tips about this task that the steps do not already say, each supported by the section or the page context.
