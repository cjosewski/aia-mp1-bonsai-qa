import json
import tomllib
from pathlib import Path

import pytest
from conftest import DOOR_SECTION, GOOD_ITEM, make_gated_run
from pydantic import ValidationError

from mp1.cli import main
from mp1.config import Config
from mp1.judge import (
    DimensionCheck,
    JudgeVerdict,
    SplitPrompt,
    render_dimension_prompt,
    render_item,
    render_judge_prompt,
    run_judge,
    skipped,
    unconfirmed_findings,
)
from mp1.label import LABELS_FILE
from mp1.rubric import load_rubric
from mp1.runs import append_jsonl, read_jsonl
from mp1.schemas import DIMENSIONS, LabelRecord
from mp1.sections import write_pack

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "prompts" / "judge_v1.md"
SPLIT = ROOT / "prompts" / "judge_v4.toml"  # one call for each dimension
# Written against rubric-v2 (rubric-v3 changes wording only; see test_label.py).
RUBRIC_FILE = ROOT / "config" / "rubric_v2.toml"
DRAFT, RUBRIC_SHA = load_rubric(RUBRIC_FILE)
RUBRIC = DRAFT.model_copy(update={"approved": True})


def verdict(**fails: str) -> dict:
    """A judge response: every dimension passes except the ones named, with their reason."""
    return {
        name: {"reason": fails.get(name, f"{name} holds."), "passed": name not in fails}
        for name in DIMENSIONS
    }


def check(passed: bool = True, reason: str = "Nothing is missing.", findings=("none",)) -> dict:
    """One answer of a per-dimension judge prompt."""
    return {"findings": list(findings), "reason": reason, "passed": passed}


def make_config(tmp_path: Path, judge_temperature: float = 0.0) -> Config:
    endpoint = {"base_url": "http://fake.test/v1", "model": "fake-model"}
    return Config(
        generator={**endpoint, "temperature": 0.7},
        judge={**endpoint, "model": "judge-model", "temperature": judge_temperature},
        run={"runs_dir": tmp_path / "runs"},
    )


def judge(tmp_path, pack, endpoint, rubric=RUBRIC, sha=RUBRIC_SHA, prompt=PROMPT, **options):
    _, sections = pack
    config = options.pop("config", None) or make_config(tmp_path)
    return run_judge(
        config, sections, rubric, sha, prompt, "base", endpoint.llm(temperature=0.0), **options
    )


def test_prompt_shows_the_rubric_the_evidence_and_the_item(pack):
    _, sections = pack
    template = PROMPT.read_text(encoding="utf-8")
    door = next(s for s in sections if s.id == DOOR_SECTION)
    text = render_judge_prompt(template, RUBRIC, door, GOOD_ITEM)
    assert "Judge the item against the source and nothing else" in text
    assert "The item is written for: Blender 5.2 with Bonsai 0.9.0-post1, IFC schema IFC4." in text
    assert '<source_section title="Door > Adding a Door">' in text
    assert "Select the wall where you want to place the door." in text
    assert text.index("</source_section>") < text.index("<page_context>") < text.index("<item>")
    assert "Question: How do I add a door to a wall?" in text
    assert "1. Select the wall." in text and "- Create Door tool" in text
    # Every anchor, word for word, under the key the judge must answer with.
    for dimension in RUBRIC.dimensions:
        assert f"{dimension.code} {dimension.name} (key: {dimension.id})" in text
        assert dimension.anchor in text
    assert "Hazard list: losing unsaved IFC changes;" in text
    assert "${" not in text and "\n\n\n" not in text
    # A section without page context gets no context block.
    saving = next(s for s in sections if s.id != DOOR_SECTION and s.task_like)
    assert "page_context" not in render_judge_prompt(template, RUBRIC, saving, GOOD_ITEM)


def test_judge_labels_every_item_in_the_reviewers_record_shape(pack, tmp_path, fake_endpoint):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections)
    responses = [
        verdict(),
        verdict(tool_realism="Names a Select Wall tool the source lacks."),
        verdict(safety_specificity="Only says to be careful.", tip_usefulness="Repeats step 2."),
        verdict(),
        verdict(),
        verdict(context_clarity="No starting point is given."),
    ]
    endpoint = fake_endpoint(responses)
    summary = judge(tmp_path, pack, endpoint)

    out = run_dir / "judge" / "judge_v1"
    labels = [LabelRecord(**row) for row in read_jsonl(out / "labels.jsonl")]
    assert [label.trace_id for label in labels] == [f"base-{n:03d}" for n in range(6)]
    second = labels[1]
    assert second.labeler == "llm_judge" and second.judge_prompt_version == "judge_v1"
    assert second.rubric_version == "rubric-v2" and second.timestamp
    assert second.tool_realism == 0 and second.overall_pass is False
    assert second.reasons["tool_realism"] == "Names a Select Wall tool the source lacks."
    assert set(second.reasons) == set(DIMENSIONS)  # a reason for every dimension, pass or fail
    assert labels[0].overall_pass is True

    assert summary["retained_items"] == 6 and summary["labeled_items"] == 6
    assert summary["missing_items"] == 0 and summary["failed_calls"] == 0
    assert summary["overall_pass"] == 3 and summary["overall_pass_rate"] == 0.5
    assert summary["pass_rate_by_dimension"]["tool_realism"] == 0.8333
    assert summary["pass_rate_by_dimension"]["answer_completeness"] == 1.0
    assert json.loads((out / "summary.json").read_text(encoding="utf-8"))["calls"] == 6

    log = read_jsonl(out / "log.jsonl")
    assert len(log) == 6 and log[0]["attempts"][0]["raw_response"]
    assert log[0]["model"] == "judge-model" and log[0]["temperature"] == 0.0
    manifest = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert manifest["judge_prompt_version"] == "judge_v1" and len(manifest["prompt_sha256"]) == 64
    assert manifest["rubric_sha256"] == RUBRIC_SHA and manifest["temperature"] == 0.0
    assert manifest["generator_temperature"] == 0.7
    # The call goes out at the judge's temperature, with the item and its source in it.
    request = endpoint.requests[0]
    assert request["temperature"] == 0.0
    sent = " ".join(m["content"] for m in request["messages"])
    assert "Question: Question number 0?" in sent and "Adding a Door" in sent


def test_bad_output_is_retried_then_left_for_the_next_call(pack, tmp_path, fake_endpoint):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections, per_category=1)
    broken = {"answer_completeness": {"reason": "fine", "passed": True}}  # five keys missing
    # item 0: invalid then valid; item 1: invalid twice, so it gets no label
    endpoint = fake_endpoint(["not json", verdict(), broken, broken])
    summary = judge(tmp_path, pack, endpoint)
    out = run_dir / "judge" / "judge_v1"
    assert [r["trace_id"] for r in read_jsonl(out / "labels.jsonl")] == ["base-000"]
    assert summary["labeled_items"] == 1 and summary["missing_items"] == 1
    assert summary["calls"] == 2 and summary["failed_calls"] == 1
    log = read_jsonl(out / "log.jsonl")
    assert len(log[0]["attempts"]) == 2 and log[0]["valid"]
    assert not log[1]["valid"] and log[1]["label"] is None and log[1]["attempts"][1]["errors"]

    # The next call asks only for the item that is still missing.
    again = fake_endpoint([verdict()])
    summary = judge(tmp_path, pack, again)
    assert len(again.requests) == 1 and summary["missing_items"] == 0
    assert summary["labeled_items"] == 2 and summary["calls"] == 3


def test_calibration_pass_judges_only_what_the_human_labeled(pack, tmp_path, fake_endpoint):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections)
    for trace_id in ("base-001", "base-004"):
        labels = dict.fromkeys(DIMENSIONS, 1)
        human = LabelRecord(trace_id=trace_id, labeler="human", overall_pass=True, **labels)
        append_jsonl(run_dir / LABELS_FILE, human.model_dump())
    endpoint = fake_endpoint([verdict(), verdict()])
    summary = judge(tmp_path, pack, endpoint, only_labeled=True)
    out = run_dir / "judge" / "judge_v1"
    assert [r["trace_id"] for r in read_jsonl(out / "labels.jsonl")] == ["base-001", "base-004"]
    assert summary["human_labeled_items"] == 2 and summary["human_labeled_and_judged"] == 2
    assert summary["retained_items"] == 6 and summary["missing_items"] == 4

    # A trial of two items, then the full pass: only the remaining items are asked for.
    rest = fake_endpoint([verdict()] * 4)
    assert judge(tmp_path, pack, rest, limit=2)["labeled_items"] == 3
    assert judge(tmp_path, pack, rest)["missing_items"] == 0 and len(rest.requests) == 4


def test_judge_waits_for_the_rubric_and_runs_colder_than_the_generator(
    pack, tmp_path, fake_endpoint
):
    _, sections = pack
    make_gated_run(tmp_path, sections)
    idle = fake_endpoint([])
    with pytest.raises(ValueError, match="not approved"):
        judge(tmp_path, pack, idle, rubric=DRAFT.model_copy(update={"approved": False}))
    with pytest.raises(ValueError, match="must be lower than the generator"):
        judge(tmp_path, pack, idle, config=make_config(tmp_path, judge_temperature=0.7))
    no_judge = Config(
        generator={"base_url": "http://fake.test/v1", "model": "m", "temperature": 0.7},
        run={"runs_dir": tmp_path / "runs"},
    )
    with pytest.raises(ValueError, match=r"no \[judge\] table"):
        judge(tmp_path, pack, idle, config=no_judge)
    assert idle.requests == [] and not (tmp_path / "runs" / "base" / "judge").exists()


def test_a_judge_run_keeps_one_prompt_one_rubric_and_one_evidence(pack, tmp_path, fake_endpoint):
    categories, sections = pack
    make_gated_run(tmp_path, sections, per_category=1)
    judge(tmp_path, pack, fake_endpoint([verdict(), verdict()]))
    idle = fake_endpoint([])

    edited = tmp_path / "judge_v1.md"  # same version name, different text
    edited.write_text(PROMPT.read_text(encoding="utf-8") + "\nBe strict.\n", encoding="utf-8")
    with pytest.raises(ValueError, match="different prompt_sha256.*new version file"):
        judge(tmp_path, pack, idle, prompt=edited)
    with pytest.raises(ValueError, match="different rubric_sha256"):
        judge(tmp_path, pack, idle, sha="0" * 64)
    changed = [s.model_copy() for s in sections]
    changed[0].text += " Changed."
    with pytest.raises(ValueError, match="different section packs"):
        judge(tmp_path, (categories, changed), idle)

    # A revised prompt under a new name runs on the same items, beside the first.
    revised = tmp_path / "judge_v2.md"
    revised.write_text(edited.read_text(encoding="utf-8"), encoding="utf-8")
    summary = judge(tmp_path, pack, fake_endpoint([verdict(), verdict()]), prompt=revised)
    assert summary["labeled_items"] == 2
    judge_root = tmp_path / "runs" / "base" / "judge"
    assert sorted(p.name for p in judge_root.iterdir()) == ["judge_v1", "judge_v2"]
    v2 = read_jsonl(judge_root / "judge_v2" / "labels.jsonl")
    assert {row["judge_prompt_version"] for row in v2} == {"judge_v2"}


def test_verdict_takes_pass_for_passed_and_needs_all_six_dimensions():
    payload = verdict()
    payload["tool_realism"] = {"reason": "Names a tool the source lacks.", "pass": False}
    parsed = JudgeVerdict(**payload)
    assert parsed.tool_realism.passed is False and parsed.answer_completeness.passed is True
    del payload["tip_usefulness"]
    with pytest.raises(ValidationError, match="tip_usefulness"):
        JudgeVerdict(**payload)
    payload["tip_usefulness"] = {"reason": "", "passed": True}
    with pytest.raises(ValidationError, match="reason"):
        JudgeVerdict(**payload)


def test_cli_judges_a_run_and_refuses_a_draft_rubric(
    pack, tmp_path, monkeypatch, capsys, fake_endpoint
):
    _, sections = pack
    make_gated_run(tmp_path, sections, per_category=1)
    write_pack(sections, tmp_path / "sections.jsonl")
    rubric_text = RUBRIC_FILE.read_text(encoding="utf-8")
    rubric_path = tmp_path / "rubric.toml"
    rubric_path.write_text(rubric_text.replace("approved = true", "approved = false"), "utf-8")
    config = tmp_path / "config.toml"
    config.write_text(
        '[generator]\nbase_url = "http://fake.test/v1"\nmodel = "fake-model"\n'
        "temperature = 0.7\n\n"
        '[judge]\nbase_url = "http://fake.test/v1"\nmodel = "judge-model"\n'
        "temperature = 0.0\n\n"
        "[run]\n"
        f'categories_path = "{(tmp_path / "categories.toml").as_posix()}"\n'
        f'sections_paths = ["{(tmp_path / "sections.jsonl").as_posix()}"]\n'
        f'rubric_path = "{rubric_path.as_posix()}"\n'
        f'runs_dir = "{(tmp_path / "runs").as_posix()}"\n',
        encoding="utf-8",
    )
    endpoint = fake_endpoint([verdict(), verdict(tip_usefulness="Generic advice.")])
    monkeypatch.setattr(
        "mp1.cli.StructuredLLM", lambda settings: endpoint.llm(temperature=settings.temperature)
    )
    arguments = ["judge", "--config", str(config), "--run-id", "base", "--prompt", str(PROMPT)]
    with pytest.raises(SystemExit, match="cannot judge: rubric rubric-v2 is not approved"):
        main(arguments)
    assert endpoint.requests == [] and not (tmp_path / "runs" / "base" / "judge").exists()

    rubric_path.write_text(rubric_text.replace("approved = false", "approved = true"), "utf-8")
    assert main(arguments) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["labeled_items"] == 2 and summary["overall_pass"] == 1
    assert (tmp_path / "runs" / "base" / "judge" / "judge_v1" / "step4.log").is_file()


def test_per_dimension_prompt_shows_one_anchor_and_only_the_evidence_it_uses(pack):
    _, sections = pack
    prompt = SplitPrompt(**tomllib.loads(SPLIT.read_text(encoding="utf-8")))
    door = next(s for s in sections if s.id == DOOR_SECTION)
    texts = {
        name: render_dimension_prompt(prompt, RUBRIC, door, GOOD_ITEM, name) for name in DIMENSIONS
    }
    for dimension in RUBRIC.dimensions:
        text = texts[dimension.id]
        assert "Judge the item against the source and nothing else" in text
        assert '<source_section title="Door > Adding a Door">' in text
        assert "Question: How do I add a door to a wall?" in text
        # Its own anchor, word for word, and no other dimension's.
        assert f"{dimension.code} {dimension.name}\n{dimension.anchor}" in text
        others = [d for d in RUBRIC.dimensions if d.id != dimension.id]
        assert not any(f"{d.code} {d.name}" in text for d in others)
        assert '"findings", "reason", "passed"' in text
        assert "${" not in text and "\n\n\n" not in text
    # D1 is judged against the section alone, so the page context is not even shown.
    assert "<page_context>" not in texts["answer_completeness"]
    assert all("<page_context>" in texts[name] for name in DIMENSIONS[1:])
    assert "Hazard list: losing unsaved IFC changes;" in texts["safety_specificity"]
    assert "Hazard list" not in texts["tool_realism"]
    # The six calls share everything up to the end of the item, which the server can reuse.
    shared = {text[: text.index("</item>")] for text in texts.values()}
    assert len(shared) == 1
    # A prompt file must bring a check for every dimension.
    with pytest.raises(ValidationError, match="a check for each of D1 to D6"):
        SplitPrompt(opening="a", closing="b", dimensions={"tool_realism": {"check": "c"}})


def test_per_dimension_judge_asks_six_times_and_writes_one_label(pack, tmp_path, fake_endpoint):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections, per_category=1)  # base-000 and base-001
    missing = check(
        False,
        "A stage has no Step.",
        ['Select the wall: step 1 "Select the wall."', "Set the 3D cursor: no Step"],
    )
    endpoint = fake_endpoint([missing, *[check()] * 5, *[check()] * 6])
    summary = judge(tmp_path, pack, endpoint, prompt=SPLIT)

    out = run_dir / "judge" / "judge_v4"
    labels = [LabelRecord(**row) for row in read_jsonl(out / "labels.jsonl")]
    assert [label.trace_id for label in labels] == ["base-000", "base-001"]
    first = labels[0]
    assert first.answer_completeness == 0 and first.tool_realism == 1
    assert first.overall_pass is False and labels[1].overall_pass is True
    assert first.judge_prompt_version == "judge_v4" and first.labeler == "llm_judge"
    # The findings stay with the reason, so a disagreement can be traced to what was checked.
    assert first.reasons["answer_completeness"] == (
        'A stage has no Step. Findings: Select the wall: step 1 "Select the wall." | '
        "Set the 3D cursor: no Step"
    )
    assert set(first.reasons) == set(DIMENSIONS)
    assert summary["labeled_items"] == 2 and summary["calls"] == 2 and summary["failed_calls"] == 0

    # Six requests for each item, one dimension each, in the rubric's order.
    assert len(endpoint.requests) == 12
    sent = [" ".join(m["content"] for m in request["messages"]) for request in endpoint.requests]
    for text, dimension in zip(sent[:6], RUBRIC.dimensions, strict=True):
        assert f"{dimension.code} {dimension.name}" in text
    assert "<page_context>" not in sent[0] and "<page_context>" in sent[1]  # the door item
    assert "<page_context>" not in sent[7]  # the second item's section has no page context
    log = read_jsonl(out / "log.jsonl")
    assert [a["dimension"] for a in log[0]["attempts"]] == list(DIMENSIONS)
    assert log[0]["valid"] and log[0]["label"]["answer_completeness"] == 0


def test_per_dimension_judge_gives_no_label_until_all_six_answer(pack, tmp_path, fake_endpoint):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections, per_category=1)
    # base-000: D1 and D2 answer, D3 fails twice, so D4 to D6 are not asked. base-001 is fine.
    endpoint = fake_endpoint(
        [check(), check(), "not json", {"reason": "no verdict"}, *[check()] * 6]
    )
    summary = judge(tmp_path, pack, endpoint, prompt=SPLIT)
    out = run_dir / "judge" / "judge_v4"
    assert [r["trace_id"] for r in read_jsonl(out / "labels.jsonl")] == ["base-001"]
    assert len(endpoint.requests) == 10
    assert summary["labeled_items"] == 1 and summary["failed_calls"] == 1
    failed = read_jsonl(out / "log.jsonl")[0]
    assert not failed["valid"] and failed["label"] is None
    assert failed["error"].startswith("tool_realism:")
    assert [a["dimension"] for a in failed["attempts"]] == [
        "answer_completeness",
        "safety_specificity",
        "tool_realism",
        "tool_realism",
    ]

    # The next call asks all six dimensions again for the item without a label.
    again = fake_endpoint([check()] * 6)
    summary = judge(tmp_path, pack, again, prompt=SPLIT)
    assert len(again.requests) == 6 and summary["missing_items"] == 0


def test_dimension_check_takes_pass_for_passed_and_keeps_findings_optional():
    plain = DimensionCheck(**{"reason": "Fine.", "pass": True})
    assert plain.passed is True and plain.as_reason() == "Fine."
    with pytest.raises(ValidationError):
        DimensionCheck(findings=["x"], reason="", passed=True)
    # A list that repeats one entry, or runs on, is not an answer.
    assert DimensionCheck(findings=["a", "a", "b"], reason="Fine.", passed=True).passed
    with pytest.raises(ValidationError, match="write each finding once"):
        DimensionCheck(findings=["a: found"] * 3, reason="Fine.", passed=True)
    with pytest.raises(ValidationError, match="write each finding once"):
        DimensionCheck(findings=[f"name {n}" for n in range(41)], reason="Fine.", passed=True)


def test_a_looping_answer_is_asked_for_again(pack, tmp_path, fake_endpoint):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections, per_category=1)
    cut_off = ("length", '{"findings": ["Wall: found", "Wall: found", "Wall: fo')
    repeats = check(findings=["Wall: found"] * 5)

    # judge_v4 has no cut-off note: an answer cut off at the output limit is not asked for
    # again, and the item stays without a label.
    endpoint = fake_endpoint([cut_off, *[check()] * 6])
    summary = judge(tmp_path, pack, endpoint, prompt=SPLIT)
    assert summary["labeled_items"] == 1 and summary["failed_calls"] == 1
    assert len(endpoint.requests) == 7

    # With a note in the prompt file, the same request goes out once more with the note
    # at its end. A complete answer that repeats itself is refused and asked for again too.
    noted = tmp_path / "judge_v9.toml"
    text = SPLIT.read_text(encoding="utf-8")
    note = 'cut_off_note = "Write each finding once and end the list."\n\n[dimensions.answer'
    noted.write_text(text.replace("[dimensions.answer", note, 1), encoding="utf-8")
    endpoint = fake_endpoint([cut_off, check(), repeats, check(), *[check()] * 4, *[check()] * 6])
    summary = judge(tmp_path, pack, endpoint, prompt=noted)
    assert summary["labeled_items"] == 2 and summary["failed_calls"] == 0
    assert len(endpoint.requests) == 14
    sent = [request["messages"][-1]["content"] for request in endpoint.requests]
    assert not sent[0].rstrip().endswith("end the list.")
    assert sent[1].rstrip().endswith("Write each finding once and end the list.")
    assert sent[1].startswith(sent[0].rstrip())
    first = read_jsonl(run_dir / "judge" / "judge_v9" / "log.jsonl")[0]
    assert [a["attempt"] for a in first["attempts"]] == list(range(1, 9))
    assert [a["dimension"] for a in first["attempts"]][:4] == [
        "answer_completeness",
        "answer_completeness",
        "safety_specificity",
        "safety_specificity",
    ]
    assert first["attempts"][0]["finish_reason"] == "length" and first["valid"]


def test_quoted_evidence_is_looked_up_where_it_should_be():
    steps = "Select the wall.\nClick 'Add Void' in the top bar, or press SHIFT + O."
    confirmed = [
        'Select the wall => step 1: "Select the wall."',
        "Add the void => step 2: \"Click 'Add Void' in the top bar\"",  # quote marks differ
        'Use the shortcut => step 2: "press Shift+O"',  # spacing and case of a shortcut
        'Both => steps 1-2: "Select the wall ... press SHIFT + O"',  # an ellipsis joins pieces
        "nothing to check: the section gives no stages for this task",
    ]
    assert unconfirmed_findings(confirmed, steps) == []
    refused = [
        'Adjust the size => step 3: "Adjust the opening as needed"',  # not in the steps
        "Adjust the position => no Step",
        "Regen => none",
        'Add Void => different place: "top bar"',
        "Select the wall => step 1",  # says so, quotes nothing
        "Select the wall: found",  # not in the shape asked for
        'Too short => "ab"',
    ]
    assert unconfirmed_findings(refused, steps) == refused

    # Without the demand for quotation marks, what follows "=>" is the copied text.
    plain = [
        "Select the wall => step 1: Select the wall.",
        "Add the void => step 2: Click 'Add Void' in the top bar",
        "Both => step 1: Select the wall and step 2: press SHIFT + O",
        'Still quoted => step 2: "or press SHIFT + O"',
        "The shortcut => SHIFT + O",
        "A one-character control => +",
    ]
    assert unconfirmed_findings(plain, steps + " Click +.", quote_marks=False) == []
    assert unconfirmed_findings(plain[:1], steps) == plain[:1]  # judge_v5 wants the marks
    loose = ["Adjust the size => step 3: Adjust the opening", "Regen => none", "No arrow at all"]
    assert unconfirmed_findings(loose, steps, quote_marks=False) == loose

    # Given the steps one by one, a copy the judge shortened still counts: most of its
    # words stand in one step. Words gathered from several steps, or from nowhere, do not.
    numbered = [
        "Set the 'Length Unit', the 'Area Unit' and the 'Volume Unit' for the project.",
        "Click 'Create Project' in the Project Info panel.",
    ]
    text = "\n".join(numbered)
    shortened = ["Choose the area unit => step 1: Set the 'Area Unit' for the project"]
    assert unconfirmed_findings(shortened, text, quote_marks=False) == shortened
    assert unconfirmed_findings(shortened, text, quote_marks=False, units=numbered) == []
    mixed = ["Create it => step 2: Click 'Create Project' and set the 'Volume Unit' first"]
    invented = ["Save it => step 2: Save the project file to disk before closing"]
    assert unconfirmed_findings(mixed, text, quote_marks=False, units=numbered) == mixed
    assert unconfirmed_findings(invented, text, quote_marks=False, units=numbered) == invented


def test_a_dimension_can_be_shown_part_of_the_item_and_have_its_quotes_checked(
    pack, tmp_path, fake_endpoint
):
    _, sections = pack
    assert render_item(GOOD_ITEM, ["question", "steps"]).splitlines()[:2] == [
        "Question: How do I add a door to a wall?",
        "Steps:",
    ]
    assert "Tips:" in render_item(GOOD_ITEM) and "Tips:" not in render_item(GOOD_ITEM, ["steps"])

    run_dir = make_gated_run(tmp_path, sections, per_category=1)
    first_step = read_jsonl(run_dir / "retained.jsonl")[0]["item"]["steps"][0]
    checked = tmp_path / "judge_v9.toml"
    text = SPLIT.read_text(encoding="utf-8").replace(
        "[dimensions.answer_completeness]\ncontext = false",
        '[dimensions.answer_completeness]\ncontext = false\nparts = ["question", "steps"]\n'
        'quotes = "steps"',
        1,
    )
    checked.write_text(text, encoding="utf-8")
    honest = check(findings=[f'First stage => step 1: "{first_step}"'])
    invented = check(findings=['First stage => step 1: "Open the Type Manager and pick a door."'])
    endpoint = fake_endpoint([honest, *[check()] * 5, invented, *[check()] * 5])
    judge(tmp_path, pack, endpoint, prompt=checked)

    labels = read_jsonl(run_dir / "judge" / "judge_v9" / "labels.jsonl")
    assert labels[0]["answer_completeness"] == 1
    # The judge said pass, but the words it quoted are not in the numbered steps.
    assert labels[1]["answer_completeness"] == 0 and labels[1]["overall_pass"] is False
    reason = labels[1]["reasons"]["answer_completeness"]
    assert "Not confirmed in the numbered steps" in reason and "Open the Type Manager" in reason
    # D1 is shown the question and the steps only; the other calls see the whole item.
    sent = [request["messages"][-1]["content"] for request in endpoint.requests]
    assert "Steps:" in sent[0] and "Tips:" not in sent[0] and "Answer:" not in sent[0]
    assert "Tips:" in sent[1] and "Answer:" in sent[1]


PRODUCT = r"(blender|bonsai)( add-?on| addon| extension)?( v?\d[\w.-]*)?"
KEY = r".*\bkey|(ctrl|shift|alt)\+.*"


def test_findings_about_the_product_or_a_key_can_be_skipped():
    patterns = [PRODUCT, KEY]
    for finding in [
        "Bonsai Add-on => none",
        "Blender 5.2 => none",
        "Bonsai 0.9.0-post1 => none",
        "Blender => none",
        "bonsai addon => none",
        "Delete key => none",
        "Shift+G => none",
    ]:
        assert skipped(finding, patterns), finding
    for finding in [
        "Blender 3D Viewport => none",
        "Bonsai Project Overview panel => none",
        "Add Wall => none",
        "Keyframe panel => none",
    ]:
        assert not skipped(finding, patterns), finding
    assert not skipped("Bonsai Add-on => none", [])  # earlier prompts skip nothing

    source = "Open the Project Overview panel."
    findings = ["Bonsai Add-on => none", "Project Overview panel => Project Overview panel"]
    assert unconfirmed_findings(findings, source, quote_marks=False) == findings[:1]
    assert unconfirmed_findings(findings, source, quote_marks=False, skip_subjects=patterns) == []


def test_a_stage_copied_into_a_step_is_not_missed():
    steps = ["Select the wall and press Shift+G to regenerate the wall geometry.", "Save."]
    missed = ["Select the wall and press Shift+G to regenerate the wall geometry => no Step"]
    truly = ["Flip the window with the flip tool => no Step"]
    text = "\n".join(steps)
    assert unconfirmed_findings(missed, text, False, steps) == missed
    assert unconfirmed_findings(missed, text, False, steps, stage_lookup=True) == []
    assert unconfirmed_findings(truly, text, False, steps, stage_lookup=True) == truly


def test_the_code_can_give_the_verdict_from_confirmed_findings(pack, tmp_path, fake_endpoint):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections, per_category=1)
    source_words = sections[0].text.split(".")[0].strip().split()[:3]
    copied = " ".join(source_words)
    ruled = tmp_path / "judge_v9.toml"
    text = SPLIT.read_text(encoding="utf-8").replace(
        "[dimensions.tool_realism]\n",
        '[dimensions.tool_realism]\nquotes = "source"\nquote_marks = false\n'
        f"skip_subjects = ['{PRODUCT}']\nverdict_from_findings = true\n",
        1,
    )
    ruled.write_text(text, encoding="utf-8")
    # The judge failed D3 over the add-on itself; the one real control is in the source.
    over_product = check(
        False, "The add-on is not named.", ["Bonsai Add-on => none", f"The control => {copied}"]
    )
    invented = check(True, "All found.", ["Magic Wand tool => Magic Wand tool"])
    answers = [
        check(),
        check(),
        over_product,
        check(),
        check(),
        check(),
        check(),
        check(),
        invented,
        check(),
        check(),
        check(),
    ]
    judge(tmp_path, pack, fake_endpoint(answers), prompt=ruled)
    labels = read_jsonl(run_dir / "judge" / "judge_v9" / "labels.jsonl")
    assert labels[0]["tool_realism"] == 1
    assert "rule passes it" in labels[0]["reasons"]["tool_realism"]
    assert labels[1]["tool_realism"] == 0


def test_a_first_call_lists_the_stages_before_the_steps_are_seen(pack, tmp_path, fake_endpoint):
    _, sections = pack
    run_dir = make_gated_run(tmp_path, sections, per_category=1)
    staged = tmp_path / "judge_v9.toml"
    text = (
        SPLIT.read_text(encoding="utf-8")
        .replace(
            "[dimensions.answer_completeness]\ncontext = false",
            "[dimensions.answer_completeness]\ncontext = false\n"
            "prepare = 'Write the task stages first.'",
            1,
        )
        .replace(
            "The source for this dimension is the source section alone.", "Stages:\n${stages}", 1
        )
    )
    staged.write_text(text, encoding="utf-8")
    stages = check(findings=["Select the wall", "Add the door"])
    answers = [stages, *[check()] * 6] * 2
    endpoint = fake_endpoint(answers)
    judge(tmp_path, pack, endpoint, prompt=staged)
    assert len(read_jsonl(run_dir / "judge" / "judge_v9" / "labels.jsonl")) == 2
    sent = [request["messages"][-1]["content"] for request in endpoint.requests]
    assert len(sent) == 14
    # The first call sees the question but not the steps; the second gets its stages.
    assert "Question:" in sent[0] and "Steps:" not in sent[0]
    assert "Write the task stages first." in sent[0]
    assert "Steps:" in sent[1] and "Write the task stages first." not in sent[1]
    assert "- Select the wall\n- Add the door" in sent[1]


def test_a_claim_whose_source_words_carry_a_dropped_condition_fails(pack):
    from mp1.judge import DimensionCheck, DimensionPrompt, _confirm_quotes

    _, sections = pack
    section = sections[0]
    words = " ".join(section.text.split()[:4])
    part = DimensionPrompt(
        check="x",
        quotes="source",
        quote_marks=False,
        verdict_from_findings=True,
        fail_marks=["changed"],
    )
    supported = DimensionCheck(findings=[f"Answer: a claim => {words}"], reason="r", passed=False)
    assert _confirm_quotes(supported, part, section, {}).passed is True
    changed = DimensionCheck(
        findings=[f"Answer: a claim => {words}", f"Steps: a rule => changed: {words}"],
        reason="r",
        passed=True,
    )
    result = _confirm_quotes(changed, part, section, {})
    assert result.passed is False and "changed" in result.reason
    unsupported = DimensionCheck(findings=["Tips: a claim => none"], reason="r", passed=True)
    assert _confirm_quotes(unsupported, part, section, {}).passed is False


def test_stage_values_must_stand_in_the_step_that_covers_the_stage():
    from mp1.judge import findings_missing_values, stage_values

    assert stage_values("Set Height to 3.2 m and name it `RC 300x300`") == ["3.2", "RC 300x300"]
    assert stage_values("Sort *Name* Ascending") == ["Name"]
    steps = ["Select the walls and copy them to Level 1.", "Set the height to 3.2 m."]
    covered = "Copy the walls to Level 1 => step 1: copy them to Level 1"
    dropped = "Set the height to 3.2 m => step 1: copy them to Level 1"
    right_step = "Set the height to 3.2 m => step 2: Set the height to 3.2 m"
    missing = "Set the height to 3.2 m => no Step"
    assert findings_missing_values([covered, dropped, right_step, missing], steps) == [dropped]


def test_checks2_path_values_span_cited_steps_and_copies_cross_list_numbers():
    from mp1.judge import findings_missing_values, unconfirmed_findings

    steps = ["Locate the Schedule tools section in the row.", "Click the Generate Gantt button."]
    split = "Click *Schedule tools \u203a Generate Gantt* => step 1: Schedule tools step 2: Generate Gantt"
    one_step = "Click *Schedule tools \u203a Generate Gantt* => step 1: Locate the Schedule tools section"
    assert findings_missing_values([split, one_step], steps) == [one_step]

    source = "3. Select all the windows, for example with a search for `IfcWindow`.\n4. Highlight *Windows* and click **Assign Group**."
    across = "Step 4: assign the windows => Select all the windows, for example with a search for `IfcWindow`. Highlight *Windows* and click **Assign Group**."
    invented = "Step 5: save => Save the group to a file."
    assert unconfirmed_findings([across, invented], source, quote_marks=False) == [invented]
