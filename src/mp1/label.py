"""Step 3: human labels, collected by a command-line reviewer.

The reviewer walks through a fixed sample of the items that cleared the gate and
gives each one a pass or a fail on the six dimensions, reading the item beside the
source it was written from. Every finished item is saved at once, so a session can
stop anywhere and pick up later.
"""

from __future__ import annotations

import hashlib
import shutil
import textwrap
from collections.abc import Callable
from pathlib import Path

from .rubric import Rubric, unchanged_dimensions
from .runs import (
    append_jsonl,
    evidence_matches_run,
    read_json,
    read_jsonl,
    write_json,
    write_jsonl,
)
from .schemas import DIMENSIONS, LabelRecord, utc_now
from .sections import Category, Section

LABELS_FILE = "human_labels.jsonl"
SUPERSEDED_FILE = "human_labels_superseded.jsonl"
MANIFEST_FILE = "labeling.json"

_PASS = {"p", "pass", "1", "y", "yes"}
_FAIL = {"f", "fail", "0", "n", "no"}
_KEYS = "[p]ass  [f]ail   s section  c context  i item  b back  q quit"


class _Quit(Exception):
    """The reviewer stopped. Everything saved so far stays saved."""


def label_plan(
    retained: list[dict], categories: list[Category], per_category: int, seed: int
) -> list[str]:
    """Trace ids to label: per_category from each category, interleaved by category.

    Items are ranked by a hash of the seed and their trace id, so the sample does
    not depend on who is labeling, a larger sample starts with the smaller one, and
    stopping early still leaves the categories even.
    """

    def rank(trace_id: str) -> str:
        return hashlib.sha256(f"{seed}:{trace_id}".encode()).hexdigest()

    chosen = [
        sorted((r["trace_id"] for r in retained if r["category"] == category.id), key=rank)[
            :per_category
        ]
        for category in categories
    ]
    return [ids[index] for index in range(per_category) for ids in chosen if index < len(ids)]


def _wrap(text: str, width: int, indent: str = "  ") -> str:
    """Wrap each line of a text on its own, keeping its indentation and blank lines."""
    wrapped: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            wrapped.append("")
            continue
        lead = indent + line[: len(line) - len(line.lstrip())]
        wrapped.append(
            textwrap.fill(line.strip(), width=width, initial_indent=lead, subsequent_indent=lead)
        )
    return "\n".join(wrapped)


def _listing(entries: list[str], width: int, numbered: bool) -> str:
    lines = []
    for number, entry in enumerate(entries, start=1):
        marker = f"{number}. " if numbered else "- "
        lines.append(
            textwrap.fill(
                entry,
                width=width,
                initial_indent="  " + marker,
                subsequent_indent="  " + " " * len(marker),
            )
        )
    return "\n".join(lines)


def render_item(row: dict, section: Section, category_name: str, position: str, width: int) -> str:
    """One retained item as the reviewer reads it."""
    item = row["item"]
    rule = "=" * width
    return "\n".join(
        [
            "",
            rule,
            f"{position} | {row['trace_id']} | {category_name}",
            f"Source: {section.source} | {' > '.join(section.heading_path)}",
            f"Written for: {section.setup}",
            rule,
            "",
            "QUESTION",
            _wrap(item["question"], width),
            "",
            "PROBLEM",
            _wrap(item["equipment_problem"], width),
            "",
            "ANSWER",
            _wrap(item["answer"], width),
            "",
            "TOOLS",
            _listing(item["tools_required"], width, numbered=False),
            "",
            "STEPS",
            _listing(item["steps"], width, numbered=True),
            "",
            "SAFETY",
            _wrap(item["safety_info"], width),
            "",
            "TIPS",
            _listing(item["tips"], width, numbered=False),
        ]
    )


def _context_name(section: Section) -> str:
    """Curated book sections carry curation notes; docs-page sections carry page context."""
    return "curation notes" if section.aspect else "page context"


def render_section(section: Section, width: int) -> str:
    rule = "-" * width
    context_words = len(section.context.split())
    name = _context_name(section)
    note = (
        f"{name.capitalize()}: {context_words} words, part of the source for D2 to D6 (D1 uses "
        "the section alone). Type c at any prompt to read them again."
        if context_words
        else f"This section has no {name}."
    )
    return "\n".join(
        [
            "",
            rule,
            f"SOURCE SECTION ({section.words} words): {' > '.join(section.heading_path)}",
            rule,
            _wrap(section.text, width),
            "",
            note,
        ]
    )


def render_context(section: Section, width: int) -> str:
    rule = "-" * width
    name = _context_name(section)
    if not section.context:
        return f"\nThis section has no {name}."
    words = len(section.context.split())
    what = ("its starting state, the book's risks for it and the chapter's panel references"
            if section.aspect else "the rest of the page")
    heading = f"{name.upper()} ({words} words): {what}, source for D2 to D6"
    return "\n".join(["", rule, heading, rule, _wrap(section.context, width)])


def _label_one(
    row: dict,
    section: Section,
    rubric: Rubric,
    ask: Callable[[str], str],
    show: Callable[[str], None],
    item_text: str,
    width: int,
    earlier: dict | None = None,
    asked: list[str] | None = None,
) -> LabelRecord:
    """Ask the six questions for one item, or only those in asked, and return its record.

    With asked, the other dimensions keep the labels and reasons of earlier, the
    item's label under the rubric this one revises.
    """
    questions = [d for d in rubric.dimensions if asked is None or d.id in asked]
    carried = [d for d in rubric.dimensions if d not in questions]
    if carried and earlier is None:
        raise ValueError("only some dimensions can be asked when an earlier label exists")
    while True:
        labels: dict[str, int] = {d.id: earlier[d.id] for d in carried}
        reasons: dict[str, str] = (
            {d.id: earlier["reasons"][d.id] for d in carried if d.id in earlier.get("reasons", {})}
            if carried
            else {}
        )
        if carried:
            kept = ", ".join(f"{d.code} {'pass' if labels[d.id] else 'FAIL'}" for d in carried)
            show("")
            show(_wrap(f"Kept from {earlier.get('rubric_version')}: {kept}", width, indent=""))
        index = 0
        while index < len(questions):
            dimension = questions[index]
            show("")
            show(f"{dimension.code} {dimension.name}")
            show(_wrap(dimension.anchor, width))
            if dimension.id == "safety_specificity" and rubric.hazards:
                show(_wrap("Hazard list: " + "; ".join(rubric.hazards) + ".", width))
            show("  " + _KEYS)
            answer = ask("> ").strip().lower()
            if answer in _PASS:
                labels[dimension.id] = 1
                reasons.pop(dimension.id, None)
                index += 1
            elif answer in _FAIL:
                labels[dimension.id] = 0
                reason = ask("  why (optional, Enter to skip) > ").strip()
                if reason:
                    reasons[dimension.id] = reason
                else:
                    reasons.pop(dimension.id, None)
                index += 1
            elif answer == "s":
                show(render_section(section, width))
            elif answer == "c":
                show(render_context(section, width))
            elif answer == "i":
                show(item_text)
            elif answer == "b":
                index = max(0, index - 1)
            elif answer == "q":
                raise _Quit
            else:
                show("  Type p or f. The other keys are listed above.")

        verdict = " | ".join(
            f"{d.code} {'pass' if labels[d.id] else 'FAIL'}" for d in rubric.dimensions
        )
        overall = all(labels[name] == 1 for name in DIMENSIONS)
        show("")
        show(f"{verdict}  ->  overall {'pass' if overall else 'FAIL'}")
        confirm = ask("Enter to save, r to redo this item, q to stop without saving it > ")
        confirm = confirm.strip().lower()
        if confirm == "q":
            raise _Quit
        if confirm == "r":
            show(item_text)
            continue
        return LabelRecord(
            trace_id=row["trace_id"],
            labeler="human",
            overall_pass=overall,
            rubric_version=rubric.version,
            reasons=reasons,
            carried=[d.id for d in carried],
            carried_from=earlier.get("rubric_version") if carried else None,
            **labels,
        )


def label_status(run_dir: Path, plan: list[str]) -> dict[str, object]:
    """How far the labeling of a run has got, and the pass counts so far."""
    records = read_jsonl(run_dir / LABELS_FILE)
    labeled = {r["trace_id"] for r in records}
    return {
        "run_id": run_dir.name,
        "planned": len(plan),
        "labeled": len(records),
        "remaining": sum(trace_id not in labeled for trace_id in plan),
        "overall_pass": sum(bool(r["overall_pass"]) for r in records),
        "rubric_versions": sorted({str(r.get("rubric_version")) for r in records}),
        "passes_by_dimension": {name: sum(r[name] for r in records) for name in DIMENSIONS},
        "labels_file": str(run_dir / LABELS_FILE),
    }


def prepare_labeling(
    run_dir: Path,
    sections: list[Section],
    categories: list[Category],
    rubric: Rubric,
    rubric_sha256: str,
    per_category: int,
    seed: int,
    allow_failed_gate: bool = False,
    revision: tuple[Rubric, str] | None = None,
) -> tuple[list[dict], list[str]]:
    """Check that the run may be labeled and settle the sample.

    revision is the earlier rubric (and its file's SHA-256) that this rubric revises.
    Labels made under it may be brought up to this rubric, one dimension at a time.
    Returns the retained items and the trace ids to label, in order.
    """
    if not rubric.approved:
        raise ValueError(
            f"rubric {rubric.version} is not approved yet; set approved = true in the rubric "
            "file once its anchors are agreed"
        )
    retained_path = run_dir / "retained.jsonl"
    report_path = run_dir / "gate_report.json"
    if not retained_path.is_file() or not report_path.is_file():
        raise ValueError(f"run {run_dir.name} has not been through the gate; run `mp1 gate` first")
    if not read_json(report_path)["gate_pass"] and not allow_failed_gate:
        raise ValueError(
            f"run {run_dir.name} did not pass the gate; a batch that fails the gate is "
            "regenerated or topped up, not labeled"
        )
    evidence_matches_run(run_dir, sections)
    retained = read_jsonl(retained_path)

    manifest_path = run_dir / MANIFEST_FILE
    started = utc_now()
    revisions: list[dict] = []
    if manifest_path.is_file():
        previous = read_json(manifest_path)
        has_labels = bool(read_jsonl(run_dir / LABELS_FILE))
        revisions = list(previous.get("revisions", []))
        if has_labels and previous["rubric_sha256"] != rubric_sha256:
            if revision is None or revision[1] != previous["rubric_sha256"]:
                raise ValueError(
                    f"the rubric has changed since run {run_dir.name} was first labeled; labels "
                    "made under two rules cannot be mixed"
                )
            revisions.append(
                {"from": revision[0].version, "from_sha256": revision[1], "at": utc_now()}
            )
        if has_labels and previous["seed"] != seed:
            raise ValueError(f"run {run_dir.name} was first labeled with a different seed")
        if has_labels:
            per_category = max(per_category, int(previous["per_category"]))
            started = previous["started"]
    plan = label_plan(retained, categories, per_category, seed)
    write_json(
        manifest_path,
        {
            "run_id": run_dir.name,
            "step": "label",
            "rubric_version": rubric.version,
            "rubric_sha256": rubric_sha256,
            "seed": seed,
            "per_category": per_category,
            "plan": plan,
            "started": started,
            "revisions": revisions,
        },
    )
    return retained, plan


def run_labeling(
    run_dir: Path,
    sections: list[Section],
    categories: list[Category],
    rubric: Rubric,
    rubric_sha256: str,
    per_category: int,
    seed: int,
    ask: Callable[[str], str] | None = None,
    show: Callable[[str], None] | None = None,
    redo: str | None = None,
    allow_failed_gate: bool = False,
    width: int | None = None,
    only: list[str] | None = None,
    revision: tuple[Rubric, str] | None = None,
) -> dict[str, object]:
    """Label every planned item that has no label yet. Returns the status.

    ask and show are the reviewer's keyboard and screen; they default to input and
    print.
    """
    ask = ask or input
    show = show or print
    if only is not None:
        if revision is None:
            raise ValueError(
                "asking only some dimensions needs a rubric that revises an earlier one"
            )
        kept = unchanged_dimensions(rubric, revision[0])
        changed = sorted(d.id for d in rubric.dimensions if d.id not in kept)
        missing = [name for name in changed if name not in only]
        if missing:
            raise ValueError(
                f"{', '.join(missing)} changed in {rubric.version}; ask it as well, since an "
                f"earlier label cannot answer it"
            )
    retained, plan = prepare_labeling(
        run_dir,
        sections,
        categories,
        rubric,
        rubric_sha256,
        per_category,
        seed,
        allow_failed_gate,
        revision,
    )
    by_trace = {row["trace_id"]: row for row in retained}
    section_of = {s.id: s for s in sections}
    category_name = {c.id: c.name for c in categories}
    width = width or max(60, min(shutil.get_terminal_size((100, 30)).columns, 100))
    labels_path = run_dir / LABELS_FILE

    existing = {r["trace_id"]: r for r in read_jsonl(labels_path)}
    done = set(existing)
    if only is not None and redo is None:
        unlabeled = [trace_id for trace_id in plan if trace_id not in done]
        if unlabeled:
            raise ValueError(
                f"{len(unlabeled)} planned items have no label yet; label them in full first"
            )
        todo = [t for t in plan if existing[t].get("rubric_version") != rubric.version]
    elif redo is None:
        todo = [trace_id for trace_id in plan if trace_id not in done]
    elif redo in by_trace:
        todo = [redo]
    else:
        raise ValueError(
            f"{redo} is not among the items of run {run_dir.name} that passed the gate"
        )

    show(_wrap(rubric.evidence, width, indent=""))
    show(f"\n{len(todo)} to label now; {len(done)} already labeled in this run.")
    try:
        for number, trace_id in enumerate(todo, start=1):
            row = by_trace[trace_id]
            section = section_of[row["section_id"]]
            item_text = render_item(
                row, section, category_name[row["category"]], f"Item {number} of {len(todo)}", width
            )
            show(item_text)
            show(render_section(section, width))
            if section.context:
                # Five of the six dimensions are judged against the context as well as
                # the section, so it is on screen before the first question, unasked.
                show(render_context(section, width))
            record = _label_one(
                row,
                section,
                rubric,
                ask,
                show,
                item_text,
                width,
                earlier=existing.get(trace_id) if only is not None else None,
                asked=only,
            )
            if trace_id in done:
                # A relabel: the earlier label is kept on file, out of the way.
                records = read_jsonl(labels_path)
                for earlier in records:
                    if earlier["trace_id"] == trace_id:
                        append_jsonl(
                            run_dir / SUPERSEDED_FILE, {**earlier, "superseded_at": utc_now()}
                        )
                kept = [r for r in records if r["trace_id"] != trace_id]
                write_jsonl(labels_path, [*kept, record.model_dump()])
            else:
                append_jsonl(labels_path, record.model_dump())
            existing[trace_id] = record.model_dump()
            done.add(trace_id)
            show(f"Saved {trace_id}.")
    except (_Quit, EOFError, KeyboardInterrupt):
        show("\nStopped. Finished items are saved; run the command again to carry on.")
    return label_status(run_dir, plan)
