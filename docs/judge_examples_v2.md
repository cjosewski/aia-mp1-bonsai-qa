# Judge examples v2: draft for review

Five example items, written from sections no run or prompt uses, and what each of the six checks should find on them. These go at the end of every check in `judge_v16`, whose D5 check also returns to the rubric's anchor: the Answer itself must state what must exist before step 1.

| | D1 | D2 | D3 | D4 | D5 | D6 |
|---|---|---|---|---|---|---|
| Example A | pass | pass | pass | pass | pass | pass |
| Example B | pass | fail | fail | fail | fail | fail |
| Example C | fail | pass | pass | fail | pass | pass |
| Example D | pass | pass | pass | pass | pass | pass |
| Example E | pass | pass | pass | fail | fail | pass |

## Example A (a good item)

**Source.** Section "Create a new material" (manual, chapter 9): "An IFC material supports later calculations such as the volume of concrete to order. 1. Go to Scene Properties > Geometry and Materials > Materials. 2. Click the dropdown arrow and choose Add Material. 3. Enter these suggested settings: Name: CONCRETO_fc_210_kg/cm2. Description: Ready-mix concrete for structural elements (columns). Category: Structural Concrete. 4. Click Save Material." The page context adds, under "Assign the cross-section and material": "Go to Scene Properties > Geometry and Materials > Object Materials ... click the material field and choose the 210 kg/cm² concrete." and, under "Check automatic quantity takeoffs": "The profile and material support calculation of the concrete quantities ... If you change the column height after the takeoff, run Perform Quantity Take-off again to refresh the values."

```text
Question: How do I create the concrete material for my columns in Bonsai?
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
- The page notes that the Shift+F shortcut for flipping the door is not visible in the Door tool interface.
```

## Example D (a good item, worded in its own way)

**Source.** Section "Define the beam type" (manual, chapter 10): "In BIM, Types carry the technical information about the element. 1. In the left Viewport toolbar, select Multi Object Tool (large cube icon). 2. Press N to open the right sidebar. Click the Bonsai or Tool tab if the options are hidden. 3. Find the class selector and choose IfcBeam. 4. Click Launch Type Manager to open the project's beam library. 5. Select a predefined rectangular beam and choose Duplicate from its gear menu. 6. Use a name that identifies the section and material, such as VP_30x50_CONCRETO210 (30 × 50 cm main beam in 210 kg/cm² concrete)." The page context adds, under "Place the beam in the model": "Under Multi Object Tool > Tool, find Alignment and choose Top Centre. Top places the top face at finished floor level ... The beam depth extends downward." and "draw between the inner faces of the supports to avoid double-counting beam and column volumes at the joint."

```text
Question: How do I set up a beam type for a 30 × 50 cm concrete beam before I place beams?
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
- Before drawing the beam, set Alignment to Top Centre under Multi Object Tool > Tool, so the top face sits at finished floor level and the depth extends downward.
```

## Example E (an item with two faults)

**Source.** Section "Finding the location of objects" (quickstart): "Every object in the built environment has a location in the world ... You've already seen this hierarchy of spaces in the Properties > Project Overview > Spatial Decomposition panel, where an IFC project is broken down into site, building, storeys, and spaces. Sometimes, objects may have multiple relevant locations, such as a multi-storey column which can be related to multiple building storeys. Even in these cases, IFC enforces one location to be its primary location, known as its Spatial Container. If you click on any object, you can see its location in the Properties > Object Information > Spatial Container panel. Press the Select Icon to select all objects that are in the same location."

```text
Question: How do I find out which storey or space an object in my model belongs to?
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
- Pressing the Select Icon selects every object in the building.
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
Example D:
   - In the left Viewport toolbar, select Multi Object Tool (large cube icon)
   - Press N to open the right sidebar; click the Bonsai or Tool tab if the options are hidden
   - Find the class selector and choose IfcBeam
   - Click Launch Type Manager to open the project's beam library
   - Select a predefined rectangular beam and choose Duplicate from its gear menu
   - Use a name that identifies the section and material, such as VP_30x50_CONCRETO210
   - ("In BIM, Types carry the technical information" describes; it is not a stage)
Example E:
   - Click on any object
   - See its location in the Properties > Object Information > Spatial Container panel
   - Press the Select Icon to select all objects that are in the same location
   - (the sentences on the hierarchy and on multi-storey columns describe; they are not stages)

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
Example D:
   - In the left Viewport toolbar, select Multi Object Tool (large cube icon) => step 1: choose the Multi Object Tool, the large cube icon
   - Press N to open the right sidebar; click the Bonsai or Tool tab if hidden => step 2: Press N for the right sidebar; if the options are hidden, click the Bonsai or Tool tab
   - Find the class selector and choose IfcBeam => step 3: In the class selector choose IfcBeam
   - Click Launch Type Manager => step 3: then click Launch Type Manager
   - Select a predefined rectangular beam and choose Duplicate from its gear menu => step 4: Pick a predefined rectangular beam and duplicate it from its gear menu
   - Use a name that identifies the section and material => step 5: Name the copy after its section and material
   Verdict: passed: one step may cover two stages, and a step in its own words covers a stage.
Example E:
   - Click on any object => step 1: Click on the object
   - See its location in the Spatial Container panel => step 2: Look at the Properties > Object Information > Spatial Container panel
   - Press the Select Icon => step 3: Press the Select Icon
   Verdict: passed.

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
Example D:
   - beam and column volumes are double-counted at the joint
   - source: draw between the inner faces of the supports to avoid double-counting beam and column volumes at the joint
   Verdict: passed.
Example E:
   - the panel shows only the primary location, so it can be misread as the only storey
   - source: IFC enforces one location to be its primary location, known as its Spatial Container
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
Example D:
   - Multi Object Tool (large cube icon) => Multi Object Tool (large cube icon)
   - right sidebar => right sidebar
   - class selector => class selector
   - Launch Type Manager => Launch Type Manager
   - gear menu > Duplicate => choose Duplicate from its gear menu
   Verdict: passed (N is a key, so it is left out of this check).
Example E:
   - Properties > Object Information > Spatial Container panel => Properties > Object Information > Spatial Container panel
   - Select Icon => Select Icon
   Verdict: passed.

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
Example D:
   - Answer: In BIM, types hold an element's technical information. => In BIM, Types carry the technical information about the element
   - Safety: draw the beam between the inner faces of its supports, or the volumes are double-counted at the joint => draw between the inner faces of the supports to avoid double-counting beam and column volumes at the joint
   - Tip 1: Top Centre puts the top face at finished floor level, depth downward => Top places the top face at finished floor level
   - (the other claims each match the source)
   Verdict: passed: saying the same thing in other words matches.
Example E:
   - Answer: the Spatial Container panel shows the object's primary location => IFC enforces one location to be its primary location, known as its Spatial Container
   - Tip 2: Pressing the Select Icon selects every object in the building. => changed: Press the Select Icon to select all objects that are in the same location
   - (the other claims each match the source)
   Verdict: failed: the source limits the selection to objects in the same location.

### D5 context_clarity

Example A:
   - create the concrete material for the columns
   - answer addresses it
   - "With the IFC project and its columns open"
   Verdict: passed.
Example B:
   - join two walls so they meet at a corner
   - answer addresses it
   - prerequisite not stated in the answer
   Verdict: failed: only the Problem says the walls already exist; the Answer starts at selecting them.
Example C:
   - add a door with its own door type to a wall
   - answer addresses it
   - "With the IFC project open and the wall in place"
   Verdict: passed.
Example D:
   - set up a beam type for a 30 × 50 cm concrete beam
   - answer addresses it
   - "With the IFC project open"
   Verdict: passed.
Example E:
   - find out which storey or space an object belongs to
   - answer addresses it
   - prerequisite not stated in the answer
   Verdict: failed: the Problem says the model is already open, but the Answer never does.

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
Example D:
   - Before drawing the beam, set Alignment ... : counts
   Verdict: passed.
Example E:
   - The whole hierarchy of site, building ... : counts
   - Pressing the Select Icon selects every object ... : not supported
   Verdict: passed: one tip counts.

