import pytest
from conftest import PAGE_A, SETUP

from mp1.sections import (
    attach_context,
    build_pack,
    load_categories,
    load_source,
    pack_digest,
    read_pack,
    read_packs,
    rst_to_text,
    split_headings,
    write_pack,
)


def test_split_headings_gives_paths_in_order():
    paths = [path for path, _ in split_headings(PAGE_A)]
    assert paths == [["Door"], ["Door", "Adding a Door"], ["Door", "Background"]]


def test_rst_to_text_unwraps_roles_and_labels_admonitions():
    body = {path[-1]: body for path, body in split_headings(PAGE_A)}["Adding a Door"]
    text, admonitions = rst_to_text(body)
    assert "Click Add (or press Shift+A)" in text
    assert "Note: Selecting the wall first" in text
    assert admonitions == 1
    assert "image" not in text and ":kbd:" not in text


def test_menu_role_becomes_a_readable_path():
    text, _ = rst_to_text("Use :menuselection:`File --> Save IFC Project` to save.")
    assert text == "Use File > Save IFC Project to save."


def test_build_pack_flags_task_sections(pack, tmp_path):
    _, sections = pack
    by_id = {s.id: s for s in sections}
    door = by_id["guides/door#adding-a-door"]
    assert door.category == "modeling" and door.kind == "procedure" and door.task_like
    assert door.numbered_steps == 5 and door.rich
    assert door.source == "test-docs" and door.setup == SETUP
    assert not by_id["guides/door#background"].task_like  # short, no procedure
    saving = by_id["guides/saving#saving"]
    assert saving.kind == "prose" and saving.task_like
    out = tmp_path / "sections.jsonl"
    write_pack(sections, out)
    assert read_pack(out) == sections


def test_include_and_exclude_override_the_rule(docs_tree):
    docs, categories_path = docs_tree
    categories = load_categories(categories_path)
    categories[0].include_sections = ["guides/door#background"]
    categories[0].exclude_sections = ["guides/door#adding-a-door"]
    by_id = {s.id: s for s in build_pack(docs, categories, load_source(categories_path))}
    assert by_id["guides/door#background"].task_like
    assert not by_id["guides/door#adding-a-door"].task_like


def test_context_is_the_rest_of_the_page_and_nothing_else(pack):
    _, sections = pack
    by_id = {s.id: s for s in sections}
    door = by_id["guides/door#adding-a-door"]
    # The other two sections of the page, labelled, in page order; not the section itself.
    assert door.context.index("[Door]") < door.context.index("[Door > Background]")
    assert "circulation and accessibility" in door.context
    assert "Set the 3D cursor" not in door.context
    assert door.evidence == f"{door.text}\n\n{door.context}"
    # A page with one section has no context, and nothing crosses over from another page.
    saving = by_id["guides/saving#saving"]
    assert saving.context == "" and saving.evidence == saving.text


def test_context_takes_the_nearest_sections_that_fit_the_budget(pack):
    _, sections = pack
    door_page = [s for s in sections if s.page == "guides/door.rst"]
    intro, adding, background = door_page
    assert background.words < intro.words
    # Both neighbours are one step away; the earlier one is taken first and fills the budget.
    attach_context(door_page, budget_words=intro.words)
    assert adding.context.startswith("[Door]\n") and "Background" not in adding.context
    # Sections are never cut: one that does not fit is skipped for one that does.
    attach_context(door_page, budget_words=background.words)
    assert adding.context.startswith("[Door > Background]\n")
    attach_context(door_page, budget_words=0)
    assert adding.context == "" and intro.context == ""


def test_digest_follows_the_content_not_the_order(pack, tmp_path):
    _, sections = pack
    digest = pack_digest(sections)
    assert len(digest) == 64 and pack_digest(list(reversed(sections))) == digest
    changed = [s.model_copy() for s in sections]
    changed[1].context = changed[1].context + " More."
    assert pack_digest(changed) != digest


def test_packs_combine_and_refuse_a_clash(pack, tmp_path):
    _, sections = pack
    first, second = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    write_pack(sections[:2], first)
    write_pack(sections[2:], second)
    assert read_packs([first, second]) == sections
    with pytest.raises(ValueError, match="clash"):
        read_packs([first, first])
