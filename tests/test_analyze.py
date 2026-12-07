import json
import struct
from pathlib import Path

import pytest
from conftest import DOOR_ITEM, SAVE_ITEM

from mp1.analyze import agreement, analyze, build_traces, compare, judge_versions, rates
from mp1.cli import main
from mp1.config import Config
from mp1.gate import load_gate_config, run_gate
from mp1.generate import run_generation
from mp1.label import LABELS_FILE
from mp1.runs import append_jsonl, read_json, read_jsonl
from mp1.schemas import DIMENSIONS, LabelRecord
from mp1.sections import write_pack

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "prompts" / "generator_v1.md"
GATE, GATE_SHA = load_gate_config(ROOT / "config" / "gate.toml")

# Label vectors in D1..D6 order for the four items of each test run.
HUMAN = [[1, 1, 1, 1, 0, 1], [1, 0, 1, 1, 0, 1], [1, 1, 1, 1, 1, 1], [0, 1, 1, 1, 0, 1]]
JUDGE_V1 = [[1, 1, 0, 1, 0, 1], [1, 1, 1, 1, 0, 1], [1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 0, 1]]
FIXED_JUDGE = [[1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 0], [1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1]]
ALL_PASS = [[1] * 6] * 4


def record(trace_id: str, labeler: str, values: list[int], **extra) -> dict:
    labels = dict(zip(DIMENSIONS, values))
    found = LabelRecord(
        trace_id=trace_id, labeler=labeler, overall_pass=all(values), **labels, **extra
    )
    return found.model_dump()


def make_run(tmp_path, pack, fake_endpoint, run_id: str) -> Path:
    """Generate and gate a four-item run: two modeling items, two files items."""
    categories, sections = pack
    config = Config(
        generator={"base_url": "http://fake.test/v1", "model": "fake-model", "temperature": 0.7},
        run={"per_category": 2, "runs_dir": tmp_path / "runs"},
    )
    items = [
        DOOR_ITEM,
        SAVE_ITEM,
        {**DOOR_ITEM, "question": "Which tool places a door on the wall I selected?"},
        {**SAVE_ITEM, "question": "Which shortcut saves the IFC project again later on?"},
    ]
    run_generation(config, categories, sections, PROMPT, run_id, fake_endpoint(items).llm())
    run_dir = tmp_path / "runs" / run_id
    gate = GATE.model_copy(update={"min_retained": 2})
    assert run_gate(run_dir, sections, categories, gate, GATE_SHA)["retained"] == 4
    return run_dir


def add_labels(run_dir: Path, human: list | None, judges: dict[str, list]) -> None:
    ids = [f"{run_dir.name}-{n:03d}" for n in range(4)]
    for trace_id, values in zip(ids, human or []):
        append_jsonl(run_dir / LABELS_FILE, record(trace_id, "human", values))
    for version, vectors in judges.items():
        folder = run_dir / "judge" / version
        folder.mkdir(parents=True)
        for trace_id, values in zip(ids, vectors):
            row = record(trace_id, "llm_judge", values, judge_prompt_version=version)
            append_jsonl(folder / "labels.jsonl", row)


@pytest.fixture
def two_runs(tmp_path, pack, fake_endpoint):
    base = make_run(tmp_path, pack, fake_endpoint, "base")
    add_labels(base, HUMAN, {"judge_v1": JUDGE_V1, "judge_v2": HUMAN, "judge_v10": HUMAN})
    fixed = make_run(tmp_path, pack, fake_endpoint, "fixed")
    add_labels(fixed, ALL_PASS, {"judge_v10": FIXED_JUDGE})
    return tmp_path / "runs", pack[0]


def test_rates_count_each_dimension_and_the_items_that_pass_all_six():
    labels = [record(f"t{n}", "human", values) for n, values in enumerate(HUMAN)]
    found = rates(labels)
    assert found["n"] == 4
    assert list(found["pass_rate_by_dimension"].values()) == [0.75, 0.75, 1.0, 1.0, 0.25, 1.0]
    assert found["overall_pass_rate"] == 0.25 and found["overall_failure_rate"] == 0.75
    empty = rates([])
    assert empty["n"] == 0 and empty["overall_pass_rate"] is None


def test_agreement_is_per_dimension_on_the_items_both_labeled():
    human = [record(f"t{n}", "human", values) for n, values in enumerate(HUMAN)]
    judge = [record(f"t{n}", "llm_judge", values) for n, values in enumerate(JUDGE_V1)]
    judge.append(record("t9", "llm_judge", [0] * 6))  # the human never saw this one
    found = agreement(human, judge)
    assert found["n"] == 4
    by_dimension = {name: d["agreement"] for name, d in found["by_dimension"].items()}
    assert list(by_dimension.values()) == [0.75, 0.75, 0.75, 1.0, 1.0, 1.0]
    assert found["min_agreement"] == 0.75 and found["worst_dimension"] == "answer_completeness"
    assert found["meets_target"] is False
    # Which way the judge is off, for each dimension.
    assert found["by_dimension"]["tool_realism"]["human_pass_judge_fail"] == 1  # too strict
    assert found["by_dimension"]["safety_specificity"]["human_fail_judge_pass"] == 1  # too lenient
    assert found["by_dimension"]["context_clarity"] == {
        "agreement": 1.0,
        "both_pass": 1,
        "both_fail": 3,
        "human_pass_judge_fail": 0,
        "human_fail_judge_pass": 0,
    }
    same = agreement(human, human)
    assert same["min_agreement"] == 1.0 and same["meets_target"] is True
    nothing = agreement(human, [])
    assert nothing["n"] == 0 and nothing["min_agreement"] is None and not nothing["meets_target"]


def test_analysis_writes_traces_metrics_and_the_comparison(two_runs, tmp_path):
    runs_dir, categories = two_runs
    result = analyze(runs_dir, categories, "base", "fixed", out_dir=tmp_path / "analysis")

    # Judge versions sort by number, and the newest one is trusted by default.
    assert judge_versions(runs_dir / "base") == ["judge_v1", "judge_v2", "judge_v10"]
    comparison = result["comparison"]
    assert comparison["judge"] == "judge_v10"
    assert read_json(tmp_path / "analysis" / "comparison.json") == comparison

    metrics = read_json(runs_dir / "base" / "metrics.json")
    assert metrics["prompt_version"] == "generator_v1" and metrics["gate"]["retained"] == 4
    assert metrics["gate"]["schema_valid_first_attempt_rate"] == 1.0
    assert set(metrics["labelers"]) == {"human", "judge_v1", "judge_v2", "judge_v10"}
    human = metrics["labelers"]["human"]
    assert human["overall_pass_rate"] == 0.25
    # Segments: modeling holds items 0 and 2, files holds items 1 and 3.
    assert human["by_category"]["modeling"]["pass_rate_by_dimension"]["context_clarity"] == 0.5
    assert human["by_category"]["files"]["pass_rate_by_dimension"]["context_clarity"] == 0.0
    assert human["by_category"]["files"]["n"] == 2 and human["by_source"]["test-docs"]["n"] == 4
    first, last = metrics["agreement"]["judge_v1"], metrics["agreement"]["judge_v10"]
    assert first["min_agreement"] == 0.75 and not first["meets_target"]
    assert last["min_agreement"] == 1.0 and last["meets_target"]
    assert first["by_category"]["modeling"]["by_dimension"]["tool_realism"]["agreement"] == 0.5
    distribution = metrics["category_distribution"]
    assert distribution["generated"] == {"modeling": 2, "files": 2}
    assert distribution["benchmark_share"] == 0.2 and distribution["benchmark_count"] == 0.8

    traces = read_jsonl(runs_dir / "base" / "traces.jsonl")
    assert [t["trace_id"] for t in traces] == [f"base-{n:03d}" for n in range(4)]
    trace = traces[0]
    assert trace["generation"]["prompt_version"] == "generator_v1"
    assert trace["generation"]["attempts"] == 1 and trace["generation"]["first_attempt_valid"]
    assert trace["gate"] == {
        "failed": [],
        "duplicate_of": None,
        "retained": True,
        "drop_reason": None,
    }
    assert trace["human_label"]["context_clarity"] == 0 and trace["category"] == "modeling"
    assert set(trace["judge_labels"]) == {"judge_v1", "judge_v2", "judge_v10"}
    assert trace["judge_labels"]["judge_v1"]["tool_realism"] == 0
    assert trace["item"]["question"] == DOOR_ITEM["question"]
    assert build_traces(runs_dir / "base") == traces

    # The calibration work list: one row per dimension where a judge prompt and the human differ.
    rows = read_jsonl(runs_dir / "base" / "disagreements.jsonl")
    assert [(r["judge_prompt_version"], r["trace_id"], r["dimension"]) for r in rows] == [
        ("judge_v1", "base-000", "tool_realism"),
        ("judge_v1", "base-001", "safety_specificity"),
        ("judge_v1", "base-003", "answer_completeness"),
    ]
    assert rows[0]["human"] == 1 and rows[0]["judge"] == 0 and rows[0]["category"] == "modeling"
    assert rows[0]["section_id"] == "guides/door#adding-a-door" and rows[0]["judge_reason"] == ""


def test_comparison_reports_the_drop_in_failures_and_every_threshold(two_runs, tmp_path):
    runs_dir, categories = two_runs
    comparison = analyze(runs_dir, categories, "base", "fixed", out_dir=tmp_path / "a")[
        "comparison"
    ]
    # Judge: 3 of 4 fail before, 1 of 4 after. Human: 3 of 4 before, none after.
    assert comparison["baseline"]["judge"]["overall_failure_rate"] == 0.75
    assert comparison["corrected"]["judge"]["overall_failure_rate"] == 0.25
    assert comparison["improvement"] == {"judge": 0.6667, "human": 1.0}
    checks = {check["check"]: check for check in comparison["checks"]}
    assert checks["Baseline: overall failure rate (judge)"]["pass"] is True
    assert checks["Failure rate reduction, baseline to corrected (judge)"]["pass"] is False
    assert checks["Failure rate reduction, baseline to corrected (human)"]["pass"] is True
    assert checks["Corrected: overall pass rate (judge)"]["value"] == 0.75
    assert checks["Corrected: tip_usefulness pass rate (judge)"]["pass"] is False
    assert checks["Corrected: tool_realism pass rate (judge)"]["pass"] is True
    assert checks["Baseline: lowest human/judge agreement on a dimension"]["pass"] is True
    assert checks["Baseline: human labels"] == {
        "check": "Baseline: human labels",
        "value": 4,
        "target": ">= 20",
        "pass": False,
    }
    assert checks["Corrected: items generated"]["pass"] is False  # four items, not fifty
    assert comparison["all_checks_pass"] is False and comparison["open_checks"] == 0

    # Trusting the first judge prompt instead changes the agreement check.
    first = analyze(runs_dir, categories, "base", judge="judge_v1", out_dir=tmp_path / "b")
    checks = {check["check"]: check for check in first["comparison"]["checks"]}
    assert checks["Baseline: lowest human/judge agreement on a dimension"]["value"] == 0.75
    assert checks["Baseline: lowest human/judge agreement on a dimension"]["pass"] is False


def test_checks_stay_open_until_their_inputs_exist(tmp_path, pack, fake_endpoint):
    categories, _ = pack
    make_run(tmp_path, pack, fake_endpoint, "base")  # gated, no labels of any kind
    result = analyze(tmp_path / "runs", categories, "base", out_dir=tmp_path / "analysis")
    comparison = result["comparison"]
    assert comparison["judge"] is None and comparison["corrected"] is None
    assert comparison["improvement"] == {"judge": None, "human": None}
    checks = {check["check"]: check["pass"] for check in comparison["checks"]}
    assert checks["Baseline: schema-valid on the first attempt"] is True
    assert checks["Baseline: human labels"] is False
    assert checks["Baseline: overall failure rate (judge)"] is None
    assert checks["Corrected: overall pass rate (judge)"] is None
    assert comparison["open_checks"] == 11 and comparison["all_checks_pass"] is False
    assert result["metrics"]["base"]["labelers"] == {}

    with pytest.raises(ValueError, match="no labels from judge prompt judge_v3"):
        analyze(tmp_path / "runs", categories, "base", judge="judge_v3", out_dir=tmp_path / "x")
    (tmp_path / "runs" / "raw").mkdir()
    with pytest.raises(ValueError, match="has not been through the gate"):
        analyze(tmp_path / "runs", categories, "raw", out_dir=tmp_path / "x")


def test_a_calibration_pass_does_not_stand_in_for_the_whole_run(tmp_path, pack, fake_endpoint):
    categories, _ = pack
    base = make_run(tmp_path, pack, fake_endpoint, "base")
    # judge_v1 labeled all four items; judge_v2 only the two the reviewer labeled.
    add_labels(base, HUMAN[:2], {"judge_v1": JUDGE_V1, "judge_v2": HUMAN[:2]})
    result = analyze(tmp_path / "runs", categories, "base", out_dir=tmp_path / "a")
    comparison = result["comparison"]
    assert comparison["judge"] == "judge_v1"  # the newest prompt that covers the run
    whole = {"labeled": 4, "retained": 4, "complete": True}
    assert comparison["judge_coverage"] == {"baseline": whole, "corrected": None}
    assert result["metrics"]["base"]["judge_coverage"]["judge_v2"] == {
        "labeled": 2,
        "retained": 4,
        "complete": False,
    }
    checks = {check["check"]: check for check in comparison["checks"]}
    assert checks["Baseline: overall failure rate (judge)"]["value"] == 0.75
    assert checks["Baseline: lowest human/judge agreement on a dimension"]["value"] == 0.5

    # Asked to trust the calibration pass: agreement is reported, pass rates stay open.
    result = analyze(
        tmp_path / "runs", categories, "base", judge="judge_v2", out_dir=tmp_path / "b"
    )
    partial = result["comparison"]
    assert partial["baseline"]["judge"] is None and partial["baseline"]["human"]["n"] == 2
    assert partial["judge_coverage"]["baseline"]["complete"] is False
    checks = {check["check"]: check for check in partial["checks"]}
    assert checks["Baseline: overall failure rate (judge)"]["pass"] is None
    assert checks["Baseline: lowest human/judge agreement on a dimension"]["value"] == 1.0
    assert checks["Baseline: lowest human/judge agreement on a dimension"]["pass"] is True

    pytest.importorskip("matplotlib")
    from mp1.charts import draw_charts

    drawn = draw_charts(result, tmp_path / "visualizations")
    assert drawn["skipped"] == ["pass_rate_by_dimension.png", "segment_heatmap.png"]

    # No prompt covers the run yet: the newest is named, and its pass rates stay open.
    early = make_run(tmp_path, pack, fake_endpoint, "early")
    add_labels(early, None, {"judge_v1": JUDGE_V1[:3]})
    comparison = analyze(tmp_path / "runs", categories, "early", out_dir=tmp_path / "c")[
        "comparison"
    ]
    assert comparison["judge"] == "judge_v1" and comparison["baseline"]["judge"] is None
    assert comparison["judge_coverage"]["baseline"]["labeled"] == 3


def side(run_id: str, failure: float, per_dimension: float, count: int = 60) -> dict:
    found = {
        "n": count,
        "pass_rate_by_dimension": dict.fromkeys(DIMENSIONS, per_dimension),
        "overall_pass_rate": round(1 - failure, 4),
        "overall_failure_rate": failure,
    }
    agreed = {"n": 25, "min_agreement": 0.84, "meets_target": True}
    gate = {"schema_valid_first_attempt_rate": 1.0, "generated": 80, "gate_pass": True}
    return {
        "run_id": run_id,
        "prompt_version": "generator",
        "gate": gate,
        "labelers": {"judge_v2": found, "human": {**found, "n": 25}},
        "agreement": {"judge_v2": agreed},
        "judge_coverage": {"judge_v2": {"labeled": count, "retained": count, "complete": True}},
    }


def test_all_checks_pass_when_every_threshold_of_the_brief_is_met():
    passing = compare(side("base", 0.9, 0.6), side("fixed", 0.1, 0.97), "judge_v2")
    assert passing["improvement"]["judge"] == 0.8889
    assert passing["all_checks_pass"] is True and passing["open_checks"] == 0
    # A drop from 90% to 20% is 78%: short of the 80% the brief asks for.
    short = compare(side("base", 0.9, 0.6), side("fixed", 0.2, 0.97), "judge_v2")
    assert short["improvement"]["judge"] == 0.7778 and short["all_checks_pass"] is False
    # A baseline that hardly fails cannot show the pipeline detects problems.
    clean = compare(side("base", 0.1, 0.97), side("fixed", 0.0, 1.0), "judge_v2")
    checks = {check["check"]: check["pass"] for check in clean["checks"]}
    assert checks["Baseline: overall failure rate (judge)"] is False


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def test_charts_are_drawn_when_their_data_exists(two_runs, tmp_path, pack, fake_endpoint):
    pytest.importorskip("matplotlib")
    from mp1.charts import draw_charts

    runs_dir, categories = two_runs
    result = analyze(runs_dir, categories, "base", "fixed", out_dir=tmp_path / "analysis")
    drawn = draw_charts(result, tmp_path / "visualizations")
    assert drawn["skipped"] == [] and len(drawn["written"]) == 5
    for name in drawn["written"]:
        width, height = png_size(tmp_path / "visualizations" / name)
        assert width == 2000 and height >= 700

    # A run with no labels yet still gets its category chart; the rest wait.
    make_run(tmp_path, pack, fake_endpoint, "bare")
    bare = analyze(runs_dir, categories, "bare", out_dir=tmp_path / "analysis-bare")
    drawn = draw_charts(bare, tmp_path / "visualizations-bare")
    assert drawn["written"] == ["category_distribution.png"] and len(drawn["skipped"]) == 4
    assert sorted(p.name for p in (tmp_path / "visualizations-bare").iterdir()) == drawn["written"]


def test_cli_prints_the_checks_and_writes_the_charts(two_runs, tmp_path, pack, capsys):
    pytest.importorskip("matplotlib")
    runs_dir, _ = two_runs
    _, sections = pack
    write_pack(sections, tmp_path / "sections.jsonl")
    config = tmp_path / "config.toml"
    config.write_text(
        '[generator]\nbase_url = "http://fake.test/v1"\nmodel = "fake-model"\n'
        "temperature = 0.7\n\n[run]\n"
        f'categories_path = "{(tmp_path / "categories.toml").as_posix()}"\n'
        f'sections_paths = ["{(tmp_path / "sections.jsonl").as_posix()}"]\n'
        f'runs_dir = "{runs_dir.as_posix()}"\n',
        encoding="utf-8",
    )
    out, charts = tmp_path / "analysis", tmp_path / "visualizations"
    arguments = ["analyze", "--config", str(config), "--baseline", "base", "--corrected", "fixed"]
    assert main([*arguments, "--out", str(out), "--charts", str(charts)]) == 0
    printed = capsys.readouterr().out
    assert "pass  Baseline: overall failure rate (judge): 0.75 (target >= 15%)" in printed
    assert "FAIL  Failure rate reduction, baseline to corrected (judge): 0.6667" in printed
    assert "judge prompt: judge_v10" in printed and "segment_heatmap.png" in printed
    assert json.loads((out / "comparison.json").read_text(encoding="utf-8"))["judge"] == "judge_v10"
    assert len(list(charts.glob("*.png"))) == 5
    assert "has labeled" not in printed  # judge_v10 covers both runs
    # Agreement for every judge prompt version, so a calibration round reads at a glance.
    assert "base: share of items where the judge gives the reviewer's label" in printed
    assert (
        "  judge_v1          4   75%   75%   75%  100%  100%  100%  "
        "75% answer_completeness, below the 80% target"
    ) in printed
    assert (
        "  judge_v10         4  100%  100%  100%  100%  100%  100%  100%, meets the 80% target"
    ) in printed

    # A judge prompt that has labeled part of a run is named, with what it has covered.
    folder = runs_dir / "base" / "judge" / "judge_v11"
    folder.mkdir()
    append_jsonl(folder / "labels.jsonl", record("base-000", "llm_judge", HUMAN[0]))
    assert main([*arguments, "--judge", "judge_v11", "--out", str(out), "--no-charts"]) == 0
    printed = capsys.readouterr().out
    assert "judge_v11 has labeled 1 of 4 gated items of the baseline run" in printed
    assert "open  Baseline: overall failure rate (judge): - (target >= 15%)" in printed
    with pytest.raises(SystemExit, match="cannot analyze: run nope has not been through"):
        main(["analyze", "--config", str(config), "--baseline", "nope", "--out", str(out)])
