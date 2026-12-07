import json
from pathlib import Path

import pytest
from conftest import GOOD_ITEM, SETUP

from mp1.config import Config
from mp1.generate import build_plan, render_prompt, run_generation
from mp1.sections import pack_digest

PROMPT = Path(__file__).resolve().parents[1] / "prompts" / "generator_v1.md"


def make_config(tmp_path, per_category=2) -> Config:
    return Config(
        generator={"base_url": "http://fake.test/v1", "model": "fake-model", "temperature": 0.7},
        run={"per_category": per_category, "runs_dir": tmp_path / "runs"},
    )


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_plan_is_deterministic_interleaved_and_reuses_sections(pack):
    categories, sections = pack
    plan = build_plan(sections, categories, per_category=2, seed=7)
    assert plan == build_plan(list(reversed(sections)), categories, per_category=2, seed=7)
    assert [s.category for s in plan] == ["modeling", "files", "modeling", "files"]
    # One task-like section per category here, so the second slot is a variation.
    assert [s.variation for s in plan] == [0, 0, 1, 1]
    assert {s.source for s in plan} == {"test-docs"}


def test_a_longer_plan_starts_with_the_shorter_one(pack):
    categories, sections = pack
    short = build_plan(sections, categories, per_category=2, seed=7)
    longer = build_plan(sections, categories, per_category=3, seed=7)
    assert longer[: len(short)] == short and len(longer) == 6


def test_prompt_carries_setup_category_section_and_page_context(pack):
    categories, sections = pack
    template = PROMPT.read_text(encoding="utf-8")
    section = next(s for s in sections if s.id == "guides/door#adding-a-door")
    text = render_prompt(template, categories[0], section, [])
    assert f"Setup: {SETUP}." in text and "Category: Modeling (Doors)." in text
    assert '<section title="Door > Adding a Door" page="guides/door.rst">' in text
    assert "Select the wall where you want to place the door." in text
    # The rest of the page follows the section, marked as context.
    assert text.index("</section>") < text.index("<page_context>")
    assert "Doors affect circulation" in text.split("<page_context>")[1]
    assert "Questions already written" not in text
    assert "${" not in text and "\n\n\n" not in text
    again = render_prompt(template, categories[0], section, ["How do I add a door?"])
    assert "- How do I add a door?" in again

    # A section with no page context gets no context block.
    saving = next(s for s in sections if s.id == "guides/saving#saving")
    alone = render_prompt(template, categories[1], saving, [])
    assert "page_context" not in alone and "\n\n\n" not in alone


def test_run_logs_every_slot_and_survives_bad_output(pack, tmp_path, fake_endpoint):
    categories, sections = pack
    config = make_config(tmp_path)
    bad = {**GOOD_ITEM, "steps": ["only one"]}
    second = {**GOOD_ITEM, "question": "How do I save the project?"}
    # slot 0 valid; slot 1 invalid twice; slot 2 invalid then valid; slot 3 valid
    endpoint = fake_endpoint([GOOD_ITEM, bad, "not json", bad, second, second])
    summary = run_generation(
        config, categories, sections, PROMPT, "trial", endpoint.llm(max_attempts=2)
    )
    assert summary["planned_slots"] == 4 and summary["completed_slots"] == 4
    assert summary["first_attempt_valid"] == 2 and summary["valid_after_retries"] == 3
    assert summary["recovered_by_retry"] == 1 and summary["schema_failures"] == 1
    assert summary["first_attempt_valid_rate"] == 0.5
    assert summary["valid_by_source"] == {"test-docs": 3}

    run_dir = tmp_path / "runs" / "trial"
    records = read_jsonl(run_dir / "generation.jsonl")
    assert [r["trace_id"] for r in records] == ["trial-000", "trial-001", "trial-002", "trial-003"]
    first = records[0]
    assert first["prompt_version"] == "generator_v1" and len(first["prompt_sha256"]) == 64
    assert first["model"] == "fake-model" and first["source"] == "test-docs"
    assert first["timestamp"] and first["attempts"][0]["raw_response"]
    assert records[1]["item"] is None and len(records[1]["attempts"]) == 2
    items = read_jsonl(run_dir / "items.jsonl")
    assert len(items) == 3 and set(items[0]["item"]) == set(GOOD_ITEM)
    assert items[0]["source"] == "test-docs"
    # Slot 2 reuses the door section: its prompt lists the question already asked from it.
    slot_two_prompt = " ".join(m["content"] for m in endpoint.requests[3]["messages"])
    assert "- How do I add a door to a wall?" in slot_two_prompt

    manifest = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert manifest["sections_sha256"] == pack_digest(sections)
    assert manifest["sources"] == {"test-docs": 2} and manifest["setups"] == [SETUP]
    assert manifest["per_category"] == 2 and manifest["max_attempts"] == 2
    assert len(json.loads((run_dir / "plan.json").read_text(encoding="utf-8"))) == 4


def test_resume_skips_done_slots_and_guards_the_run_identity(pack, tmp_path, fake_endpoint):
    categories, sections = pack
    config = make_config(tmp_path)
    first = fake_endpoint([GOOD_ITEM, GOOD_ITEM])
    summary = run_generation(config, categories, sections, PROMPT, "resume", first.llm(), limit=2)
    assert summary["planned_slots"] == 4 and summary["completed_slots"] == 2
    second = fake_endpoint([GOOD_ITEM, GOOD_ITEM])
    summary = run_generation(config, categories, sections, PROMPT, "resume", second.llm())
    assert len(second.requests) == 2 and summary["completed_slots"] == 4

    config.generator.temperature = 0.2
    with pytest.raises(ValueError, match="different temperature"):
        run_generation(config, categories, sections, PROMPT, "resume", fake_endpoint([]).llm())
    config.generator.temperature = 0.7
    changed = [s.model_copy() for s in sections]
    changed[0].text += " Changed."
    with pytest.raises(ValueError, match="different sections_sha256"):
        run_generation(config, categories, changed, PROMPT, "resume", fake_endpoint([]).llm())


def test_a_run_can_be_extended_with_more_slots_per_category(pack, tmp_path, fake_endpoint):
    categories, sections = pack
    run_generation(
        make_config(tmp_path),
        categories,
        sections,
        PROMPT,
        "more",
        fake_endpoint([GOOD_ITEM] * 4).llm(),
    )
    # One more slot per category, for the files category only: one new request.
    extra = fake_endpoint([GOOD_ITEM])
    summary = run_generation(
        make_config(tmp_path, per_category=3),
        categories,
        sections,
        PROMPT,
        "more",
        extra.llm(),
        only_category="files",
    )
    assert len(extra.requests) == 1
    assert summary["planned_slots"] == 6 and summary["completed_slots"] == 5
    run_dir = tmp_path / "runs" / "more"
    assert [r["slot"] for r in read_jsonl(run_dir / "generation.jsonl")] == [0, 1, 2, 3, 5]
    # A later call with the smaller setting keeps the larger plan on record.
    run_generation(
        make_config(tmp_path), categories, sections, PROMPT, "more", fake_endpoint([]).llm()
    )
    assert json.loads((run_dir / "run.json").read_text(encoding="utf-8"))["per_category"] == 3
    assert len(json.loads((run_dir / "plan.json").read_text(encoding="utf-8"))) == 6


def test_source_and_category_filters_pick_slots_without_changing_them(
    pack, tmp_path, fake_endpoint
):
    categories, sections = pack
    other = [
        s.model_copy(update={"source": "manual"}) if s.category == "files" else s for s in sections
    ]
    config = make_config(tmp_path)
    endpoint = fake_endpoint([GOOD_ITEM, GOOD_ITEM])
    run_generation(
        config, categories, other, PROMPT, "filtered", endpoint.llm(), only_source="manual"
    )
    records = read_jsonl(tmp_path / "runs" / "filtered" / "generation.jsonl")
    assert [(r["slot"], r["category"], r["source"]) for r in records] == [
        (1, "files", "manual"),
        (3, "files", "manual"),
    ]
    with pytest.raises(ValueError, match="unknown source"):
        run_generation(
            config, categories, other, PROMPT, "filtered", endpoint.llm(), only_source="wiki"
        )
    with pytest.raises(ValueError, match="unknown category"):
        run_generation(
            config, categories, other, PROMPT, "filtered", endpoint.llm(), only_category="nope"
        )
