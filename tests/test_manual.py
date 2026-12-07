from pathlib import Path

from mp1.manual import CategoryRule, Line, ManualRules, cut_manual, load_rules
from mp1.sections import load_categories

ROOT = Path(__file__).resolve().parents[1]
SETUP = "Blender 5.0 with Bonsai (version not stated in the manual), IFC schema IFC4"


def line(text: str, size: float = 10.0, bold: bool = False) -> Line:
    return Line(text=text, size=size, bold=bold)


def header(chapter: int) -> Line:
    return line(f"MODULE 2 · CHAPTER {chapter:02d}", 9.0, True)


LINES = [
    header(7),
    line("Module 2 Bonsai BIM", 23.0, True),  # a part title on the chapter's first page
    line("Chapter 7 · Creating a Project", 23.0, True),
    line("and an IFC Grid", 23.0, True),  # the chapter title wraps
    line("Text before the first heading belongs to no section."),
    line("Create a new", 14.0, True),
    line("project", 14.0, True),  # the heading wraps
    line("Start from the wizard before modelling anything, so that the file has its units"),
    line("and a site from the first save onward and nothing has to be repaired later."),
    line("1. Go to File > New IFC Project."),
    line("2. Choose Project Overview and open the New Project Wizard."),
    line("3. Select IFC4 as the template, set the units to metres and click Create."),
    line("Figure 7.1 The wizard", 8.5, True),  # caption
    line("12", 8.0),  # page number
    header(7),
    line("Assign a material", 14.0, True),
    line("Give the wall its material so that quantities can be taken off the model later."),
    line("1. Select the wall in the 3D Viewport."),
    line("2. Go to Scene Properties > Geometry and Materials."),
    line("3. Open Object Materials, choose the layer set and click Assign."),
    line("• Check the result in the Outliner before you carry on."),
    line("Assign a material", 14.0, True),  # the same heading again in this chapter
    line("A short note."),
    header(8),
    line("Chapter 8 · Walls", 23.0, True),
    line("Create walls", 14.0, True),
    line("Define the wall type before you draw, so that every wall carries the same layers."),
    line("1. Select the wall tool in the toolbar on the left of the viewport."),
    line("2. Click Launch Type Manager and pick the 20 cm wall from the list."),
    line("3. Click two points in the viewport to draw the wall along the grid."),
    header(3),
    line("Chapter 3 · Blender basics", 23.0, True),
    line("Move objects", 14.0, True),
    line("1. Press G. 2. Move the mouse. 3. Click to confirm the new position of the object."),
]

RULES = ManualRules(
    id="manual",
    title="A manual",
    setup=SETUP,
    chapters=[7, 8],
    chapter_category={"7": "setup", "8": "modeling"},
    title_category=[CategoryRule(pattern="material|profile", category="data")],
)


def test_sections_follow_the_headings_and_skip_small_print():
    sections = cut_manual(LINES, RULES)
    assert [s.id for s in sections] == [
        "manual/ch07#create-a-new-project",
        "manual/ch07#assign-a-material",
        "manual/ch07#assign-a-material-2",
        "manual/ch08#create-walls",
    ]  # chapter 3 is not one of the chosen chapters
    project = sections[0]
    assert project.title == "Create a new project"
    assert project.heading_path == ["Chapter 7 · Creating a Project and an IFC Grid", project.title]
    assert project.page == "manual/chapter-07" and project.source == "manual"
    assert project.setup == SETUP
    assert project.text.startswith("Start from the wizard") and project.text.endswith("Create.")
    assert "Figure" not in project.text and "CHAPTER" not in project.text
    assert project.kind == "procedure" and project.numbered_steps == 3 and project.task_like
    assert not sections[2].task_like  # a three-word note is not a task


def test_category_comes_from_the_title_rule_then_the_chapter():
    by_id = {s.id: s for s in cut_manual(LINES, RULES)}
    assert by_id["manual/ch07#create-a-new-project"].category == "setup"
    material = by_id["manual/ch07#assign-a-material"]
    assert material.category == "data"
    assert "- Check the result" in material.text and "•" not in material.text
    assert by_id["manual/ch08#create-walls"].category == "modeling"


def test_context_stays_inside_the_chapter():
    by_id = {s.id: s for s in cut_manual(LINES, RULES)}
    project = by_id["manual/ch07#create-a-new-project"]
    assert "> Assign a material]" in project.context and "Create walls" not in project.context
    assert by_id["manual/ch08#create-walls"].context == ""


def test_include_and_exclude_override_the_rule():
    rules = RULES.model_copy(
        update={
            "include_sections": ["manual/ch07#assign-a-material-2"],
            "exclude_sections": ["manual/ch08#create-walls"],
        }
    )
    by_id = {s.id: s for s in cut_manual(LINES, rules)}
    assert by_id["manual/ch07#assign-a-material-2"].task_like
    assert not by_id["manual/ch08#create-walls"].task_like


def test_the_manual_rules_name_real_categories():
    rules = load_rules(ROOT / "config" / "manual.toml")
    known = {c.id for c in load_categories(ROOT / "config" / "categories.toml")}
    named = set(rules.chapter_category.values()) | {r.category for r in rules.title_category}
    assert named <= known
    assert set(rules.chapter_category) == {str(c) for c in rules.chapters}
