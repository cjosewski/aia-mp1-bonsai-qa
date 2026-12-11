import json
from pathlib import Path

import pytest
from conftest import make_gated_run
from pydantic import ValidationError

from mp1.cli import main
from mp1.label import LABELS_FILE, MANIFEST_FILE, SUPERSEDED_FILE, label_plan, run_labeling
from mp1.rubric import Rubric, load_rubric
from mp1.runs import read_jsonl
from mp1.schemas import DIMENSIONS, LabelRecord
from mp1.sections import write_pack

ROOT = Path(__file__).resolve().parents[1]
# These tests were written for rubric-v2 and its revision of rubric-v1; rubric-v3 is
# checked on its own below.
RUBRIC_FILE = ROOT / "config" / "rubric_v2.toml"
DRAFT, RUBRIC_SHA = load_rubric(RUBRIC_FILE)
RUBRIC = DRAFT.model_copy(update={"approved": True})
ALL_PASS = ["p"] * 6 + [""]


class Script:
    """Scripted answers for the reviewer's prompts; running out ends the input."""

    def __init__(self, answers: list[str]) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if not self.answers:
            raise EOFError
        return self.answers.pop(0)


def label(run_dir, pack, answers, per_category=1, rubric=RUBRIC, sha=RUBRIC_SHA, **options):
    categories, sections = pack
    script, shown = Script(answers), []
    status = run_labeling(
        run_dir,
        sections,
        categories,
        rubric,
        sha,
        per_category,
        seed=7,
        ask=script,
        show=shown.append,
        width=80,
        **options,
    )
    return status, "\n".join(shown), script


def test_plan_is_even_stable_and_grows_from_the_front(pack, tmp_path):
    categories, sections = pack
    retained = read_jsonl(make_gated_run(tmp_path, sections) / "retained.jsonl")
    plan = label_plan(retained, categories, per_category=2, seed=7)
    by_trace = {r["trace_id"]: r["category"] for r in retained}
    assert [by_trace[t] for t in plan] == ["modeling", "files", "modeling", "files"]
    assert label_plan(list(reversed(retained)), categories, per_category=2, seed=7) == plan
    assert label_plan(retained, categories, per_category=3, seed=7)[:4] == plan
    # Asking for more than a category holds takes what there is.
    assert len(label_plan(retained, categories, per_category=9, seed=7)) == 6
    # Another seed draws another sample.
    assert any(
        label_plan(retained, categories, per_category=1, seed=seed) != plan[:2]
        for seed in range(20)
    )


def test_reviewer_labels_six_dimensions_and_each_item_is_saved(pack, tmp_path):
    categories, sections = pack
    run_dir = make_gated_run(tmp_path, sections)
    plan = label_plan(read_jsonl(run_dir / "retained.jsonl"), categories, 1, seed=7)
    answers = ["p", "p", "f", "names a tool the source lacks", "p", "p", "p", "", *ALL_PASS]
    status, shown, script = label(run_dir, pack, answers)

    records = read_jsonl(run_dir / LABELS_FILE)
    assert [r["trace_id"] for r in records] == plan
    first = LabelRecord(**records[0])
    assert first.labeler == "human" and first.rubric_version == "rubric-v2" and first.timestamp
    assert [getattr(first, name) for name in DIMENSIONS] == [1, 1, 0, 1, 1, 1]
    assert first.overall_pass is False
    assert first.reasons == {"tool_realism": "names a tool the source lacks"}
    assert records[1]["overall_pass"] is True and records[1]["reasons"] == {}

    assert status["planned"] == 2 and status["labeled"] == 2 and status["remaining"] == 0
    assert status["overall_pass"] == 1
    assert status["passes_by_dimension"]["tool_realism"] == 1
    assert status["passes_by_dimension"]["answer_completeness"] == 2
    assert script.answers == []  # every scripted answer was asked for

    # The reviewer sees the rule, the item, its source and every anchor.
    assert "Judge the item against the source and nothing else" in shown
    assert "Item 1 of 2" in shown and "Written for: Blender 5.2" in shown
    assert "QUESTION" in shown and "STEPS" in shown and "SOURCE SECTION" in shown
    for dimension in RUBRIC.dimensions:
        assert f"{dimension.code} {dimension.name}" in shown
    assert "Hazard list: losing unsaved IFC changes" in shown
    assert "D3 FAIL" in shown and "overall FAIL" in shown and "overall pass" in shown
    manifest = json.loads((run_dir / MANIFEST_FILE).read_text(encoding="utf-8"))
    assert manifest["plan"] == plan and manifest["rubric_sha256"] == RUBRIC_SHA


def test_keys_show_the_source_go_back_and_redo(pack, tmp_path):
    categories, sections = pack
    run_dir = make_gated_run(tmp_path, sections)
    plan = label_plan(read_jsonl(run_dir / "retained.jsonl"), categories, 1, seed=7)
    door_first = plan[0] in {"base-000", "base-002", "base-004"}
    answers = [
        "s",  # the section again
        "c",  # the page context
        "i",  # the item again
        "x",  # not a key
        "p",  # D1 pass
        "b",  # back to D1
        "f",  # D1 fail after all
        "",  # no reason
        *["p"] * 5,
        "r",  # redo the whole item
        *["p"] * 6,
        "",  # save
    ]
    status, shown, _ = label(run_dir, pack, answers)
    records = read_jsonl(run_dir / LABELS_FILE)
    # The redo replaced the first pass through: one record, all six passed.
    assert len(records) == 1 and records[0]["overall_pass"] is True
    assert status["labeled"] == 1 and status["remaining"] == 1  # the input ran out there
    assert "Type p or f." in shown and "D1 FAIL" in shown
    # Shown with the item, again on "s", and once more with the second item.
    assert shown.count("SOURCE SECTION") == 3
    # The page context is on screen with each item that has one, without being asked
    # for, and "c" prints it again; an item without context says so.
    assert shown.count("PAGE CONTEXT (") == (2 if door_first else 1)
    assert shown.count("This section has no page context.") == (1 if door_first else 3)
    assert "part of the source for D2 to D6 (D1 uses the section alone)" in shown
    assert "Stopped. Finished items are saved" in shown


def test_stopping_keeps_finished_items_and_the_next_session_carries_on(pack, tmp_path):
    categories, sections = pack
    run_dir = make_gated_run(tmp_path, sections)
    plan = label_plan(read_jsonl(run_dir / "retained.jsonl"), categories, 2, seed=7)
    status, shown, _ = label(run_dir, pack, [*ALL_PASS, "p", "p", "q"], per_category=2)
    assert status["labeled"] == 1 and status["remaining"] == 3
    assert [r["trace_id"] for r in read_jsonl(run_dir / LABELS_FILE)] == plan[:1]

    status, shown, _ = label(run_dir, pack, [*ALL_PASS, *ALL_PASS], per_category=2)
    assert "3 to label now; 1 already labeled" in shown and "Item 1 of 3" in shown
    assert status["labeled"] == 3 and status["remaining"] == 1
    assert [r["trace_id"] for r in read_jsonl(run_dir / LABELS_FILE)] == plan[:3]
    # Quitting at the save prompt drops that item only.
    status, _, _ = label(run_dir, pack, [*["p"] * 6, "q"], per_category=2)
    assert status["labeled"] == 3


def test_a_larger_sample_adds_to_the_labels_already_made(pack, tmp_path):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections)
    label(run_dir, pack, [*ALL_PASS, *ALL_PASS], per_category=1)
    status, _, _ = label(run_dir, pack, [*ALL_PASS, *ALL_PASS], per_category=2)
    assert status["planned"] == 4 and status["labeled"] == 4
    # Asking for the smaller sample later does not shrink the plan on record.
    status, _, _ = label(run_dir, pack, [], per_category=1)
    assert status["planned"] == 4 and status["remaining"] == 0


def test_relabeling_one_item_keeps_the_earlier_label_on_file(pack, tmp_path):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections)
    label(run_dir, pack, [*ALL_PASS, *ALL_PASS])
    first, second = (r["trace_id"] for r in read_jsonl(run_dir / LABELS_FILE))

    # Quitting a relabel changes nothing.
    label(run_dir, pack, ["p", "q"], redo=first)
    assert [r["trace_id"] for r in read_jsonl(run_dir / LABELS_FILE)] == [first, second]
    assert not (run_dir / SUPERSEDED_FILE).exists()

    answers = ["f", "misses the last stage", *["p"] * 5, ""]
    status, shown, _ = label(run_dir, pack, answers, redo=first)
    records = read_jsonl(run_dir / LABELS_FILE)
    assert [r["trace_id"] for r in records] == [second, first]
    assert records[1]["answer_completeness"] == 0 and records[1]["overall_pass"] is False
    superseded = read_jsonl(run_dir / SUPERSEDED_FILE)
    assert len(superseded) == 1 and superseded[0]["trace_id"] == first
    assert superseded[0]["overall_pass"] is True and superseded[0]["superseded_at"]
    assert status["labeled"] == 2 and "1 to label now" in shown

    with pytest.raises(ValueError, match="not among the items"):
        label(run_dir, pack, [], redo="base-999")


def test_no_labels_before_the_rubric_is_approved_or_the_gate_is_passed(pack, tmp_path):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections)
    with pytest.raises(ValueError, match="not approved"):
        label(run_dir, pack, ALL_PASS, rubric=DRAFT.model_copy(update={"approved": False}))
    assert not (run_dir / LABELS_FILE).exists() and not (run_dir / MANIFEST_FILE).exists()

    failed = make_gated_run(tmp_path / "failed", sections, gate_pass=False)
    with pytest.raises(ValueError, match="did not pass the gate"):
        label(failed, pack, ALL_PASS)
    status, _, _ = label(failed, pack, ALL_PASS, allow_failed_gate=True)
    assert status["labeled"] == 1

    (run_dir / "gate_report.json").unlink()
    with pytest.raises(ValueError, match="has not been through the gate"):
        label(run_dir, pack, ALL_PASS)


def test_labels_are_never_mixed_across_rubrics_or_section_packs(pack, tmp_path):
    categories, sections = pack
    run_dir = make_gated_run(tmp_path, sections)
    label(run_dir, pack, ALL_PASS)
    with pytest.raises(ValueError, match="rubric has changed"):
        label(run_dir, pack, ALL_PASS, sha="0" * 64)
    changed = [s.model_copy() for s in sections]
    changed[0].text += " Changed."
    with pytest.raises(ValueError, match="different section packs"):
        label(run_dir, (categories, changed), ALL_PASS)
    # Before any label exists, a revised rubric simply takes over.
    fresh = make_gated_run(tmp_path / "fresh", sections)
    label(fresh, pack, [])
    status, _, _ = label(fresh, pack, ALL_PASS, sha="0" * 64)
    assert status["labeled"] == 1


def test_rubric_file_defines_the_six_dimensions_in_order():
    assert [d.code for d in DRAFT.dimensions] == ["D1", "D2", "D3", "D4", "D5", "D6"]
    assert tuple(d.id for d in DRAFT.dimensions) == DIMENSIONS
    assert all(len(d.anchor) > 40 for d in DRAFT.dimensions)
    assert DRAFT.version == "rubric-v2" and len(RUBRIC_SHA) == 64 and len(DRAFT.hazards) == 6
    shuffled = DRAFT.model_dump(by_alias=True)
    shuffled["dimension"] = list(reversed(shuffled["dimension"]))
    with pytest.raises(ValidationError, match="D1 to D6"):
        Rubric(**shuffled)


def test_label_record_rejects_a_reason_for_an_unknown_dimension():
    labels = dict.fromkeys(DIMENSIONS, 1)
    record = LabelRecord(trace_id="a", labeler="human", overall_pass=True, **labels)
    assert record.reasons == {} and record.rubric_version is None
    with pytest.raises(ValidationError, match="unknown dimensions"):
        LabelRecord(
            trace_id="a", labeler="human", overall_pass=True, reasons={"style": "x"}, **labels
        )


def write_config(tmp_path: Path, pack, rubric_text: str) -> Path:
    """A config file whose paths all sit under tmp_path, for running the CLI."""
    _, sections = pack
    write_pack(sections, tmp_path / "sections.jsonl")
    (tmp_path / "rubric.toml").write_text(rubric_text, encoding="utf-8")
    config = tmp_path / "config.toml"
    config.write_text(
        '[generator]\nbase_url = "http://fake.test/v1"\nmodel = "fake-model"\n'
        "temperature = 0.7\n\n"
        "[run]\nseed = 7\nlabel_per_category = 1\n"
        f'categories_path = "{(tmp_path / "categories.toml").as_posix()}"\n'
        f'sections_paths = ["{(tmp_path / "sections.jsonl").as_posix()}"]\n'
        f'rubric_path = "{(tmp_path / "rubric.toml").as_posix()}"\n'
        f'runs_dir = "{(tmp_path / "runs").as_posix()}"\n',
        encoding="utf-8",
    )
    return config


def test_cli_refuses_a_draft_rubric_then_labels_and_reports(pack, tmp_path, monkeypatch, capsys):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections)
    draft = RUBRIC_FILE.read_text(encoding="utf-8")
    assert "approved = false" in draft or "approved = true" in draft
    config = write_config(tmp_path, pack, draft.replace("approved = true", "approved = false"))
    with pytest.raises(SystemExit, match="cannot label: rubric rubric-v2 is not approved"):
        main(["label", "--config", str(config), "--run-id", "base"])

    # Progress can be read at any time, approved or not.
    assert main(["label", "--config", str(config), "--run-id", "base", "--status"]) == 0
    assert json.loads(capsys.readouterr().out)["remaining"] == 2

    write_config(tmp_path, pack, draft.replace("approved = false", "approved = true"))
    answers = iter([*ALL_PASS, "f", "", *["p"] * 5, ""])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert main(["label", "--config", str(config), "--run-id", "base"]) == 0
    printed = capsys.readouterr().out
    status = json.loads(printed[printed.rindex("\n{") :])
    assert status["labeled"] == 2 and status["overall_pass"] == 1 and status["remaining"] == 0
    assert len(read_jsonl(run_dir / LABELS_FILE)) == 2


def test_a_revised_rubric_asks_only_the_changed_dimension_and_keeps_the_rest(pack, tmp_path):
    from mp1.rubric import load_earlier, unchanged_dimensions

    _, sections = pack
    old, old_sha = load_rubric(ROOT / "config" / "rubric_v1.toml")
    new, new_sha = load_rubric(RUBRIC_FILE)
    assert load_earlier(RUBRIC_FILE, new)[1] == old_sha
    assert sorted(set(DIMENSIONS) - unchanged_dimensions(new, old)) == ["scope_appropriateness"]

    run_dir = make_gated_run(tmp_path, sections, per_category=2)
    first_pass = ["p", "f", "no risk named", "p", "f", "adds a reason", "p", "p", ""]
    label(run_dir, pack, [*first_pass, *ALL_PASS], rubric=old, sha=old_sha)
    first, second = (r["trace_id"] for r in read_jsonl(run_dir / LABELS_FILE))

    # The new rubric cannot simply relabel in full, and D4 must be among the asked.
    with pytest.raises(ValueError, match="rubric has changed"):
        label(run_dir, pack, ALL_PASS, rubric=new, sha=new_sha)
    with pytest.raises(ValueError, match="scope_appropriateness changed"):
        label(
            run_dir,
            pack,
            [],
            rubric=new,
            sha=new_sha,
            only=["safety_specificity"],
            revision=(old, old_sha),
        )

    status, shown, script = label(
        run_dir,
        pack,
        ["p", "", "f", "invents a shortcut", ""],
        rubric=new,
        sha=new_sha,
        only=["scope_appropriateness"],
        revision=(old, old_sha),
    )
    assert "Kept from rubric-v1: D1 pass, D2 FAIL, D3 pass, D5 pass, D6 pass" in shown
    assert sum("why" not in p and p.strip() == ">" for p in script.prompts) == 2
    records = {r["trace_id"]: r for r in read_jsonl(run_dir / LABELS_FILE)}
    one, two = records[first], records[second]
    assert one["rubric_version"] == "rubric-v2" and one["carried_from"] == "rubric-v1"
    assert one["scope_appropriateness"] == 1 and one["safety_specificity"] == 0
    assert one["reasons"] == {"safety_specificity": "no risk named"}
    assert sorted(one["carried"]) == sorted(set(DIMENSIONS) - {"scope_appropriateness"})
    assert two["scope_appropriateness"] == 0 and two["overall_pass"] is False
    assert two["reasons"] == {"scope_appropriateness": "invents a shortcut"}
    assert len(read_jsonl(run_dir / SUPERSEDED_FILE)) == 2
    assert status["rubric_versions"] == ["rubric-v2"]
    manifest = json.loads((run_dir / MANIFEST_FILE).read_text())
    assert (
        manifest["rubric_version"] == "rubric-v2"
        and manifest["revisions"][0]["from"] == "rubric-v1"
    )

    # Done: a second pass finds nothing left to ask.
    status, shown, _ = label(
        run_dir,
        pack,
        [],
        rubric=new,
        sha=new_sha,
        only=["scope_appropriateness"],
        revision=(old, old_sha),
    )
    assert "0 to label now" in shown


def test_asking_one_dimension_needs_an_earlier_label_for_every_item(pack, tmp_path):
    _, sections = pack
    old, old_sha = load_rubric(ROOT / "config" / "rubric_v1.toml")
    new, new_sha = load_rubric(RUBRIC_FILE)
    run_dir = make_gated_run(tmp_path, sections)
    with pytest.raises(ValueError, match="no label yet"):
        label(
            run_dir,
            pack,
            [],
            rubric=new,
            sha=new_sha,
            only=["scope_appropriateness"],
            revision=(old, old_sha),
        )
    with pytest.raises(ValueError, match="revises an earlier one"):
        label(run_dir, pack, [], rubric=new, sha=new_sha, only=["scope_appropriateness"])


def test_rubric_v3_changes_only_the_evidence_wording_and_d1():
    current, _ = load_rubric(ROOT / "config" / "rubric_v3.toml")
    assert current.version == "rubric-v3" and current.approved
    assert current.revises == "rubric_v2.toml"
    assert "curation notes" in current.evidence and "page context" not in current.evidence
    changed = {d.id for d, old in zip(current.dimensions, DRAFT.dimensions) if d.anchor != old.anchor}
    assert changed == {"answer_completeness"}
    assert current.hazards == DRAFT.hazards


def test_rubric_v4_changes_only_the_d1_and_d3_anchors():
    current, _ = load_rubric(ROOT / "config" / "rubric_v4.toml")
    v3, _ = load_rubric(ROOT / "config" / "rubric_v3.toml")
    assert current.version == "rubric-v4" and current.approved
    assert current.revises == "rubric_v3.toml"
    assert current.evidence == v3.evidence and current.hazards == v3.hazards
    changed = {d.id for d, old in zip(current.dimensions, v3.dimensions) if d.anchor != old.anchor}
    assert changed == {"answer_completeness", "tool_realism"}
    d1, d3 = current.dimensions[0].anchor, current.dimensions[2].anchor
    assert "values the section gives" in d1 and "closing notes and checks are stages" in d1
    assert "in the place the source gives for it" in d3


def test_rubric_v5_changes_only_the_d1_and_d5_anchors():
    current, _ = load_rubric(ROOT / "config" / "rubric.toml")
    v4, _ = load_rubric(ROOT / "config" / "rubric_v4.toml")
    assert current.version == "rubric-v5" and current.approved
    assert current.revises == "rubric_v4.toml"
    assert current.evidence == v4.evidence and current.hazards == v4.hazards
    changed = {d.id for d, old in zip(current.dimensions, v4.dimensions) if d.anchor != old.anchor}
    assert changed == {"answer_completeness", "context_clarity"}
    assert "closing observation" in current.dimensions[0].anchor
    assert "troubleshooting item" in current.dimensions[4].anchor
