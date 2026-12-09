"""Step 5: metrics, per-item traces and the before/after comparison.

Everything here is computed from the files the earlier steps wrote: the generation
log, the gate records, the human labels and one folder of judge labels per judge
prompt version. Nothing calls a model, so the analysis can be rerun at any time.
"""

from __future__ import annotations

import re
from pathlib import Path

from .label import LABELS_FILE
from .runs import read_json, read_jsonl, write_json, write_jsonl
from .schemas import DIMENSIONS, utc_now
from .sections import Category, Section

# The course brief's thresholds.
TARGETS: dict[str, object] = {
    "schema_validity_min": 0.95,
    "baseline_failure_min": 0.15,
    "improvement_min": 0.80,
    "overall_pass_min": 0.80,
    "agreement_min": 0.80,
    "dimension_pass_min": {
        "answer_completeness": 0.85,
        "safety_specificity": 0.90,
        "tool_realism": 0.95,
        "scope_appropriateness": 0.95,
        "context_clarity": 0.90,
        "tip_usefulness": 0.85,
    },
    "min_items": 50,
    "min_human_labels": 20,
    "benchmark_category_share": 0.20,
}


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def _natural(name: str) -> list[object]:
    """Sort key that puts judge_v10 after judge_v9."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", name)]


def rates(labels: list[dict]) -> dict[str, object]:
    """Pass rate for each dimension and overall, for one set of label records."""
    count = len(labels)
    passed = sum(bool(label["overall_pass"]) for label in labels)
    return {
        "n": count,
        "pass_rate_by_dimension": {
            name: _rate(sum(label[name] for label in labels), count) for name in DIMENSIONS
        },
        "overall_pass_rate": _rate(passed, count),
        "overall_failure_rate": _rate(count - passed, count),
    }


def segment_rates(
    labels: list[dict], segment_of: dict[str, str], order: list[str]
) -> dict[str, dict[str, object]]:
    """rates() for each segment, in the given order; a segment with no labels is left out."""
    grouped: dict[str, list[dict]] = {}
    for label in labels:
        grouped.setdefault(segment_of[label["trace_id"]], []).append(label)
    return {segment: rates(grouped[segment]) for segment in order if segment in grouped}


def agreement(human: list[dict], judge: list[dict]) -> dict[str, object]:
    """How often the judge gives the human's label, on the items both have labeled."""
    by_trace = {label["trace_id"]: label for label in judge}
    pairs = [(h, by_trace[h["trace_id"]]) for h in human if h["trace_id"] in by_trace]
    count = len(pairs)
    by_dimension: dict[str, dict[str, object]] = {}
    for name in DIMENSIONS:
        cells = {
            "both_pass": sum(h[name] == 1 and j[name] == 1 for h, j in pairs),
            "both_fail": sum(h[name] == 0 and j[name] == 0 for h, j in pairs),
            "human_pass_judge_fail": sum(h[name] == 1 and j[name] == 0 for h, j in pairs),
            "human_fail_judge_pass": sum(h[name] == 0 and j[name] == 1 for h, j in pairs),
        }
        by_dimension[name] = {
            "agreement": _rate(cells["both_pass"] + cells["both_fail"], count),
            **cells,
        }
    measured = {name: d["agreement"] for name, d in by_dimension.items() if count}
    worst = min(measured, key=lambda name: measured[name]) if measured else None
    return {
        "n": count,
        "by_dimension": by_dimension,
        "overall_label_agreement": _rate(
            sum(bool(h["overall_pass"]) == bool(j["overall_pass"]) for h, j in pairs), count
        ),
        "min_agreement": measured[worst] if worst else None,
        "worst_dimension": worst,
        "meets_target": bool(worst) and measured[worst] >= TARGETS["agreement_min"],
    }


def judge_versions(run_dir: Path) -> list[str]:
    """Judge prompt versions that have labels for this run, oldest first."""
    root = run_dir / "judge"
    if not root.is_dir():
        return []
    found = [p.name for p in root.iterdir() if (p / "labels.jsonl").is_file()]
    return sorted(found, key=_natural)


def disagreements(run_dir: Path) -> list[dict]:
    """Every dimension on which a judge prompt version and the human reviewer differ.

    This is the working list for judge calibration: each row names the item, the two
    labels and the reason each side gave.
    """
    human = read_jsonl(run_dir / LABELS_FILE)
    category_of = {row["trace_id"]: row for row in read_jsonl(run_dir / "retained.jsonl")}
    rows = []
    for version in judge_versions(run_dir):
        judged = {
            row["trace_id"]: row for row in read_jsonl(run_dir / "judge" / version / "labels.jsonl")
        }
        for label in human:
            other = judged.get(label["trace_id"])
            if other is None:
                continue
            for name in DIMENSIONS:
                if label[name] == other[name]:
                    continue
                item = category_of[label["trace_id"]]
                rows.append(
                    {
                        "judge_prompt_version": version,
                        "trace_id": label["trace_id"],
                        "category": item["category"],
                        "section_id": item["section_id"],
                        "dimension": name,
                        "human": label[name],
                        "judge": other[name],
                        "human_reason": label.get("reasons", {}).get(name, ""),
                        "judge_reason": other.get("reasons", {}).get(name, ""),
                    }
                )
    return rows


def build_traces(run_dir: Path) -> list[dict]:
    """One record per generation slot with everything Steps 1 to 4 recorded about it."""
    gate = {row["trace_id"]: row for row in read_jsonl(run_dir / "gate.jsonl")}
    human = {row["trace_id"]: row for row in read_jsonl(run_dir / LABELS_FILE)}
    judges = {
        version: {
            row["trace_id"]: row for row in read_jsonl(run_dir / "judge" / version / "labels.jsonl")
        }
        for version in judge_versions(run_dir)
    }
    traces = []
    for record in sorted(read_jsonl(run_dir / "generation.jsonl"), key=lambda r: r["slot"]):
        trace_id = record["trace_id"]
        gated = gate.get(trace_id)
        traces.append(
            {
                "trace_id": trace_id,
                "run_id": record["run_id"],
                "slot": record["slot"],
                "category": record["category"],
                "section_id": record["section_id"],
                "source": record.get("source", ""),
                "generation": {
                    "prompt_version": record["prompt_version"],
                    "prompt_sha256": record["prompt_sha256"],
                    "model": record["model"],
                    "temperature": record["temperature"],
                    "timestamp": record["timestamp"],
                    "attempts": len(record["attempts"]),
                    "first_attempt_valid": record["first_attempt_valid"],
                    "valid": record["valid"],
                    "latency_seconds": record["latency_seconds"],
                },
                "gate": None
                if gated is None
                else {
                    "failed": gated["failed"],
                    "duplicate_of": gated["duplicate_of"],
                    "retained": gated["retained"],
                    "drop_reason": gated["drop_reason"],
                },
                "human_label": human.get(trace_id),
                "judge_labels": {
                    version: labels[trace_id]
                    for version, labels in judges.items()
                    if trace_id in labels
                },
                "item": record["item"],
            }
        )
    return traces


TAXONOMY_SEGMENTS = ("aspect", "content_type", "difficulty", "subject_branch")


def taxonomy_segments(retained: list[dict], sections: list[Section] | None) -> dict[str, dict]:
    """trace_id -> segment, for each taxonomy segment, from the sections' labels.

    Empty when the sections carry no taxonomy labels (the first run's docs pack). A
    passage's subject branch is that of its first subject.
    """
    if not sections:
        return {}
    by_id = {s.id: s for s in sections}
    found: dict[str, dict] = {name: {} for name in TAXONOMY_SEGMENTS}
    for row in retained:
        section = by_id.get(row.get("section_id", ""))
        if section is None or not section.aspect:
            return {}
        branch = section.subjects[0].split(".")[1] if section.subjects else ""
        values = (section.aspect, section.content_type, section.difficulty, branch)
        for name, value in zip(TAXONOMY_SEGMENTS, values):
            found[name][row["trace_id"]] = value
    return found


def run_metrics(
    run_dir: Path, categories: list[Category], sections: list[Section] | None = None
) -> dict[str, object]:
    """Segment-level metrics for one run: pass rates per labeler and human/judge agreement."""
    manifest = read_json(run_dir / "run.json")
    report = read_json(run_dir / "gate_report.json")
    retained = read_jsonl(run_dir / "retained.jsonl")
    category_of = {row["trace_id"]: row["category"] for row in retained}
    source_of = {row["trace_id"]: row.get("source", "") for row in retained}
    category_ids = [c.id for c in categories]
    sources = sorted(set(source_of.values()))
    human = read_jsonl(run_dir / LABELS_FILE)
    segments = taxonomy_segments(retained, sections)

    def describe(labels: list[dict]) -> dict[str, object]:
        described = {
            **rates(labels),
            "by_category": segment_rates(labels, category_of, category_ids),
            "by_source": segment_rates(labels, source_of, sources),
        }
        for name, segment_of in segments.items():
            order = sorted(set(segment_of.values()))
            described[f"by_{name}"] = segment_rates(labels, segment_of, order)
        return described

    labelers: dict[str, object] = {}
    agreements: dict[str, object] = {}
    coverage: dict[str, object] = {}
    if human:
        labelers["human"] = describe(human)
    for version in judge_versions(run_dir):
        judged = read_jsonl(run_dir / "judge" / version / "labels.jsonl")
        labelers[version] = describe(judged)
        judged_ids = {row["trace_id"] for row in judged}
        coverage[version] = {
            "labeled": len(judged_ids & set(category_of)),
            "retained": len(retained),
            "complete": set(category_of) <= judged_ids,
        }
        if human:
            by_category = {}
            for category in category_ids:
                mine = [h for h in human if category_of[h["trace_id"]] == category]
                if mine:
                    by_category[category] = agreement(mine, judged)
            agreements[version] = {**agreement(human, judged), "by_category": by_category}

    generated = report["category_counts"]["generated"]
    return {
        "run_id": run_dir.name,
        "prompt_version": manifest.get("prompt_version"),
        "model": manifest.get("model"),
        "computed": utc_now(),
        "gate": {
            key: report[key]
            for key in (
                "gate_version",
                "generated",
                "schema_valid_first_attempt_rate",
                "schema_valid_after_retries_rate",
                "item_check_pass_rate",
                "dropped_by_check",
                "dropped_by_dimension",
                "duplicates_removed",
                "balance_trimmed",
                "retained",
                "gate_pass_rate",
                "gate_pass",
            )
        },
        "category_distribution": {
            "generated": generated,
            "retained": report["category_counts"]["retained"],
            "generated_share": report["category_shares"]["generated"],
            "retained_share": report["category_shares"]["retained"],
            "benchmark_share": TARGETS["benchmark_category_share"],
            "benchmark_count": round(
                sum(generated.values()) * float(TARGETS["benchmark_category_share"]), 2
            ),
        },
        "category_names": {c.id: c.name for c in categories},
        "labelers": labelers,
        "agreement": agreements,
        "judge_versions": judge_versions(run_dir),
        "judge_coverage": coverage,
    }


def _check(name: str, value: float | None, target: str, passed: bool | None) -> dict:
    return {"check": name, "value": value, "target": target, "pass": passed}


def _at_least(value: float | None, floor: float) -> bool | None:
    return None if value is None else value >= floor


def compare(
    baseline: dict[str, object], corrected: dict[str, object] | None, judge: str | None
) -> dict[str, object]:
    """The before/after comparison and every threshold of the brief, met or not.

    A check whose inputs do not exist yet has "pass": null rather than false. That
    includes the judge's pass rates while the judge prompt has labeled only part of a
    run's gated items, as it has after a calibration pass: a rate over the part is not
    the run's rate. Agreement needs only the items the reviewer labeled, so it is
    reported either way.
    """

    def labeler_rates(metrics: dict | None, labeler: str | None) -> dict | None:
        return None if metrics is None or labeler is None else metrics["labelers"].get(labeler)

    def coverage(metrics: dict | None) -> dict | None:
        return None if metrics is None or judge is None else metrics["judge_coverage"].get(judge)

    def judge_rates(metrics: dict | None) -> dict | None:
        covered = coverage(metrics)
        return labeler_rates(metrics, judge) if covered and covered["complete"] else None

    def improvement(before: dict | None, after: dict | None) -> float | None:
        if not before or not after or not before["overall_failure_rate"]:
            return None
        drop = before["overall_failure_rate"] - after["overall_failure_rate"]
        return round(drop / before["overall_failure_rate"], 4)

    base_judge, base_human = judge_rates(baseline), labeler_rates(baseline, "human")
    new_judge, new_human = judge_rates(corrected), labeler_rates(corrected, "human")
    gain = {
        "judge": improvement(base_judge, new_judge),
        "human": improvement(base_human, new_human),
    }

    def value(found: dict | None, key: str) -> float | None:
        return None if found is None else found[key]

    checks = []
    for label, metrics in (("Baseline", baseline), ("Corrected", corrected)):
        if metrics is None:
            continue
        gate = metrics["gate"]
        validity = gate["schema_valid_first_attempt_rate"]
        human = labeler_rates(metrics, "human")
        agreed = metrics["agreement"].get(judge) if judge else None
        checks += [
            _check(
                f"{label}: schema-valid on the first attempt",
                validity,
                ">= 95%",
                validity >= TARGETS["schema_validity_min"],
            ),
            _check(
                f"{label}: items generated",
                gate["generated"],
                ">= 50",
                gate["generated"] >= TARGETS["min_items"],
            ),
            _check(f"{label}: gate passed", int(gate["gate_pass"]), "passed", gate["gate_pass"]),
            _check(
                f"{label}: human labels",
                human["n"] if human else 0,
                ">= 20",
                (human["n"] if human else 0) >= TARGETS["min_human_labels"],
            ),
            _check(
                f"{label}: lowest human/judge agreement on a dimension",
                agreed["min_agreement"] if agreed else None,
                ">= 80% on every dimension",
                agreed["meets_target"] if agreed and agreed["n"] else None,
            ),
        ]
    baseline_failure = value(base_judge, "overall_failure_rate")
    corrected_pass = value(new_judge, "overall_pass_rate")
    checks += [
        _check(
            "Baseline: overall failure rate (judge)",
            baseline_failure,
            ">= 15%",
            _at_least(baseline_failure, float(TARGETS["baseline_failure_min"])),
        ),
        _check(
            "Failure rate reduction, baseline to corrected (judge)",
            gain["judge"],
            ">= 80%",
            _at_least(gain["judge"], float(TARGETS["improvement_min"])),
        ),
        _check(
            "Failure rate reduction, baseline to corrected (human)",
            gain["human"],
            "a measurable drop",
            None if gain["human"] is None else gain["human"] > 0,
        ),
        _check(
            "Corrected: overall pass rate (judge)",
            corrected_pass,
            ">= 80%",
            _at_least(corrected_pass, float(TARGETS["overall_pass_min"])),
        ),
    ]
    for name, floor in TARGETS["dimension_pass_min"].items():
        found = None if new_judge is None else new_judge["pass_rate_by_dimension"][name]
        checks.append(
            _check(
                f"Corrected: {name} pass rate (judge)",
                found,
                f">= {floor:.0%}",
                _at_least(found, floor),
            )
        )
    return {
        "computed": utc_now(),
        "judge": judge,
        "judge_coverage": {
            "baseline": coverage(baseline),
            "corrected": coverage(corrected),
        },
        "baseline": {
            "run_id": baseline["run_id"],
            "prompt_version": baseline["prompt_version"],
            "judge": base_judge,
            "human": base_human,
        },
        "corrected": None
        if corrected is None
        else {
            "run_id": corrected["run_id"],
            "prompt_version": corrected["prompt_version"],
            "judge": new_judge,
            "human": new_human,
        },
        "improvement": gain,
        "checks": checks,
        "all_checks_pass": all(check["pass"] is True for check in checks),
        "open_checks": sum(check["pass"] is None for check in checks),
    }


def by_prompt_version(metrics: dict[str, dict], judge: str | None) -> dict[str, dict]:
    """Pass rates by generator prompt version across the runs analysed (the prompt-variant
    segment): the reviewer's and the trusted judge's rates for each version."""
    table: dict[str, dict] = {}
    for run_id, found in metrics.items():
        version = found.get("prompt_version") or run_id
        row = table.setdefault(version, {"runs": []})
        row["runs"].append(run_id)
        for labeler in ("human", judge):
            if labeler and labeler in found["labelers"]:
                rates_found = found["labelers"][labeler]
                row[labeler] = {k: v for k, v in rates_found.items() if not k.startswith("by_")}
    return table


def analyze(
    runs_dir: Path,
    categories: list[Category],
    baseline_id: str,
    corrected_id: str | None = None,
    judge: str | None = None,
    out_dir: Path = Path("analysis"),
    sections: list[Section] | None = None,
) -> dict[str, object]:
    """Write traces and metrics for each run and the comparison between them.

    judge names the judge prompt version to trust for pass rates. It defaults to the
    newest version that has labeled every gated item of the baseline run, so that a
    calibration pass over the reviewer's sample does not take over the run's figures;
    when no version has done that yet, it is the newest version of all.
    """
    metrics: dict[str, dict[str, object]] = {}
    for run_id in filter(None, (baseline_id, corrected_id)):
        run_dir = runs_dir / run_id
        if not (run_dir / "gate_report.json").is_file():
            raise ValueError(f"run {run_id} has not been through the gate; run `mp1 gate` first")
        write_jsonl(run_dir / "traces.jsonl", build_traces(run_dir))
        write_jsonl(run_dir / "disagreements.jsonl", disagreements(run_dir))
        metrics[run_id] = run_metrics(run_dir, categories, sections)
        write_json(run_dir / "metrics.json", metrics[run_id])
    versions = metrics[baseline_id]["judge_versions"]
    if judge is not None and judge not in versions:
        raise ValueError(f"run {baseline_id} has no labels from judge prompt {judge}")
    if judge is None and versions:
        covered = metrics[baseline_id]["judge_coverage"]
        judge = ([v for v in versions if covered[v]["complete"]] or versions)[-1]
    comparison = compare(metrics[baseline_id], metrics.get(corrected_id or ""), judge)
    comparison["by_prompt_version"] = by_prompt_version(metrics, judge)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "comparison.json", comparison)
    return {"metrics": metrics, "comparison": comparison}
