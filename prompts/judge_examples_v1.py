"""The three worked examples for judge_v14, written once.

Running this file writes prompts/judge_v14.toml (judge_v13 with the examples added to
each dimension's check) and docs/judge_examples_v1.md (the same examples, for review).

The examples are written from three sections that no generated item, labeled item or
other prompt uses: the manual's "Create a new material" (chapter 9), the Wall
toolbar's "Modify Wall" list, and the door guide's "Adding a Door". Example A passes
every dimension, Example B fails five of six, and Example C fails two.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EXAMPLES = {
    "A": {
        "label": "Example A (a good item)",
        "source": (
            'Section "Create a new material" (manual, chapter 9): "An IFC material supports later '
            "calculations such as the volume of concrete to order. 1. Go to Scene Properties > "
            "Geometry and Materials > Materials. 2. Click the dropdown arrow and choose Add Material. "
            "3. Enter these suggested settings: Name: CONCRETO_fc_210_kg/cm2. Description: Ready-mix "
            "concrete for structural elements (columns). Category: Structural Concrete. 4. Click Save "
            'Material." The page context adds, under "Assign the cross-section and material": "Go to '
            "Scene Properties > Geometry and Materials > Object Materials ... click the material field "
            'and choose the 210 kg/cm² concrete." and, under "Check automatic quantity takeoffs": "The '
            "profile and material support calculation of the concrete quantities ... If you change "
            'the column height after the takeoff, run Perform Quantity Take-off again to refresh the values."'
        ),
        "item": """Question: How do I create the concrete material for my columns in Bonsai?
Problem: Creating an IFC material for the columns of an open IFC project.
Answer: Open Scene Properties > Geometry and Materials > Materials, click the dropdown arrow and choose Add Material, fill in the name, description and category, and click Save Material. The manual suggests the name CONCRETO_fc_210_kg/cm2, the description "Ready-mix concrete for structural elements (columns)" and the category Structural Concrete. An IFC material supports later calculations such as the volume of concrete to order.
Tools:
- Scene Properties > Geometry and Materials > Materials
- Add Material
- Save Material
Steps:
1. Go to Scene Properties > Geometry and Materials > Materials.
2. Click the dropdown arrow and choose Add Material.
3. Enter the name CONCRETO_fc_210_kg/cm2, the description "Ready-mix concrete for structural elements (columns)" and the category Structural Concrete.
4. Click Save Material.
Safety: The concrete quantities this material supports come from a quantity take-off, and they go out of date if you change the column height afterwards. Run Perform Quantity Take-off again to refresh the values.
Tips:
- To link the material to a column afterwards, go to Scene Properties > Geometry and Materials > Object Materials, click the material field and choose the 210 kg/cm² concrete.""",
    },
    "B": {
        "label": "Example B (a poor item)",
        "source": (
            'Section "Modify Wall" (Wall toolbar reference), a list of tools with their shortcuts, '
            'among them: "Butt (Shortcut: Shift + T): Join wall segments end-to-end." and "Mitre '
            '(Shortcut: Shift + Y): Create a mitre joint between two wall segments." The section '
            "names no menu for these tools and gives no steps."
        ),
        "item": """Question: How do I join two walls so they meet at a corner?
Problem: Joining two wall segments that already exist in the model.
Answer: Select both walls and use the Mitre tool from the Edit > Wall Joins menu, or press Ctrl+M. Bonsai always mitres walls automatically when they touch, so this is only needed for walls made in older versions.
Tools:
- Edit > Wall Joins menu
- Mitre tool
- Wall Join panel
Steps:
1. Select the first wall in the 3D viewport.
2. Shift-click the second wall.
3. Press Ctrl+M to mitre the two walls.
Safety: Be careful when editing your model and save your work often.
Tips:
- Select both walls before you mitre them.
- Mitred joins make a model look more professional.""",
    },
    "C": {
        "label": "Example C (an item with two faults)",
        "source": (
            'Section "Adding a Door" (door guide): "1. Select the wall where you want to place the '
            "door. 2. Set the 3D cursor on the wall at the desired door location. 3. Click on the "
            '"Create Door" tool in the Bonsai toolbar. 4. In the top bar, you\'ll see "[No IfcDoorType '
            'Found] | Name [TYPEX] | + Add IfcDoorType". 5. Edit [TYPEX] to use a door type name of '
            'your choice (e.g., DOOR001). 6. Click "+ Add IfcDoorType". The top bar will update with '
            'additional options. 7. Click "Add" (or press SHIFT+A) to create a door with its own type. '
            "8. Adjust the door's width and height using the parameters in the top bar.\" The page "
            'context adds, under "Additional Notes": "Always use Shift+G (Regenerate) after making '
            "changes to ensure the wall and door geometries are correctly updated.\" and \"Avoid using "
            "Shift+O (Apply Void) as it may cause issues with the door's orientation.\""
        ),
        "item": """Question: How do I add a door with its own door type to a wall?
Problem: Adding a door with a new door type to a wall in an open IFC project.
Answer: Select the wall, set the 3D cursor where the door goes, and click Create Door in the Bonsai toolbar. Name the new type in the top bar, click + Add IfcDoorType, then click Add (or press SHIFT+A) and set the width and height in the top bar. Afterwards always run Apply Void (Shift+O) so the opening is cut.
Tools:
- Create Door tool
- top bar
- + Add IfcDoorType
- Add
Steps:
1. Select the wall where you want to place the door.
2. Click the Create Door tool in the Bonsai toolbar.
3. In the top bar, find "[No IfcDoorType Found] | Name [TYPEX] | + Add IfcDoorType".
4. Edit [TYPEX] to a door type name of your choice, such as DOOR001.
5. Click + Add IfcDoorType; the top bar shows more options.
6. Click Add, or press SHIFT+A, to create a door with its own type.
7. Adjust the door's width and height with the parameters in the top bar.
Safety: After changes, the wall and door geometry may not be correctly updated. Use Shift+G (Regenerate) after making changes, as the page advises.
Tips:
- The page notes that the Shift+F shortcut for flipping the door is not visible in the Door tool interface.""",
    },
}

# What each check finds on each example, in that check's own finding format.
OUTCOMES = {
    "answer_completeness": {
        "prepare": {
            "A": [
                "Go to Scene Properties > Geometry and Materials > Materials",
                "Click the dropdown arrow and choose Add Material",
                "Enter Name CONCRETO_fc_210_kg/cm2, Description Ready-mix concrete for "
                "structural elements (columns), Category Structural Concrete",
                "Click Save Material",
            ],
            "B": ["nothing to check: the section gives no procedure for this task"],
            "C": [
                "Select the wall where you want to place the door",
                "Set the 3D cursor on the wall at the desired door location",
                'Click the "Create Door" tool in the Bonsai toolbar',
                "(and so on for the section's eight steps)",
            ],
        },
        "check": {
            "A": (
                [
                    "Go to Scene Properties > Geometry and Materials > Materials => step 1: Go to "
                    "Scene Properties > Geometry and Materials > Materials",
                    "Click the dropdown arrow and choose Add Material => step 2: Click the dropdown "
                    "arrow and choose Add Material",
                    "Enter Name ..., Description ..., Category ... => step 3: Enter the name "
                    "CONCRETO_fc_210_kg/cm2, the description",
                    "Click Save Material => step 4: Click Save Material",
                ],
                "passed",
            ),
            "B": (
                ["nothing to check: the section gives no procedure for this task"],
                "passed: a list of tools and shortcuts is not a procedure",
            ),
            "C": (
                [
                    "Select the wall where you want to place the door => step 1: Select the wall "
                    "where you want to place the door",
                    "Set the 3D cursor on the wall at the desired door location => no Step",
                    "(the other six stages each match a step)",
                ],
                "failed: the Answer mentions the 3D cursor, but no numbered Step does",
            ),
        },
    },
    "safety_specificity": {
        "A": (
            [
                "the concrete quantities go out of date if the column height changes after the take-off",
                "source: If you change the column height after the takeoff, run Perform Quantity "
                "Take-off again to refresh the values",
            ],
            "passed",
        ),
        "B": (["no specific risk", "neither"], "failed: a general caution names nothing that goes wrong"),
        "C": (
            [
                "the wall and door geometry may not be correctly updated after changes",
                "source: Always use Shift+G (Regenerate) after making changes to ensure the wall "
                "and door geometries are correctly updated",
            ],
            "passed",
        ),
    },
    "tool_realism": {
        "A": (
            [
                "Scene Properties > Geometry and Materials > Materials => Scene Properties > "
                "Geometry and Materials > Materials",
                "Add Material => Add Material",
                "Save Material => Save Material",
            ],
            "passed",
        ),
        "B": (
            [
                "Edit > Wall Joins menu => none",
                "Mitre tool => Mitre",
                "Wall Join panel => none",
            ],
            "failed: the menu and the panel are not in the source",
        ),
        "C": (
            [
                'Create Door tool => "Create Door" tool',
                "top bar => top bar",
                "+ Add IfcDoorType => + Add IfcDoorType",
                "Add => Click \"Add\"",
            ],
            "passed (Shift+O is a shortcut, so it is left out of this check)",
        ),
    },
    "scope_appropriateness": {
        "A": (
            [
                "Answer: An IFC material supports later calculations such as the volume of concrete "
                "to order. => An IFC material supports later calculations such as the volume of "
                "concrete to order",
                "Safety: run Perform Quantity Take-off again after changing the column height to "
                "refresh the values => run Perform Quantity Take-off again to refresh the values",
                "Tip 1: link the material in Object Materials by choosing the 210 kg/cm² concrete "
                "=> click the material field and choose the 210 kg/cm² concrete",
                "(the other claims each match the source the same way)",
            ],
            "passed",
        ),
        "B": (
            [
                "Answer: use the Mitre tool from the Edit > Wall Joins menu => none",
                "Step 3: Press Ctrl+M to mitre the two walls. => changed: Mitre (Shortcut: Shift + Y)",
                "Answer: Bonsai always mitres walls automatically when they touch => none",
            ],
            "failed",
        ),
        "C": (
            [
                "Answer: Afterwards always run Apply Void (Shift+O) so the opening is cut. => "
                "changed: Avoid using Shift+O (Apply Void) as it may cause issues with the door's "
                "orientation",
                "(the other claims each match the source)",
            ],
            "failed: the source says to avoid the action the item says to always take",
        ),
    },
    "context_clarity": {
        "A": (
            [
                "create the concrete material for the columns",
                "answer addresses it",
                '"the columns of an open IFC project"',
            ],
            "passed",
        ),
        "B": (
            [
                "join two walls so they meet at a corner",
                "answer addresses it",
                '"two wall segments that already exist in the model"',
            ],
            "passed: D5 asks whether the question and its setting are clear, not whether the "
            "answer is right",
        ),
        "C": (
            [
                "add a door with its own door type to a wall",
                "answer addresses it",
                '"a wall in an open IFC project"',
            ],
            "passed",
        ),
    },
    "tip_usefulness": {
        "A": (["To link the material ... : counts"], "passed"),
        "B": (
            [
                "Select both walls before ... : repeats a Step",
                "Mitred joins make a model ... : not supported",
            ],
            "failed: no tip counts",
        ),
        "C": (["The page notes that the Shift+F ... : counts"], "passed"),
    },
}

ORDER = [
    "answer_completeness",
    "safety_specificity",
    "tool_realism",
    "scope_appropriateness",
    "context_clarity",
    "tip_usefulness",
]
CODES = {name: f"D{n}" for n, name in enumerate(ORDER, start=1)}


def examples_block() -> str:
    """The three examples, as every check shows them."""
    parts = [
        "Three worked examples follow. They come from other sections than the one above; use "
        "them only to see where the line falls, never as a source for the item you judge."
    ]
    for key, example in EXAMPLES.items():
        parts.append(f"{example['label']}\nSource: {example['source']}\n<example_item>\n{example['item']}\n</example_item>")
    return "\n\n".join(parts)


def outcome_lines(findings: list[str], verdict: str) -> str:
    return "\n".join([*(f"   - {finding}" for finding in findings), f"   Verdict: {verdict}."])


def check_examples(name: str, prepare: bool = False) -> str:
    outcomes = OUTCOMES[name]
    if name == "answer_completeness":
        outcomes = outcomes["prepare" if prepare else "check"]
    lines = ["How this check comes out on the three examples:"]
    for key in EXAMPLES:
        value = outcomes[key]
        if prepare:
            lines.append(f"Example {key}:\n" + "\n".join(f"   - {stage}" for stage in value))
        else:
            findings, verdict = value
            lines.append(f"Example {key}:\n" + outcome_lines(findings, verdict))
    return "\n".join(lines)


def build() -> None:
    base = (ROOT / "prompts" / "judge_v13.toml").read_text(encoding="utf-8")
    data = tomllib.loads(base)
    block = examples_block()
    for name in ORDER:
        part = data["dimensions"][name]
        part["check"] = part["check"].rstrip() + "\n\n" + block + "\n\n" + check_examples(name) + "\n"
        if name == "answer_completeness":
            part["prepare"] = (
                part["prepare"].rstrip()
                + "\n\n"
                + block
                + "\n\n"
                + check_examples(name, prepare=True).replace(
                    "How this check comes out", "What this first part lists"
                )
                + "\n"
            )
    header = (
        "# judge_v14: judge_v13 with three worked examples in every check.\n"
        "#\n"
        "# Same model (gpt-oss-120b) and the same instructions as judge_v13. Each check now ends\n"
        "# with the same three example items, a good one and two with faults, and what that\n"
        "# check finds on each, in its own finding format. The examples are written from three\n"
        "# sections that no generated item, labeled item or other prompt uses; they are kept in\n"
        "# prompts/judge_examples_v1.py, which writes this file.\n\n"
    )
    out = [header]
    for key in ("opening", "closing", "cut_off_note"):
        out.append(f"{key} = '''\n{data[key].strip()}\n'''\n\n")
    for name in ORDER:
        part = data["dimensions"][name]
        out.append(f"[dimensions.{name}]\n")
        for field, value in part.items():
            if isinstance(value, str) and "\n" in value or field in ("check", "prepare"):
                out.append(f"{field} = '''\n{value.strip()}\n'''\n")
            elif isinstance(value, bool):
                out.append(f"{field} = {'true' if value else 'false'}\n")
            elif isinstance(value, list):
                out.append(f"{field} = {repr(value).replace(chr(39), chr(34))}\n")
            else:
                out.append(f'{field} = "{value}"\n')
        out.append("\n")
    text = "".join(out)
    assert tomllib.loads(text)["dimensions"].keys() == data["dimensions"].keys()
    (ROOT / "prompts" / "judge_v14.toml").write_text(text, encoding="utf-8")

    review = [
        "# Judge examples v1: draft for review\n",
        "Three example items, written from sections no run or prompt uses, and what each of "
        "the six checks should find on them. These go at the end of every check in "
        "`judge_v14`.\n",
        "| | D1 | D2 | D3 | D4 | D5 | D6 |\n|---|---|---|---|---|---|---|",
    ]
    verdicts = {
        "A": ["pass"] * 6,
        "B": ["pass", "fail", "fail", "fail", "pass", "fail"],
        "C": ["fail", "pass", "pass", "fail", "pass", "pass"],
    }
    for key in EXAMPLES:
        review.append(f"| Example {key} | " + " | ".join(verdicts[key]) + " |")
    for key, example in EXAMPLES.items():
        review.append(f"\n## {example['label']}\n\n**Source.** {example['source']}\n\n```text\n{example['item']}\n```")
    review.append("\n## What each check finds\n")
    for name in ORDER:
        review.append(f"### {CODES[name]} {name}\n")
        if name == "answer_completeness":
            review.append("First call, the stages:\n")
            review.append(check_examples(name, prepare=True).split("\n", 1)[1])
            review.append("\nSecond call:\n")
        review.append(check_examples(name).split("\n", 1)[1] + "\n")
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "judge_examples_v1.md").write_text("\n".join(review) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
