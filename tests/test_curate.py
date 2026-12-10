import json
import subprocess
from pathlib import Path

import pytest

from mp1.curate import (
    clean_line,
    content_type,
    count_steps,
    curate_source,
    split_sections,
    summarize,
    write_curation,
)
from mp1.taxonomy import TaxonomyError, load_taxonomy

ROOT = Path(__file__).resolve().parents[1]

CHAPTER = """# 12. Walls

--8<-- "tested-on.md"

Walls are where most models start.

## Concepts

A wall type holds its layers.

## Draw the walls

If you're starting here, open [`11-libraries.ifc`](https://example.org/11-libraries.ifc).

![Screenshot](images/x.png){ width="600" }

1. With the **Wall Tool** active, open *Properties › Geometry and Materials*.
2. Press ++shift+a++ and draw.

!!! warning "Undo is limited"
    Undo may not restore IFC data.

```python
## not a heading
1. not a step
```

## The Wall Tool in full

**Height** sets the wall height.

## Common problems

**The walls are outside the grid.**
: You drew clockwise.

## Checkpoint

Done.
"""


def test_taxonomy_loads_and_projects_every_aspect():
    taxonomy = load_taxonomy(ROOT / "config" / "taxonomy.toml")
    assert taxonomy.version == "taxonomy-v1"
    assert len(taxonomy.aspects) == 6
    assert taxonomy.project("mp1-v1", "aspect.visualization") == "documentation_visualization"
    source = taxonomy.sources["bonsai-book"]
    assert source.aspect(46) == "aspect.visualization"
    assert source.difficulty(8, 46) == "level.advanced"
    assert source.difficulty(1, 2) == "level.core"
    assert all(s in taxonomy.subjects for ch in source.subjects_by_chapter
               for s in source.subjects(ch))


def test_taxonomy_rejects_an_unknown_id(tmp_path):
    text = (ROOT / "config" / "taxonomy.toml").read_text(encoding="utf-8")
    bad = tmp_path / "taxonomy.toml"
    bad.write_text(text.replace('46 = "visualization"', '46 = "rendering"'), encoding="utf-8")
    with pytest.raises(TaxonomyError):
        load_taxonomy(bad)


def test_split_sections_skips_code_headings_images_and_snippets():
    title, intro, sections = split_sections(CHAPTER)
    assert title == "12. Walls"
    assert intro == "Walls are where most models start."
    assert [h for h, _ in sections] == [
        "Concepts", "Draw the walls", "The Wall Tool in full", "Common problems", "Checkpoint"]
    draw = dict(sections)["Draw the walls"]
    assert not any("Screenshot" in line for line in draw)
    assert count_steps(draw) == 2


def test_content_type_follows_the_headings():
    assert content_type("Common problems", 0, 12) == "type.troubleshooting"
    assert content_type("The Wall Tool in full", 0, 12) == "type.reference"
    assert content_type("Checkpoint", 0, 12) == "type.excluded"
    assert content_type("Concepts", 0, 12) == "type.concept"
    assert content_type("Draw the walls", 2, 12) == "type.procedure"
    assert content_type("Saving: IFC vs .blend { #saving }", 0, 6) == "type.concept"
    assert content_type("Which IFC version?", 3, 1) == "type.concept"


def test_clean_line_writes_out_hotkeys_and_drops_link_targets():
    assert clean_line("Press ++ctrl+z++ in [Chapter 8](../08.md).") == "Press Ctrl+Z in Chapter 8."


@pytest.fixture
def book(tmp_path):
    repo = tmp_path / "book"
    chapter = repo / "docs" / "part-3-building-elements" / "12-walls.md"
    chapter.parent.mkdir(parents=True)
    chapter.write_text(CHAPTER, encoding="utf-8")
    (chapter.parent / "index.md").write_text("# Part 3 · Building elements\n", encoding="utf-8")
    for args in (["init", "-q"], ["add", "."],
                 ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"]):
        subprocess.run(["git", "-C", str(repo), *args], check=True)
    commit = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
    return repo, commit


def test_curate_source_labels_a_chapter(book, tmp_path):
    repo, commit = book
    text = (ROOT / "config" / "taxonomy.toml").read_text(encoding="utf-8")
    pinned = tmp_path / "taxonomy.toml"
    pinned.write_text(text.replace('commit = "bbc6d4c"', f'commit = "{commit}"'), encoding="utf-8")
    taxonomy = load_taxonomy(pinned)
    passages = curate_source(repo, taxonomy, "bonsai-book")
    by_slug = {p.section_slug: p for p in passages}
    assert list(by_slug) == ["intro", "concepts", "draw-the-walls", "the-wall-tool-in-full",
                             "common-problems", "checkpoint"]
    draw = by_slug["draw-the-walls"]
    assert draw.id == "bonsai-book/v1/12-walls/draw-the-walls"
    assert draw.part_title == "Part 3 · Building elements"
    assert (draw.aspect, draw.content_type, draw.difficulty) == (
        "aspect.modeling", "type.procedure", "level.intermediate")
    assert draw.subjects == ["subject.elements.walls"]
    assert draw.starting_state["file"] == "11-libraries.ifc"
    assert "Wall Tool" in draw.controls
    assert "Properties › Geometry and Materials" in draw.controls
    assert "Shift+A" in draw.text and "++" not in draw.text
    problems = [r["problem"] for r in draw.risks]
    assert "Undo is limited" in problems
    assert "The walls are outside the grid." in problems
    assert by_slug["checkpoint"].content_type == "type.excluded"

    summary = summarize(passages, taxonomy, "mp1-v1")
    assert summary["procedures_by_mp1-v1_category"] == {"modeling": 1}
    out = tmp_path / "out"
    write_curation(passages, summary, taxonomy.sources["bonsai-book"], out)
    rows = [json.loads(line) for line in (out / "passages.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == len(passages)
    assert (out / "review.csv").exists() and (out / "NOTICE.md").exists()


SUBCHAPTER = """---
shots:
- id: 12-1-01
  setup: |
    ## not a heading
---

# 12.1 Wall connections

<!-- a note for contributors -->
<div class="tested-on" markdown>
**Tested on** Bonsai 0.9.0post1.
</div>

Open [`12-walls.ifc`](https://example.org/12-walls.ifc). Save under another name.

## Make a T junction

1. Select two walls.
2. Click **Join**.

## Common problems

**The join is mitred.** Swap the selection order.

**Fillet fails?** The walls are parallel.
"""


def test_v13_folder_chapters_keep_ids_and_add_subchapters(tmp_path):
    """Release 1.3 turned chapters into folders: index.md keeps the v1 passage IDs and each
    sub-chapter becomes passages of its own, under its chapter, with its own starting file."""
    repo = tmp_path / "book"
    folder = repo / "docs" / "part-3-building-elements" / "12-walls"
    folder.mkdir(parents=True)
    (folder / "index.md").write_text(CHAPTER, encoding="utf-8")
    (folder / "1-wall-connections.md").write_text(SUBCHAPTER, encoding="utf-8")
    (folder.parent / "index.md").write_text("# Part 3 · Building elements\n", encoding="utf-8")
    studio = repo / "docs" / "studio"
    studio.mkdir()
    (studio / "index.md").write_text("# Studio in full\n\n## Panels\n\nText.\n", encoding="utf-8")
    for args in (["init", "-q"], ["add", "."],
                 ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"]):
        subprocess.run(["git", "-C", str(repo), *args], check=True)
    commit = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
    text = (ROOT / "config" / "taxonomy.toml").read_text(encoding="utf-8")
    pinned = tmp_path / "taxonomy.toml"
    text = text.replace('commit = "7d3c832"', f'commit = "{commit}"').replace(
        "[source.aspect_by_subchapter]  # approved by Chad on 2026-12-10; the rest take their chapter's",
        '[source.aspect_by_subchapter]\n"12.1" = "coordination_files"')
    pinned.write_text(text, encoding="utf-8")
    taxonomy = load_taxonomy(pinned)

    passages = curate_source(repo, taxonomy, "bonsai-book@v1.3")
    ids = {p.id: p for p in passages}
    assert "bonsai-book/v1.3/12-walls/draw-the-walls" in ids
    assert not any("studio" in i for i in ids)
    join = ids["bonsai-book/v1.3/12-walls/1-wall-connections/make-a-t-junction"]
    assert (join.chapter, join.subchapter, join.chapter_title) == (12, 1, "12.1 Wall connections")
    assert join.content_type == "type.procedure"
    assert join.starting_state["file"] == "12-walls.ifc"
    intro = ids["bonsai-book/v1.3/12-walls/1-wall-connections/intro"]
    assert intro.text.startswith("Open `12-walls.ifc`") and "shots" not in intro.text
    assert "Tested on" not in intro.text and "contributors" not in intro.text
    assert join.aspect == "aspect.coordination_files"
    assert ids["bonsai-book/v1.3/12-walls/draw-the-walls"].aspect == "aspect.modeling"
    assert [r["problem"] for r in join.risks] == ["The join is mitred.", "Fillet fails?"]
    # the chapter's own troubleshooting stays with the chapter's passages
    assert "The walls are outside the grid." not in [r["problem"] for r in join.risks]


def test_overrides_change_types_and_attach_notes(book, tmp_path):
    from mp1.curate import load_overrides

    repo, commit = book
    text = (ROOT / "config" / "taxonomy.toml").read_text(encoding="utf-8")
    pinned = tmp_path / "taxonomy.toml"
    pinned.write_text(text.replace('commit = "bbc6d4c"', f'commit = "{commit}"'), encoding="utf-8")
    taxonomy = load_taxonomy(pinned)
    overrides = tmp_path / "overrides.toml"
    overrides.write_text(
        'reviewed_by = "Chad"\ndate = "2026-12-09"\n'
        '[content_type]\n"bonsai-book/v1/12-walls/the-wall-tool-in-full" = "type.procedure"\n'
        '[[attach]]\nfrom = "bonsai-book/v1/12-walls/intro"\nfield = "starting_state"\n'
        'chapter = 12\ncontent_type = "type.procedure"\n',
        encoding="utf-8",
    )
    passages = curate_source(repo, taxonomy, "bonsai-book", load_overrides(overrides))
    by_slug = {p.section_slug: p for p in passages}
    tool = by_slug["the-wall-tool-in-full"]
    assert tool.content_type == "type.procedure"
    assert tool.review["status"] == "partly reviewed"
    assert tool.starting_state["after_sections"] == ["Draw the walls"]
    notes = by_slug["draw-the-walls"].starting_state["notes"]
    assert notes[0]["from"] == "bonsai-book/v1/12-walls/intro"

    overrides.write_text('[content_type]\n"bonsai-book/v1/12-walls/nope" = "type.procedure"\n',
                         encoding="utf-8")
    with pytest.raises(ValueError):
        curate_source(repo, taxonomy, "bonsai-book", load_overrides(overrides))


def test_starting_states_follow_the_rule_and_the_written_exceptions():
    from dataclasses import replace

    from mp1.curate import Overrides, Passage, apply_starting_states

    base = Passage(
        id="x", source="b", edition="v1", commit="c", part=4, part_title="", chapter=19,
        chapter_slug="19-c", chapter_title="", section="Checkpoint", section_slug="checkpoint",
        path="", aspect="aspect.modeling", subjects=[], content_type="type.excluded",
        difficulty="level.intermediate", software=[], taxonomy_version="t", setup="",
        text="[`19-custom-elements.ifc`](https://x/19-custom-elements.ifc): done.", words=3,
        steps=0, starting_state={"file": None, "after_sections": [], "source": None},
    )
    rule = replace(base, id="y", chapter=20, section_slug="names", content_type="type.procedure",
                   starting_state={"file": None, "after_sections": [], "source": None})
    written = replace(base, id="z", chapter=7, section_slug="wizard", content_type="type.procedure",
                      starting_state={"file": None, "after_sections": [], "source": None})
    overrides = Overrides(date="2026-12-09", start_fallback="previous_checkpoint",
                          start_by_chapter={"7": "A fresh Blender session."})
    apply_starting_states([base, rule, written], overrides)
    assert rule.starting_state["file"] == "19-custom-elements.ifc"
    assert written.starting_state["description"] == "A fresh Blender session."


def test_book_sections_build_a_pack_the_pipeline_reads(book, tmp_path):
    from mp1.curate import book_sections
    from mp1.sections import pack_digest

    repo, commit = book
    text = (ROOT / "config" / "taxonomy.toml").read_text(encoding="utf-8")
    pinned = tmp_path / "taxonomy.toml"
    pinned.write_text(text.replace('commit = "bbc6d4c"', f'commit = "{commit}"'), encoding="utf-8")
    taxonomy = load_taxonomy(pinned)
    pack = book_sections(curate_source(repo, taxonomy, "bonsai-book"), taxonomy, "mp1-v1")
    by_title = {s.title: s for s in pack}
    assert "Checkpoint" not in by_title
    draw = by_title["Draw the walls"]
    assert (draw.category, draw.kind, draw.task_like) == ("modeling", "procedure", True)
    assert draw.source == "bonsai-book-v1"
    assert "Starting state: Open `11-libraries.ifc`." in draw.context
    assert "- The walls are outside the grid." in draw.context
    assert "The Wall Tool in full (panel reference)" in draw.context
    assert by_title["Common problems"].task_like
    assert not by_title["Concepts"].task_like and not by_title["Concepts"].context
    assert draw.aspect == "aspect.modeling" and draw.content_type == "type.procedure"
    plain = draw.model_copy(update={"aspect": "", "subjects": [], "content_type": "", "difficulty": ""})
    assert pack_digest([draw]) != pack_digest([plain])


def test_analysis_segments_by_taxonomy_and_prompt_version():
    from mp1.analyze import by_prompt_version, taxonomy_segments
    from mp1.sections import Section

    section = Section(
        id="s1", page="p", title="t", heading_path=["c", "t"], category="modeling", text="x",
        words=1, numbered_steps=1, bullets=0, admonitions=0, imperatives=0, ui_refs=0,
        kind="procedure", task_like=True, rich=False, aspect="aspect.modeling",
        subjects=["subject.elements.walls"], content_type="type.procedure",
        difficulty="level.intermediate",
    )
    segments = taxonomy_segments([{"trace_id": "a", "section_id": "s1"}], [section])
    assert segments["aspect"] == {"a": "aspect.modeling"}
    assert segments["subject_branch"] == {"a": "elements"}
    assert taxonomy_segments([{"trace_id": "a", "section_id": "other"}], [section]) == {}

    metrics = {
        "base": {"prompt_version": "generator_v1",
                 "labelers": {"human": {"overall_pass_rate": 0.0, "by_category": {}}}},
        "fixed": {"prompt_version": "generator_v6",
                  "labelers": {"human": {"overall_pass_rate": 0.8}, "judge_v20": {"n": 3}}},
    }
    table = by_prompt_version(metrics, "judge_v20")
    assert table["generator_v1"]["human"] == {"overall_pass_rate": 0.0}
    assert table["generator_v6"]["judge_v20"] == {"n": 3}


def test_attach_except_subchapters():
    from mp1.curate import Overrides, Passage, apply_attachments

    def passage(pid, chapter, sub, kind, text=""):
        return Passage(id=pid, source="b", edition="v1.3", commit="c", part=3, part_title="",
                       chapter=chapter, chapter_slug=pid, chapter_title="", section=pid,
                       section_slug=pid, path="", aspect="aspect.modeling", subjects=[],
                       content_type=kind, difficulty="level.intermediate", software=[],
                       taxonomy_version="t", setup="", text=text, words=0, steps=0,
                       starting_state={}, subchapter=sub)

    avoid = passage("avoid", 4, 0, "type.concept", "- Modifiers (Array, Boolean).")
    walls = passage("walls", 12, 1, "type.procedure")
    arrays = passage("arrays", 19, 1, "type.procedure")
    rules = Overrides(attach=[{"from": "avoid", "field": "risks", "aspect": "aspect.modeling",
                               "content_type": "type.procedure",
                               "except_subchapters": ["19.1"]}])
    apply_attachments([avoid, walls, arrays], rules)
    assert walls.risks and not arrays.risks


def test_curation_notes_carry_every_panel_reference_in_full():
    from mp1.curate import Passage, passage_context

    def passage(section, words, kind="type.reference"):
        return Passage(id=section, source="b", edition="v1.3", commit="c", part=3, part_title="",
                       chapter=12, chapter_slug="12-walls", chapter_title="", section=section,
                       section_slug=section, path="", aspect="aspect.modeling", subjects=[],
                       content_type=kind, difficulty="level.intermediate", software=[],
                       taxonomy_version="t", setup="", text=" ".join(["word"] * words) + " END",
                       words=words + 1, steps=0, starting_state={"file": "12-walls.ifc"})

    task = passage("draw", 50, "type.procedure")
    references = [passage("panel-a", 700), passage("panel-b", 900)]
    context = passage_context(task, references)
    assert context.count(" END") == 2 and "…" not in context
    assert context.startswith("Starting state: Open `12-walls.ifc`.")
