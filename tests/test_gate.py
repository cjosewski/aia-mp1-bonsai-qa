import json
from pathlib import Path

import pytest
from conftest import DOOR_ITEM, SAVE_ITEM

from mp1.config import Config
from mp1.gate import (
    CHECKS,
    balance_targets,
    balanced,
    check_item,
    find_duplicates,
    hotkeys,
    load_gate_config,
    run_gate,
    specific_words,
    top_up_needed,
)
from mp1.generate import run_generation
from mp1.schemas import GenerationRecord, QAItem
from mp1.sections import pack_digest

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "prompts" / "generator_v1.md"
GATE, GATE_SHA = load_gate_config(ROOT / "config" / "gate.toml")

STOCK_SAFETY = (
    "Be careful and use caution when you work on the model. Save often, make a backup and "
    "stay safe. Good luck with it."
)


def evidence_of(pack, section_id: str) -> str:
    _, sections = pack
    return next(s for s in sections if s.id == section_id).evidence


def failed(item: dict, evidence: str, config=GATE) -> list[str]:
    checks = check_item(QAItem(**item), evidence, config)
    assert tuple(checks) == CHECKS
    return [name for name, ok in checks.items() if not ok]


def test_sound_items_pass_every_check(pack):
    assert failed(DOOR_ITEM, evidence_of(pack, "guides/door#adding-a-door")) == []
    assert failed(SAVE_ITEM, evidence_of(pack, "guides/saving#saving")) == []


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"answer": "Use the Create Door tool and click Add."}, ["d1_answer_length"]),
        ({"steps": [*DOOR_ITEM["steps"], "Done."]}, ["d1_step_detail"]),
        ({"safety_info": "Select the wall first."}, ["d2_safety_length", "d2_generic_safety"]),
        ({"safety_info": STOCK_SAFETY}, ["d2_generic_safety"]),
        ({"tools_required": ["Create Door tool", "Revit"]}, ["d3_out_of_scope_tools"]),
        (
            {"tips": [DOOR_ITEM["tips"][0] + " Press Ctrl+Z if the door lands on the wrong wall."]},
            ["d3_hotkeys_in_evidence"],
        ),
        (
            {"answer": DOOR_ITEM["answer"] + " The tool may be called Add Door in some versions."},
            ["d4_hedging"],
        ),
        ({"question": "Adding a door to a wall in Bonsai"}, ["d5_question_form"]),
        ({"question": "Add a door how?"}, ["d5_question_form"]),
        (
            {
                "question": "How do I export a schedule to a spreadsheet?",
                "equipment_problem": "Exporting schedules",
            },
            ["d5_addresses_problem"],
        ),
        (
            {"tips": ["Take your time and practice regularly.", "Save your work often."]},
            ["d6_specific_tip"],
        ),
        ({"tips": ["Use snapping."]}, ["d6_specific_tip"]),
        ({"tips": [DOOR_ITEM["steps"][2]]}, ["d6_tip_not_step"]),
    ],
)
def test_each_check_catches_its_fault(pack, change, expected):
    evidence = evidence_of(pack, "guides/door#adding-a-door")
    assert failed({**DOOR_ITEM, **change}, evidence) == expected


def test_one_good_tip_is_enough(pack):
    evidence = evidence_of(pack, "guides/door#adding-a-door")
    tips = ["Good luck!", DOOR_ITEM["steps"][2], DOOR_ITEM["tips"][0]]
    assert failed({**DOOR_ITEM, "tips": tips}, evidence) == []


def test_a_stock_phrase_beside_a_real_warning_is_not_held_against_it():
    safety = (
        "Proceed with caution: the original shape data is replaced by the simplified "
        "extrusion and cannot be brought back from the IFC file."
    )
    assert len(specific_words(safety, GATE.generic_safety_phrases)) >= 5
    assert len(specific_words(STOCK_SAFETY, GATE.generic_safety_phrases)) < 5
    assert specific_words("Be careful and SAVE OFTEN.", GATE.generic_safety_phrases) == set()


def test_out_of_scope_tool_is_fine_when_the_source_names_it(pack):
    item = {**DOOR_ITEM, "tools_required": ["Create Door tool", "Python console"]}
    evidence = evidence_of(pack, "guides/door#adding-a-door")
    assert failed(item, evidence) == ["d3_out_of_scope_tools"]
    assert failed(item, evidence + "\nRun the operator from the Python console.") == []
    # The docs wrap lines and mark emphasis; the name still counts as given.
    assert failed(item, evidence + "\nRun it from the *Python\n   console*.") == []


def test_hotkey_check_reads_any_spelling_and_can_be_switched_off(pack):
    evidence = evidence_of(pack, "guides/door#adding-a-door")
    # The docs write Shift+A; the item may write it another way.
    spelled = {**DOOR_ITEM, "tools_required": ["Create Door tool", "SHIFT + A"]}
    assert failed(spelled, evidence) == []
    invented = {**DOOR_ITEM, "tools_required": ["Create Door tool", "Ctrl+Shift+D", "F3"]}
    assert failed(invented, evidence) == ["d3_hotkeys_in_evidence"]
    assert (
        failed(invented, evidence, GATE.model_copy(update={"require_hotkeys_in_evidence": False}))
        == []
    )


def test_hotkeys_are_read_in_one_spelling():
    assert hotkeys("Press SHIFT + A, then Shift-A or shift+a.") == {"shift+a"}
    assert hotkeys("Shift-Ctrl-Z and Control+Shift+Z") == {"ctrl+shift+z"}
    assert hotkeys("Hide Unselected (Shift-H); Alt-H shows them") == {"shift+h", "alt+h"}
    assert hotkeys("Shift + Spacebar, Ctrl+Tab, Shift+Del") == {
        "shift+space",
        "ctrl+tab",
        "shift+del",
    }
    assert hotkeys("Press F3 or Numpad 7 in an IFC4 file") == {"f3", "numpad7"}
    # Mouse chords and plain words are not shortcuts.
    assert hotkeys("Shift-click the wall, Ctrl+Add, Alt-text, Command-line, press G") == set()


def test_duplicates_are_later_questions_that_share_most_words():
    questions = [
        ("a", "How do I add a door to a wall?"),
        ("b", "how do i add a door to a wall"),
        ("c", "How do I add a window to a wall?"),
        ("d", "How can I save my IFC project?"),
        ("e", "How do I add a door to the wall?"),
    ]
    assert find_duplicates(questions, 0.8) == {"b": "a", "e": "a"}
    assert find_duplicates(questions, 1.0) == {"b": "a"}


def test_balance_takes_from_the_largest_category_until_the_smallest_holds_its_share():
    counts = {"a": 9, "b": 14, "c": 14, "d": 14, "e": 14}
    assert not balanced(counts, 0.18)
    targets = balance_targets(counts, 0.18)
    assert targets["a"] == 9 and sum(targets.values()) == 50 and balanced(targets, 0.18)
    assert max(targets.values()) - min(v for k, v in targets.items() if k != "a") <= 1
    even = {"a": 10, "b": 10, "c": 10, "d": 10, "e": 10}
    assert balance_targets(even, 0.18) == even
    # Already inside the tolerance: nothing is taken.
    close = {"a": 10, "b": 14, "c": 10, "d": 10, "e": 10}
    assert balanced(close, 0.18) and balance_targets(close, 0.18) == close
    # An empty category cannot be balanced by trimming the others.
    empty = {"a": 0, "b": 5, "c": 5, "d": 5, "e": 5}
    assert balance_targets(empty, 0.18) == empty and not balanced(empty, 0.18)


def test_top_up_names_the_categories_below_an_equal_share_of_the_floor():
    assert top_up_needed({"a": 9, "b": 14, "c": 10, "d": 7, "e": 12}, 50) == {"a": 1, "d": 3}
    assert top_up_needed({"a": 10, "b": 10, "c": 10, "d": 10, "e": 10}, 50) == {}


def small_batch(**changes):
    return GATE.model_copy(update={"min_retained": 2, **changes})


def test_gate_follows_a_generated_run_end_to_end(pack, tmp_path, fake_endpoint):
    categories, sections = pack
    config = Config(
        generator={"base_url": "http://fake.test/v1", "model": "fake-model", "temperature": 0.7},
        run={"per_category": 2, "runs_dir": tmp_path / "runs"},
    )
    repeat = {**DOOR_ITEM, "question": "How do I add a door to the wall in Bonsai?"}
    undo = {**SAVE_ITEM, "tips": [SAVE_ITEM["tips"][0] + " Press Ctrl+Z to undo a wrong save."]}
    # slots: 0 door (kept), 1 saving (kept), 2 door again (duplicate), 3 saving (bad shortcut)
    endpoint = fake_endpoint([DOOR_ITEM, SAVE_ITEM, repeat, undo])
    run_generation(config, categories, sections, PROMPT, "base", endpoint.llm())
    run_dir = tmp_path / "runs" / "base"

    report = run_gate(run_dir, sections, categories, small_batch(), GATE_SHA)
    assert report["gate_version"] == "gate-v1" and report["gate_config_sha256"] == GATE_SHA
    assert report["evidence_matches_run"] is True
    assert report["generated"] == 4 and report["schema_valid_first_attempt_rate"] == 1.0
    assert report["passed_item_checks"] == 3 and report["item_check_pass_rate"] == 0.75
    assert report["dropped_by_check"] == {"d3_hotkeys_in_evidence": 1}
    assert report["dropped_by_dimension"] == {"tool_realism": 1}
    assert report["duplicates_removed"] == 1 and report["balance_trimmed"] == 0
    assert report["retained"] == 2 and report["gate_pass_rate"] == 0.5
    assert report["category_counts"]["retained"] == {"modeling": 1, "files": 1}
    assert report["category_shares"]["generated"] == {"modeling": 0.5, "files": 0.5}
    assert report["distribution_generated_pass"] and report["distribution_retained_pass"]
    assert report["top_up_needed"] == {} and report["gate_pass"] is True
    assert json.loads((run_dir / "gate_report.json").read_text(encoding="utf-8")) == report

    lines = (run_dir / "gate.jsonl").read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines]
    assert [(r["trace_id"], r["retained"], r["drop_reason"]) for r in records] == [
        ("base-000", True, None),
        ("base-001", True, None),
        ("base-002", False, "duplicate"),
        ("base-003", False, "item_checks"),
    ]
    assert records[2]["duplicate_of"] == "base-000" and records[2]["passed_item_checks"]
    assert records[3]["failed"] == ["d3_hotkeys_in_evidence"]
    retained = (run_dir / "retained.jsonl").read_text(encoding="utf-8").splitlines()
    kept = [json.loads(line) for line in retained]
    assert [k["trace_id"] for k in kept] == ["base-000", "base-001"]
    assert kept[0]["item"] == DOOR_ITEM and kept[0]["source"] == "test-docs"
    assert kept[0]["prompt_version"] == "generator_v1"

    # The usual floor of 50 is not met by a batch of four, and the report says what is missing.
    report = run_gate(run_dir, sections, categories, GATE, GATE_SHA)
    assert not report["retained_pass"] and not report["gate_pass"]
    assert report["top_up_needed"] == {"modeling": 24, "files": 24}

    # Evidence must be the packs the run was generated from.
    changed = [s.model_copy() for s in sections]
    changed[0].text += " Changed."
    with pytest.raises(ValueError, match="different section packs"):
        run_gate(run_dir, changed, categories, small_batch(), GATE_SHA)


QUESTIONS = [
    "How do I save my IFC project for the first time?",
    "Which shortcut saves the project again after the first save?",
    "Where does Bonsai put the file when auto-save is enabled?",
    "What should I check in a viewer once the file is saved?",
    "How can I keep the earlier version when saving under a new name?",
    "Why must the schema be set before saving an IFC file?",
]


def write_run(run_dir: Path, sections, slots: list[tuple[str, str, dict | None]]) -> None:
    """A run directory as Step 1 leaves it: one (category, section, item) per slot."""
    run_dir.mkdir(parents=True)
    manifest = {"run_id": run_dir.name, "sections_sha256": pack_digest(sections)}
    (run_dir / "run.json").write_text(json.dumps(manifest), encoding="utf-8")
    with (run_dir / "generation.jsonl").open("w", encoding="utf-8") as handle:
        for slot, (category, section_id, item) in enumerate(slots):
            record = GenerationRecord(
                trace_id=f"{run_dir.name}-{slot:03d}",
                run_id=run_dir.name,
                slot=slot,
                category=category,
                section_id=section_id,
                source="test-docs",
                prompt_version="generator_v1",
                prompt_sha256="0" * 64,
                model="fake-model",
                temperature=0.7,
                first_attempt_valid=item is not None,
                valid=item is not None,
                item=item,
            )
            handle.write(record.model_dump_json() + "\n")


def test_gate_counts_schema_failures_and_trims_the_larger_category(pack, tmp_path):
    categories, sections = pack
    door, saving = "guides/door#adding-a-door", "guides/saving#saving"
    slots = [("modeling", door, DOOR_ITEM), ("modeling", door, None)]
    slots += [("files", saving, {**SAVE_ITEM, "question": q}) for q in QUESTIONS]
    run_dir = tmp_path / "runs" / "skew"
    write_run(run_dir, sections, slots)

    report = run_gate(run_dir, sections, categories, small_batch(), GATE_SHA)
    # 7 of 8 slots gave a valid item: under the 95% floor, so the gate fails on that alone.
    assert report["schema_valid_first_attempt_rate"] == 0.875
    assert not report["schema_validity_pass"] and not report["gate_pass"]
    assert report["dropped_by_check"] == {"schema": 1} and report["duplicates_removed"] == 0
    # One modeling item against six files items is 14%: two files items go, the latest first.
    assert report["category_counts"]["after_dedup"] == {"modeling": 1, "files": 6}
    assert report["category_shares"]["after_dedup"]["modeling"] == 0.1429
    assert report["balance_trimmed"] == 2 and report["retained"] == 5
    assert report["category_counts"]["retained"] == {"modeling": 1, "files": 4}
    assert report["distribution_retained_pass"] and report["retained_pass"]
    # The generated set itself is lopsided: two modeling slots against six.
    assert report["category_shares"]["generated"] == {"modeling": 0.25, "files": 0.75}

    lines = (run_dir / "gate.jsonl").read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines]
    assert len(records) == 8  # every slot has a gate record, the failed one too
    assert records[1]["checks"] == {"schema": False} and records[1]["drop_reason"] == "schema"
    assert [r["drop_reason"] for r in records[2:]] == [None, None, None, None, "balance", "balance"]


def test_gate_refuses_a_section_it_has_no_evidence_for(pack, tmp_path):
    categories, sections = pack
    run_dir = tmp_path / "runs" / "lost"
    write_run(run_dir, sections, [("modeling", "guides/door#removed", DOOR_ITEM)])
    with pytest.raises(KeyError, match="not in the packs"):
        run_gate(run_dir, sections, categories, small_batch(), GATE_SHA)


def test_gate_v2_config_changes_only_the_batch_checks():
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    v1 = tomllib.loads((root / "config" / "gate.toml").read_text(encoding="utf-8"))
    v2 = tomllib.loads((root / "config" / "gate_v2.toml").read_text(encoding="utf-8"))
    changed = {k for k in v1.keys() | v2.keys() if v1.get(k) != v2.get(k)}
    assert changed == {"version", "min_category_share", "min_retained", "retained_per_category"}
    assert (v2["min_category_share"], v2["min_retained"], v2["retained_per_category"]) == (
        0.20, 100, 20)


def test_gate_v2_keeps_exactly_the_cap_per_category():
    from mp1.gate import retained_targets

    v2 = GATE.model_copy(update={"min_category_share": 0.20, "min_retained": 100,
                                 "retained_per_category": 20})
    assert retained_targets({"a": 22, "b": 20, "c": 23, "d": 21, "e": 20}, v2) == dict.fromkeys(
        "abcde", 20)
    # short of the cap: balanced down to the smallest, and the floor of 100 is not met
    short = retained_targets({"a": 22, "b": 19, "c": 23, "d": 21, "e": 20}, v2)
    assert short == dict.fromkeys("abcde", 19) and sum(short.values()) < 100
    assert top_up_needed({"a": 22, "b": 19, "c": 23, "d": 21, "e": 20}, 100) == {"b": 1}
    # gate-v1 has no cap
    assert retained_targets({"a": 22, "b": 20}, GATE.model_copy(update={"min_category_share": 0.4})) == {"a": 22, "b": 20}
