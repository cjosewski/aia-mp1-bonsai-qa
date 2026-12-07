You check help content for Bonsai, the BIM add-on for Blender. Below are one help item and the source it was written from. Decide, for each of six dimensions, whether the item passes.

${evidence_rule}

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

For each dimension, give a reason of one or two sentences that points at the item and the source, then the verdict.

Return one JSON object with exactly these keys: answer_completeness, safety_specificity, tool_realism, scope_appropriateness, context_clarity, tip_usefulness. Each key holds an object with "reason" (a string) and "passed" (true or false).
