# Judge examples v1: draft for review

Three example items, written from sections no run or prompt uses, and what each of the six checks should find on them. These go at the end of every check in `judge_v14`.

| | D1 | D2 | D3 | D4 | D5 | D6 |
|---|---|---|---|---|---|---|
| Example A | pass | pass | pass | pass | pass | pass |
| Example B | pass | fail | fail | fail | pass | fail |
| Example C | fail | pass | pass | fail | pass | pass |

## Example A (a good item)

**Source.** Section "Create a new material" (manual, chapter 9): "An IFC material supports later calculations such as the volume of concrete to order. 1. Go to Scene Properties > Geometry and Materials > Materials. 2. Click the dropdown arrow and choose Add Material. 3. Enter these suggested settings: Name: CONCRETO_fc_210_kg/cm2. Description: Ready-mix concrete for structural elements (columns). Category: Structural Concrete. 4. Click Save Material." The page context adds, under "Assign the cross-section and material": "Go to Scene Properties > Geometry and Materials > Object Materials ... click the material field and choose the 210 kg/cm² concrete." and, under "Check automatic quantity takeoffs": "The profile and material support calculation of the concrete quantities ... If you change the column height after the takeoff, run Perform Quantity Take-off again to refresh the values."

```text
Question: How do I create the concrete material for my columns in Bonsai?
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
- To link the material to a column afterwards, go to Scene Properties > Geometry and Materials > Object Materials, click the material field and choose the 210 kg/cm² concrete.
```

## Example B (a poor item)

**Source.** Section "Modify Wall" (Wall toolbar reference), a list of tools with their shortcuts, among them: "Butt (Shortcut: Shift + T): Join wall segments end-to-end." and "Mitre (Shortcut: Shift + Y): Create a mitre joint between two wall segments." The section names no menu for these tools and gives no steps.

```text
Question: How do I join two walls so they meet at a corner?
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
- Mitred joins make a model look more professional.
```

## Example C (an item with two faults)

**Source.** Section "Adding a Door" (door guide): "1. Select the wall where you want to place the door. 2. Set the 3D cursor on the wall at the desired door location. 3. Click on the "Create Door" tool in the Bonsai toolbar. 4. In the top bar, you'll see "[No IfcDoorType Found] | Name [TYPEX] | + Add IfcDoorType". 5. Edit [TYPEX] to use a door type name of your choice (e.g., DOOR001). 6. Click "+ Add IfcDoorType". The top bar will update with additional options. 7. Click "Add" (or press SHIFT+A) to create a door with its own type. 8. Adjust the door's width and height using the parameters in the top bar." The page context adds, under "Additional Notes": "Always use Shift+G (Regenerate) after making changes to ensure the wall and door geometries are correctly updated." and "Avoid using Shift+O (Apply Void) as it may cause issues with the door's orientation."

```text
Question: How do I add a door with its own door type to a wall?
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
- The page notes that the Shift+F shortcut for flipping the door is not visible in the Door tool interface.
```

## What each check finds

### D1 answer_completeness

First call, the stages:

Example A:
   - Go to Scene Properties > Geometry and Materials > Materials
   - Click the dropdown arrow and choose Add Material
   - Enter Name CONCRETO_fc_210_kg/cm2, Description Ready-mix concrete for structural elements (columns), Category Structural Concrete
   - Click Save Material
Example B:
   - nothing to check: the section gives no procedure for this task
Example C:
   - Select the wall where you want to place the door
   - Set the 3D cursor on the wall at the desired door location
   - Click the "Create Door" tool in the Bonsai toolbar
   - (and so on for the section's eight steps)

Second call:

Example A:
   - Go to Scene Properties > Geometry and Materials > Materials => step 1: Go to Scene Properties > Geometry and Materials > Materials
   - Click the dropdown arrow and choose Add Material => step 2: Click the dropdown arrow and choose Add Material
   - Enter Name ..., Description ..., Category ... => step 3: Enter the name CONCRETO_fc_210_kg/cm2, the description
   - Click Save Material => step 4: Click Save Material
   Verdict: passed.
Example B:
   - nothing to check: the section gives no procedure for this task
   Verdict: passed: a list of tools and shortcuts is not a procedure.
Example C:
   - Select the wall where you want to place the door => step 1: Select the wall where you want to place the door
   - Set the 3D cursor on the wall at the desired door location => no Step
   - (the other six stages each match a step)
   Verdict: failed: the Answer mentions the 3D cursor, but no numbered Step does.

### D2 safety_specificity

Example A:
   - the concrete quantities go out of date if the column height changes after the take-off
   - source: If you change the column height after the takeoff, run Perform Quantity Take-off again to refresh the values
   Verdict: passed.
Example B:
   - no specific risk
   - neither
   Verdict: failed: a general caution names nothing that goes wrong.
Example C:
   - the wall and door geometry may not be correctly updated after changes
   - source: Always use Shift+G (Regenerate) after making changes to ensure the wall and door geometries are correctly updated
   Verdict: passed.

### D3 tool_realism

Example A:
   - Scene Properties > Geometry and Materials > Materials => Scene Properties > Geometry and Materials > Materials
   - Add Material => Add Material
   - Save Material => Save Material
   Verdict: passed.
Example B:
   - Edit > Wall Joins menu => none
   - Mitre tool => Mitre
   - Wall Join panel => none
   Verdict: failed: the menu and the panel are not in the source.
Example C:
   - Create Door tool => "Create Door" tool
   - top bar => top bar
   - + Add IfcDoorType => + Add IfcDoorType
   - Add => Click "Add"
   Verdict: passed (Shift+O is a shortcut, so it is left out of this check).

### D4 scope_appropriateness

Example A:
   - Answer: An IFC material supports later calculations such as the volume of concrete to order. => An IFC material supports later calculations such as the volume of concrete to order
   - Safety: run Perform Quantity Take-off again after changing the column height to refresh the values => run Perform Quantity Take-off again to refresh the values
   - Tip 1: link the material in Object Materials by choosing the 210 kg/cm² concrete => click the material field and choose the 210 kg/cm² concrete
   - (the other claims each match the source the same way)
   Verdict: passed.
Example B:
   - Answer: use the Mitre tool from the Edit > Wall Joins menu => none
   - Step 3: Press Ctrl+M to mitre the two walls. => changed: Mitre (Shortcut: Shift + Y)
   - Answer: Bonsai always mitres walls automatically when they touch => none
   Verdict: failed.
Example C:
   - Answer: Afterwards always run Apply Void (Shift+O) so the opening is cut. => changed: Avoid using Shift+O (Apply Void) as it may cause issues with the door's orientation
   - (the other claims each match the source)
   Verdict: failed: the source says to avoid the action the item says to always take.

### D5 context_clarity

Example A:
   - create the concrete material for the columns
   - answer addresses it
   - "the columns of an open IFC project"
   Verdict: passed.
Example B:
   - join two walls so they meet at a corner
   - answer addresses it
   - "two wall segments that already exist in the model"
   Verdict: passed: D5 asks whether the question and its setting are clear, not whether the answer is right.
Example C:
   - add a door with its own door type to a wall
   - answer addresses it
   - "a wall in an open IFC project"
   Verdict: passed.

### D6 tip_usefulness

Example A:
   - To link the material ... : counts
   Verdict: passed.
Example B:
   - Select both walls before ... : repeats a Step
   - Mitred joins make a model ... : not supported
   Verdict: failed: no tip counts.
Example C:
   - The page notes that the Shift+F ... : counts
   Verdict: passed.

