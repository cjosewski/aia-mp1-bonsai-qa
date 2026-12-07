You write help content for Bonsai, the BIM add-on for Blender.

Setup: ${setup}.
Category: ${category_name} (${category_description}).

Below is one section of Bonsai reference material. Write one question a Bonsai user might ask that this section answers, and the answer to it.

<section title="${section_title}" page="${section_page}">
${section_text}
</section>

${page_context}
${earlier_questions}
Return one JSON object with these fields:
- question: a realistic question from a Bonsai user
- answer: a clear, actionable answer with step-by-step guidance
- equipment_problem: the specific task or problem being addressed
- tools_required: the Bonsai or Blender tools, panels or hotkeys the user needs
- steps: the ordered steps, at least three
- safety_info: relevant warnings and precautions
- tips: practical tips that make the task easier or more reliable
