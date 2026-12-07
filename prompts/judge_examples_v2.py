"""The five worked examples for judge_v16, written once.

Running this file writes prompts/judge_v16.toml (judge_v15's model settings, the D5
check brought back to the rubric's anchor, and five examples added to each check) and
docs/judge_examples_v2.md (the same examples, for review).

The examples are written from five sections that no generated item, labeled item or
other prompt uses: the manual's "Create a new material" (chapter 9) and "Define the
beam type" (chapter 10), the Wall toolbar's "Modify Wall" list, the door guide's
"Adding a Door", and the quickstart's "Finding the location of objects". Examples A
and D pass every dimension; B, C and E fail some.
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
Answer: With the IFC project and its columns open, go to Scene Properties > Geometry and Materials > Materials, click the dropdown arrow and choose Add Material, fill in the name, description and category, and click Save Material. The manual suggests the name CONCRETO_fc_210_kg/cm2, the description "Ready-mix concrete for structural elements (columns)" and the category Structural Concrete. An IFC material supports later calculations such as the volume of concrete to order.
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
Answer: With the IFC project open and the wall in place, select the wall, set the 3D cursor where the door goes, and click Create Door in the Bonsai toolbar. Name the new type in the top bar, click + Add IfcDoorType, then click Add (or press SHIFT+A) and set the width and height in the top bar. Afterwards always run Apply Void (Shift+O) so the opening is cut.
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
    "D": {
        "label": "Example D (a good item, worded in its own way)",
        "source": (
            'Section "Define the beam type" (manual, chapter 10): "In BIM, Types carry the technical '
            "information about the element. 1. In the left Viewport toolbar, select Multi Object Tool "
            "(large cube icon). 2. Press N to open the right sidebar. Click the Bonsai or Tool tab if "
            "the options are hidden. 3. Find the class selector and choose IfcBeam. 4. Click Launch "
            "Type Manager to open the project's beam library. 5. Select a predefined rectangular beam "
            "and choose Duplicate from its gear menu. 6. Use a name that identifies the section and "
            "material, such as VP_30x50_CONCRETO210 (30 × 50 cm main beam in 210 kg/cm² concrete).\" "
            'The page context adds, under "Place the beam in the model": "Under Multi Object Tool > '
            "Tool, find Alignment and choose Top Centre. Top places the top face at finished floor "
            'level ... The beam depth extends downward." and "draw between the inner faces of the '
            'supports to avoid double-counting beam and column volumes at the joint."'
        ),
        "item": """Question: How do I set up a beam type for a 30 × 50 cm concrete beam before I place beams?
Problem: Creating a beam type in an open IFC project, before any beams are placed.
Answer: With the IFC project open, pick the Multi Object Tool in the left toolbar, open the sidebar with N (switching to the Bonsai or Tool tab if the options are hidden), set the class to IfcBeam and open the Type Manager. Duplicate a predefined rectangular beam there and give the copy a name that says its section and material, such as VP_30x50_CONCRETO210. In BIM, types hold an element's technical information.
Tools:
- Multi Object Tool (large cube icon)
- right sidebar
- class selector
- Launch Type Manager
- gear menu > Duplicate
Steps:
1. In the viewport's left toolbar, choose the Multi Object Tool, the large cube icon.
2. Press N for the right sidebar; if the options are hidden, click the Bonsai or Tool tab.
3. In the class selector choose IfcBeam, then click Launch Type Manager to open the project's beam library.
4. Pick a predefined rectangular beam and duplicate it from its gear menu.
5. Name the copy after its section and material, for example VP_30x50_CONCRETO210 for a 30 × 50 cm main beam in 210 kg/cm² concrete.
Safety: When you later place the beam, draw it between the inner faces of its supports; otherwise the beam and column volumes are double-counted at the joint.
Tips:
- Before drawing the beam, set Alignment to Top Centre under Multi Object Tool > Tool, so the top face sits at finished floor level and the depth extends downward.""",
    },
    "E": {
        "label": "Example E (an item with two faults)",
        "source": (
            'Section "Finding the location of objects" (quickstart): "Every object in the built '
            "environment has a location in the world ... You've already seen this hierarchy of spaces "
            "in the Properties > Project Overview > Spatial Decomposition panel, where an IFC project "
            "is broken down into site, building, storeys, and spaces. Sometimes, objects may have "
            "multiple relevant locations, such as a multi-storey column which can be related to "
            "multiple building storeys. Even in these cases, IFC enforces one location to be its "
            "primary location, known as its Spatial Container. If you click on any object, you can see "
            "its location in the Properties > Object Information > Spatial Container panel. Press the "
            'Select Icon to select all objects that are in the same location."'
        ),
        "item": """Question: How do I find out which storey or space an object in my model belongs to?
Problem: Finding an object's location in the spatial hierarchy of an IFC model that is already open.
Answer: Click the object, then look at Properties > Object Information > Spatial Container, which shows its primary location, such as the building storey a wall is in. Press the Select Icon there to select the other objects in the same location.
Tools:
- Properties > Object Information > Spatial Container panel
- Select Icon
Steps:
1. Click on the object.
2. Look at the Properties > Object Information > Spatial Container panel to see its location.
3. Press the Select Icon to select all objects that are in the same location.
Safety: For an object with several relevant locations, such as a multi-storey column, the panel shows only the one primary location that IFC enforces, so do not read it as the only storey the column relates to.
Tips:
- The whole hierarchy of site, building, storeys and spaces is in the Properties > Project Overview > Spatial Decomposition panel.
- Pressing the Select Icon selects every object in the building.""",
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
            "D": [
                "In the left Viewport toolbar, select Multi Object Tool (large cube icon)",
                "Press N to open the right sidebar; click the Bonsai or Tool tab if the options are hidden",
                "Find the class selector and choose IfcBeam",
                "Click Launch Type Manager to open the project's beam library",
                "Select a predefined rectangular beam and choose Duplicate from its gear menu",
                "Use a name that identifies the section and material, such as VP_30x50_CONCRETO210",
                "(\"In BIM, Types carry the technical information\" describes; it is not a stage)",
            ],
            "E": [
                "Click on any object",
                "See its location in the Properties > Object Information > Spatial Container panel",
                "Press the Select Icon to select all objects that are in the same location",
                "(the sentences on the hierarchy and on multi-storey columns describe; they are not stages)",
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
            "D": (
                [
                    "In the left Viewport toolbar, select Multi Object Tool (large cube icon) => step 1: "
                    "choose the Multi Object Tool, the large cube icon",
                    "Press N to open the right sidebar; click the Bonsai or Tool tab if hidden => step 2: "
                    "Press N for the right sidebar; if the options are hidden, click the Bonsai or Tool tab",
                    "Find the class selector and choose IfcBeam => step 3: In the class selector choose IfcBeam",
                    "Click Launch Type Manager => step 3: then click Launch Type Manager",
                    "Select a predefined rectangular beam and choose Duplicate from its gear menu => step 4: "
                    "Pick a predefined rectangular beam and duplicate it from its gear menu",
                    "Use a name that identifies the section and material => step 5: Name the copy after its "
                    "section and material",
                ],
                "passed: one step may cover two stages, and a step in its own words covers a stage",
            ),
            "E": (
                [
                    "Click on any object => step 1: Click on the object",
                    "See its location in the Spatial Container panel => step 2: Look at the Properties > "
                    "Object Information > Spatial Container panel",
                    "Press the Select Icon => step 3: Press the Select Icon",
                ],
                "passed",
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
        "D": (
            [
                "beam and column volumes are double-counted at the joint",
                "source: draw between the inner faces of the supports to avoid double-counting beam and "
                "column volumes at the joint",
            ],
            "passed",
        ),
        "E": (
            [
                "the panel shows only the primary location, so it can be misread as the only storey",
                "source: IFC enforces one location to be its primary location, known as its Spatial Container",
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
        "D": (
            [
                "Multi Object Tool (large cube icon) => Multi Object Tool (large cube icon)",
                "right sidebar => right sidebar",
                "class selector => class selector",
                "Launch Type Manager => Launch Type Manager",
                "gear menu > Duplicate => choose Duplicate from its gear menu",
            ],
            "passed (N is a key, so it is left out of this check)",
        ),
        "E": (
            [
                "Properties > Object Information > Spatial Container panel => Properties > Object "
                "Information > Spatial Container panel",
                "Select Icon => Select Icon",
            ],
            "passed",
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
        "D": (
            [
                "Answer: In BIM, types hold an element's technical information. => In BIM, Types carry "
                "the technical information about the element",
                "Safety: draw the beam between the inner faces of its supports, or the volumes are "
                "double-counted at the joint => draw between the inner faces of the supports to avoid "
                "double-counting beam and column volumes at the joint",
                "Tip 1: Top Centre puts the top face at finished floor level, depth downward => Top places "
                "the top face at finished floor level",
                "(the other claims each match the source)",
            ],
            "passed: saying the same thing in other words matches",
        ),
        "E": (
            [
                "Answer: the Spatial Container panel shows the object's primary location => IFC enforces "
                "one location to be its primary location, known as its Spatial Container",
                "Tip 2: Pressing the Select Icon selects every object in the building. => changed: Press "
                "the Select Icon to select all objects that are in the same location",
                "(the other claims each match the source)",
            ],
            "failed: the source limits the selection to objects in the same location",
        ),
    },
    "context_clarity": {
        "A": (
            [
                "create the concrete material for the columns",
                "answer addresses it",
                '"With the IFC project and its columns open"',
            ],
            "passed",
        ),
        "B": (
            [
                "join two walls so they meet at a corner",
                "answer addresses it",
                "prerequisite not stated in the answer",
            ],
            "failed: only the Problem says the walls already exist; the Answer starts at selecting them",
        ),
        "C": (
            [
                "add a door with its own door type to a wall",
                "answer addresses it",
                '"With the IFC project open and the wall in place"',
            ],
            "passed",
        ),
        "D": (
            [
                "set up a beam type for a 30 × 50 cm concrete beam",
                "answer addresses it",
                '"With the IFC project open"',
            ],
            "passed",
        ),
        "E": (
            [
                "find out which storey or space an object belongs to",
                "answer addresses it",
                "prerequisite not stated in the answer",
            ],
            "failed: the Problem says the model is already open, but the Answer never does",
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
        "D": (["Before drawing the beam, set Alignment ... : counts"], "passed"),
        "E": (
            [
                "The whole hierarchy of site, building ... : counts",
                "Pressing the Select Icon selects every object ... : not supported",
            ],
            "passed: one tip counts",
        ),
    },
}

D5_CHECK = """1. Write what the question says the user wants to do, as the first finding. If the question does not say, write "goal not stated".
2. Decide whether the answer addresses that goal. Write "answer addresses it" or "answer does not address it".
3. Decide whether the steps work inside an IFC project or on a model: creating, selecting, editing, measuring or viewing something in it. If they do, look in the Answer, and only the Answer, for the words that state what must already exist before step 1, such as an open IFC project or a loaded model, and write those words in quotation marks. If the Answer does not state it, write "prerequisite not stated in the answer", even when the Problem or the Steps say it. If the steps need no project or model, because they install something, change a setting, or work with files and folders, write "no project needed".

Pass if the question states the goal, the answer addresses it, and the third finding is not "prerequisite not stated in the answer". Fail otherwise."""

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
        "Five worked examples follow. They come from other sections than the one above; use "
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
    lines = ["How this check comes out on the five examples:"]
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
    # judge_v16 brings the D5 check back to the rubric's anchor: the Answer must state
    # what must exist before step 1 (from judge_v5 to judge_v15 the check accepted those
    # words anywhere in the Problem, the Answer or the Steps).
    data["dimensions"]["context_clarity"]["check"] = D5_CHECK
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
        "# judge_v16: Qwen3.5-122B-A10B with five worked examples in every check.\n"
        "#\n"
        "# Model settings as judge_v15 and judge_v10: Qwen3.5-122B-A10B, --reasoning-budget 0,\n"
        "# judge max_tokens 1500. Two changes from judge_v15:\n"
        "# - Five worked examples instead of three. Examples A and C now state in their Answer\n"
        "#   what must exist before step 1; D (a good item worded its own way) and E (a D4 and a\n"
        "#   D5 fault) are new.\n"
        "# - The D5 check is brought back to the rubric's anchor: the Answer itself must state\n"
        "#   what must exist before step 1. From judge_v5 to judge_v15 it accepted those words\n"
        "#   anywhere in the Problem, the Answer or the Steps.\n"
        "# The examples are kept in prompts/judge_examples_v2.py, which writes this file.\n\n"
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
    (ROOT / "prompts" / "judge_v16.toml").write_text(text, encoding="utf-8")

    review = [
        "# Judge examples v2: draft for review\n",
        "Five example items, written from sections no run or prompt uses, and what each of "
        "the six checks should find on them. These go at the end of every check in "
        "`judge_v16`, whose D5 check also returns to the rubric's anchor: the Answer itself "
        "must state what must exist before step 1.\n",
        "| | D1 | D2 | D3 | D4 | D5 | D6 |\n|---|---|---|---|---|---|---|",
    ]
    verdicts = {
        "A": ["pass"] * 6,
        "B": ["pass", "fail", "fail", "fail", "fail", "fail"],
        "C": ["fail", "pass", "pass", "fail", "pass", "pass"],
        "D": ["pass"] * 6,
        "E": ["pass", "pass", "pass", "fail", "fail", "pass"],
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
    (docs / "judge_examples_v2.md").write_text("\n".join(review) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
