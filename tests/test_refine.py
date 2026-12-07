import json
from pathlib import Path

import pytest
from conftest import GOOD_ITEM
from test_generate import make_config, read_jsonl

from mp1.gate import load_gate_config
from mp1.generate import Refiner, run_generation
from mp1.refine import code_problems, load_critic, refine_item, tool_named_in_source
from mp1.schemas import QAItem

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "prompts" / "generator_v1.md"
CRITIC_FILE = ROOT / "prompts" / "critic_v1.toml"
GATE, GATE_SHA = load_gate_config(ROOT / "config" / "gate.toml")
HAZARDS = ["losing unsaved IFC changes", "the limits of undo"]
CLEAN = {"problems": [], "passed": True}
# The test item is short; these tests are about the loop, so the gate's length and
# wording checks are relaxed and only its tool and shortcut rules stay in force.
LOOSE = GATE.model_copy(
    update={
        "min_answer_words": 1,
        "min_safety_chars": 1,
        "min_tip_chars": 1,
        "min_specific_safety_words": 0,
        "min_specific_tip_words": 0,
        "min_question_words": 1,
        "tip_step_similarity": 1.0,
        "require_hotkeys_in_evidence": False,
    }
)


def flagged(*problems):
    return {"problems": list(problems), "passed": False}


def section_of(pack, item=GOOD_ITEM):
    _, sections = pack
    return sections[0]


def test_a_tool_counts_when_the_source_names_it():
    source = "Use the Create Wall tool, then open File > Save IFC Project."
    assert tool_named_in_source("Create Wall tool", source)
    assert tool_named_in_source("File > Save IFC Project", source)
    assert tool_named_in_source("Bonsai Add-on", source)  # the product, not a control
    assert tool_named_in_source("Blender 5.2", source)
    assert not tool_named_in_source("Magic Wand tool", source)
    assert not tool_named_in_source("Wall Joiner panel", source)


def test_the_code_reports_tools_the_source_does_not_name(pack):
    section = section_of(pack)
    item = QAItem(**{**GOOD_ITEM, "tools_required": ["Quantum Slab Editor"]})
    problems = code_problems(item, section, GATE)
    assert any('"Quantum Slab Editor"' in p for p in problems)


def test_an_item_is_rewritten_until_the_checks_pass(pack, fake_endpoint):
    section = section_of(pack)
    fixed = {**GOOD_ITEM, "safety_info": GOOD_ITEM["safety_info"] + " Fixed."}
    endpoint = fake_endpoint(
        [flagged("Safety: 'storey is missing' is not in the source."), fixed, CLEAN]
    )
    llm = endpoint.llm()
    item, rounds, still_open = refine_item(
        QAItem(**GOOD_ITEM),
        "THE FIRST PROMPT",
        section,
        LOOSE,
        HAZARDS,
        llm,
        llm,
        load_critic(CRITIC_FILE),
        rounds=2,
    )
    assert item.safety_info.endswith("Fixed.") and still_open == []
    assert len(rounds) == 2 and rounds[0].critic_problems and not rounds[1].critic_problems
    assert rounds[0].rewrite_attempts and not rounds[1].rewrite_attempts
    # The critic sees the source and the item; the rewrite sees the first prompt, its
    # own item and the problems.
    critic_request = endpoint.requests[0]["messages"][-1]["content"]
    assert "<section" in critic_request and "Steps:" in critic_request
    assert "losing unsaved IFC changes; the limits of undo" in critic_request
    # (Instructor puts its own system message in front.)
    rewrite = [m for m in endpoint.requests[1]["messages"] if m["role"] != "system"]
    assert [m["role"] for m in rewrite] == ["user", "assistant", "user"]
    assert rewrite[0]["content"] == "THE FIRST PROMPT"
    assert json.loads(rewrite[1]["content"])["question"] == GOOD_ITEM["question"]
    assert "- Safety: 'storey is missing' is not in the source." in rewrite[2]["content"]


def test_an_item_that_stays_wrong_is_kept_with_its_problems(pack, fake_endpoint):
    section = section_of(pack)
    problem = "Steps: no step covers setting the schema."
    endpoint = fake_endpoint([flagged(problem), GOOD_ITEM, flagged(problem)])
    llm = endpoint.llm()
    gate = LOOSE
    item, rounds, still_open = refine_item(
        QAItem(**GOOD_ITEM), "P", section, gate, HAZARDS, llm, llm, load_critic(CRITIC_FILE), 1
    )
    assert still_open == [problem] and len(rounds) == 2 and item.question == GOOD_ITEM["question"]


def test_a_failed_rewrite_keeps_the_last_good_item(pack, fake_endpoint):
    section = section_of(pack)
    endpoint = fake_endpoint([flagged("Answer: invented."), "not json", "not json"])
    llm = endpoint.llm(max_attempts=2)
    gate = LOOSE
    item, rounds, still_open = refine_item(
        QAItem(**GOOD_ITEM), "P", section, gate, HAZARDS, llm, llm, load_critic(CRITIC_FILE), 2
    )
    assert item == QAItem(**GOOD_ITEM) and rounds[0].rewrite_error
    assert still_open == ["Answer: invented."]


def test_a_refined_run_records_every_round_and_is_its_own_run(pack, tmp_path, fake_endpoint):
    categories, sections = pack
    config = make_config(tmp_path, per_category=1)
    gate = LOOSE
    second = {**GOOD_ITEM, "question": "How do I save the project for the first time?"}
    endpoint = fake_endpoint(
        [GOOD_ITEM, flagged("Tips: invented."), second, CLEAN, GOOD_ITEM, CLEAN]
    )
    llm = endpoint.llm()
    refiner = Refiner(
        critic=load_critic(CRITIC_FILE),
        critic_version="critic_v1",
        critic_sha256="c" * 64,
        critic_llm=llm,
        critic_settings={"model": "fake-model", "temperature": 0.0},
        gate=gate,
        gate_sha256=GATE_SHA,
        hazards=HAZARDS,
        rounds=2,
    )
    run_generation(config, categories, sections, PROMPT, "fixed", llm, refiner=refiner)
    run_dir = tmp_path / "runs" / "fixed"
    first, other = read_jsonl(run_dir / "generation.jsonl")
    assert first["first_item"]["question"] == GOOD_ITEM["question"]
    assert first["item"]["question"] == second["question"] and first["open_problems"] == []
    assert len(first["refine_rounds"]) == 2
    assert other["refine_rounds"][0]["critic_problems"] == [] and len(other["refine_rounds"]) == 1
    items = read_jsonl(run_dir / "items.jsonl")
    assert items[0]["item"]["question"] == second["question"]
    manifest = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert manifest["critic_version"] == "critic_v1" and manifest["refine_rounds"] == 2

    # The same run id cannot be carried on without the loop, or with other rounds.
    with pytest.raises(ValueError, match="different"):
        run_generation(config, categories, sections, PROMPT, "fixed", llm)


def test_a_review_that_never_comes_back_is_an_open_problem(pack, fake_endpoint):
    section = section_of(pack)
    endpoint = fake_endpoint(["not json", "not json"])
    llm = endpoint.llm(max_attempts=2)
    _item, rounds, still_open = refine_item(
        QAItem(**GOOD_ITEM), "P", section, LOOSE, HAZARDS, llm, llm, load_critic(CRITIC_FILE), 2
    )
    assert len(rounds) == 1 and rounds[0].critic_error
    assert len(still_open) == 1 and still_open[0].startswith("Review incomplete")
