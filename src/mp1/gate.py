"""Step 2: the first-pass gate.

Per item: the schema, then cheap rule checks on each of the six dimensions; an item
that fails any of them is dropped. Per batch: near-duplicate questions are dropped,
then every category must hold its share of what is kept. The checks are heuristics
that screen out obviously bad items before a human or the judge spends time on
them; they do not replace either.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from .runs import evidence_matches_run
from .schemas import DIMENSION_IDS, GenerationRecord, QAItem, utc_now
from .sections import Category, Section

_WORD = re.compile(r"[a-z0-9']+")
_MODIFIER = r"(?:ctrl|control|shift|alt|option|cmd|command)"
_KEY = (
    r"(?:f\d{1,2}|numpad\s*[0-9]|tab|space(?:bar)?|enter|return|esc(?:ape)?|del(?:ete)?|"
    r"backspace|home|end|[a-z0-9])"
)
# A modifier chord such as Shift+A, Ctrl-Shift-Z or Alt + F4. Mouse chords such as
# Shift-click are left alone: sources describe them in too many ways to compare.
_CHORD = re.compile(rf"\b((?:{_MODIFIER}\s*[+\-]\s*)+)({_KEY})\b", re.IGNORECASE)
_NUMPAD = re.compile(r"\bnumpad\s*([0-9])\b", re.IGNORECASE)
_FUNCTION_KEY = re.compile(r"\bF(?:1[0-2]|[1-9])\b")
_MODIFIER_NAMES = {"control": "ctrl", "option": "alt", "command": "cmd"}
_KEY_NAMES = {"spacebar": "space", "return": "enter", "escape": "esc", "delete": "del"}
_EPSILON = 1e-9  # so that 9 of 50 counts as 18%, whatever the float arithmetic says
_STOPWORD_TEXT = (
    "about after again also been before being both from have into just more most only "
    "other over same should some such than that their them then there these they this "
    "those through under until very what when where which while will with without would "
    "your using used"
)
_STOPWORDS = frozenset(_STOPWORD_TEXT.split())

# Every per-item check, in report order. The prefix says which dimension it screens.
CHECKS: tuple[str, ...] = (
    "schema",
    "d1_answer_length",
    "d1_step_detail",
    "d2_safety_length",
    "d2_generic_safety",
    "d3_out_of_scope_tools",
    "d3_hotkeys_in_evidence",
    "d4_hedging",
    "d5_question_form",
    "d5_addresses_problem",
    "d6_specific_tip",
    "d6_tip_not_step",
)


class GateConfig(BaseModel):
    """Thresholds and block-lists. Changing any of them is a new gate version."""

    model_config = ConfigDict(extra="forbid")

    version: str
    min_answer_words: int = 40
    min_step_words: int = 3
    min_safety_chars: int = 80
    min_tip_chars: int = 40
    # Content words a safety note or a tip must still hold once stock phrases are cut out.
    min_specific_safety_words: int = 5
    min_specific_tip_words: int = 5
    min_question_words: int = 6
    generic_safety_phrases: list[str] = Field(default_factory=list)
    generic_tip_phrases: list[str] = Field(default_factory=list)
    out_of_scope_tools: list[str] = Field(default_factory=list)
    require_hotkeys_in_evidence: bool = True
    hedge_phrases: list[str] = Field(default_factory=list)
    duplicate_similarity: float = Field(default=0.8, gt=0, le=1)
    tip_step_similarity: float = Field(default=0.6, gt=0, le=1)
    # Each category's share of the set: the 20% target with a small tolerance.
    min_category_share: float = Field(default=0.18, gt=0, lt=1)
    min_retained: int = 50
    # gate-v2: keep exactly this many per category (the earliest slots), so the set is the
    # brief's size with every category at an equal share. None keeps every balanced item.
    retained_per_category: int | None = Field(default=None, ge=1)
    min_schema_validity: float = 0.95


class GateRecord(BaseModel):
    """Step 2 log line for one generation slot."""

    trace_id: str
    slot: int
    category: str
    section_id: str
    checks: dict[str, bool]
    failed: list[str]
    passed_item_checks: bool
    duplicate_of: str | None = None
    balance_trimmed: bool = False
    retained: bool = False
    drop_reason: str | None = None  # schema, item_checks, duplicate or balance


def load_gate_config(path: Path) -> tuple[GateConfig, str]:
    """The gate settings and the SHA-256 of the file they came from."""
    raw = path.read_bytes()
    config = GateConfig(**tomllib.loads(raw.decode("utf-8")))
    # Hash the text with normalized line endings so the digest is the same on every OS.
    return config, hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def _tokens(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def _content_tokens(text: str) -> set[str]:
    return {t for t in _tokens(text) if len(t) >= 4 and t not in _STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def hotkeys(text: str) -> set[str]:
    """Keyboard shortcuts named in a text, in one spelling: shift+a, ctrl+shift+z, f3."""
    found: set[str] = set()
    for match in _CHORD.finditer(text):
        modifiers = sorted(
            {_MODIFIER_NAMES.get(m, m) for m in re.findall(r"[a-z]+", match.group(1).lower())}
        )
        key = re.sub(r"\s+", "", match.group(2).lower())
        found.add("+".join([*modifiers, _KEY_NAMES.get(key, key)]))
    found.update(f"numpad{match.group(1)}" for match in _NUMPAD.finditer(text))
    found.update(match.group(0).lower() for match in _FUNCTION_KEY.finditer(text))
    return found


def _has_phrase(text: str, phrases: list[str]) -> bool:
    lowered = text.lower()
    return any(phrase.lower() in lowered for phrase in phrases)


def specific_words(text: str, phrases: list[str]) -> set[str]:
    """The content words a text still holds once every stock phrase is cut out of it."""
    lowered = text.lower()
    for phrase in sorted(phrases, key=len, reverse=True):
        lowered = lowered.replace(phrase.lower(), " ")
    return _content_tokens(lowered)


def check_item(item: QAItem, evidence: str, config: GateConfig) -> dict[str, bool]:
    """Every per-item check for one schema-valid item. True means the check passed."""
    # Source text keeps its line breaks and *emphasis* marks; neither should hide a name.
    evidence_lower = re.sub(r"\s+", " ", evidence.lower().replace("*", ""))
    body = " ".join([item.answer, *item.steps])
    everything = " ".join(
        [item.question, item.equipment_problem, body, item.safety_info]
        + item.tools_required
        + item.tips
    )
    tools = " ".join(item.tools_required).lower()
    asked = _content_tokens(f"{item.question} {item.equipment_problem}")
    step_tokens = [_content_tokens(step) for step in item.steps]
    specific_tips = [
        tip
        for tip in item.tips
        if len(tip) >= config.min_tip_chars
        and len(specific_words(tip, config.generic_tip_phrases)) >= config.min_specific_tip_words
    ]
    return {
        "schema": True,
        # D1 Answer completeness: an answer and steps with something in them.
        "d1_answer_length": len(item.answer.split()) >= config.min_answer_words,
        "d1_step_detail": all(len(step.split()) >= config.min_step_words for step in item.steps),
        # D2 Safety specificity: long enough, and more than stock warnings.
        "d2_safety_length": len(item.safety_info) >= config.min_safety_chars,
        "d2_generic_safety": len(specific_words(item.safety_info, config.generic_safety_phrases))
        >= config.min_specific_safety_words,
        # D3 Tool realism: no tool from outside the scope, no shortcut the source lacks.
        "d3_out_of_scope_tools": not any(
            term.lower() in tools and term.lower() not in evidence_lower
            for term in config.out_of_scope_tools
        ),
        "d3_hotkeys_in_evidence": not config.require_hotkeys_in_evidence
        or hotkeys(everything) <= hotkeys(evidence),
        # D4 Scope appropriateness: no guessing about what the software has.
        "d4_hedging": not _has_phrase(
            " ".join([body, item.safety_info, *item.tools_required, *item.tips]),
            config.hedge_phrases,
        ),
        # D5 Context clarity: a real question, and an answer about the same thing.
        "d5_question_form": "?" in item.question
        and len(item.question.split()) >= config.min_question_words,
        "d5_addresses_problem": len(asked & _content_tokens(body)) >= 2,
        # D6 Tip usefulness: one tip that is long enough, more than stock advice, and
        # not a step said again.
        "d6_specific_tip": bool(specific_tips),
        "d6_tip_not_step": not specific_tips
        or any(
            all(
                _jaccard(_content_tokens(tip), step) < config.tip_step_similarity
                for step in step_tokens
            )
            for tip in specific_tips
        ),
    }


def find_duplicates(questions: list[tuple[str, str]], threshold: float) -> dict[str, str]:
    """Map each later near-duplicate question's trace id to the one it repeats.

    Two questions are near-duplicates when the words they share are at least
    `threshold` of all the words either uses. Identical questions, whatever their
    case or punctuation, score 1.
    """
    kept: list[tuple[str, set[str]]] = []
    duplicates: dict[str, str] = {}
    for trace_id, question in questions:
        tokens = set(_tokens(question))
        match = next(
            (
                kept_id
                for kept_id, kept_tokens in kept
                if _jaccard(tokens, kept_tokens) >= threshold
            ),
            None,
        )
        if match is None:
            kept.append((trace_id, tokens))
        else:
            duplicates[trace_id] = match
    return duplicates


def shares(counts: dict[str, int]) -> dict[str, float]:
    total = sum(counts.values())
    return {key: round(value / total, 4) if total else 0.0 for key, value in counts.items()}


def balanced(counts: dict[str, int], min_share: float) -> bool:
    """Whether the smallest category holds at least min_share of the set."""
    total = sum(counts.values())
    return total > 0 and min(counts.values()) >= min_share * total - _EPSILON


def balance_targets(counts: dict[str, int], min_share: float) -> dict[str, int]:
    """The largest per-category counts that leave every category at or above min_share.

    One item at a time is taken from the largest category (the first one, on a tie)
    until the smallest category holds its share. A category with nothing cannot be
    balanced, so the counts come back unchanged.
    """
    targets = dict(counts)
    if not targets or min(targets.values()) == 0:
        return targets
    while not balanced(targets, min_share):
        largest = max(targets, key=lambda key: targets[key])
        if targets[largest] == min(targets.values()):
            break  # all equal: min_share is above 1/len(counts) and cannot be met
        targets[largest] -= 1
    return targets


def retained_targets(counts: dict[str, int], config: GateConfig) -> dict[str, int]:
    """How many of each category's unique items to keep: balanced, then capped at
    retained_per_category when the gate sets one (gate-v2)."""
    targets = balance_targets(counts, config.min_category_share)
    if config.retained_per_category is not None:
        targets = {c: min(n, config.retained_per_category) for c, n in targets.items()}
    return targets


def top_up_needed(counts: dict[str, int], min_retained: int) -> dict[str, int]:
    """Extra kept items each category needs before the set can reach min_retained.

    With every category at an equal share of min_retained, the set is large enough
    and balanced whatever the other categories hold.
    """
    floor = math.ceil(min_retained / len(counts)) if counts else 0
    return {category: floor - count for category, count in counts.items() if count < floor}


def run_gate(
    run_dir: Path,
    sections: list[Section],
    categories: list[Category],
    config: GateConfig,
    config_sha256: str,
) -> dict[str, object]:
    """Gate one generation run. Writes gate.jsonl, retained.jsonl and gate_report.json."""
    evidence = {s.id: s.evidence for s in sections}
    source_of = {s.id: s.source for s in sections}
    category_ids = [c.id for c in categories]
    with (run_dir / "generation.jsonl").open(encoding="utf-8") as handle:
        generated = [GenerationRecord(**json.loads(line)) for line in handle if line.strip()]
    generated.sort(key=lambda r: r.slot)

    # The checks must read the evidence the generator was given.
    evidence_sha, evidence_matches = evidence_matches_run(run_dir, sections)

    records: list[GateRecord] = []
    items: dict[str, QAItem] = {}
    for record in generated:
        if record.item is None:
            checks = {"schema": False}
        else:
            if record.section_id not in evidence:
                raise KeyError(
                    f"{record.trace_id}: section {record.section_id} is not in the packs"
                )
            checks = check_item(record.item, evidence[record.section_id], config)
            items[record.trace_id] = record.item
        failed = [name for name in CHECKS if not checks.get(name, True)]
        records.append(
            GateRecord(
                trace_id=record.trace_id,
                slot=record.slot,
                category=record.category,
                section_id=record.section_id,
                checks=checks,
                failed=failed,
                passed_item_checks=not failed,
                drop_reason=("schema" if "schema" in failed else "item_checks") if failed else None,
            )
        )

    def count(selected: list[GateRecord]) -> dict[str, int]:
        return {c: sum(r.category == c for r in selected) for c in category_ids}

    passed = [r for r in records if r.passed_item_checks]
    duplicates = find_duplicates(
        [(r.trace_id, items[r.trace_id].question) for r in passed], config.duplicate_similarity
    )
    for record in passed:
        if record.trace_id in duplicates:
            record.duplicate_of = duplicates[record.trace_id]
            record.drop_reason = "duplicate"
    unique = [r for r in passed if r.duplicate_of is None]

    kept = count(unique)
    targets = retained_targets(kept, config)
    for category in category_ids:
        mine = [r for r in unique if r.category == category]
        for record in mine[targets[category] :]:  # the latest slots go first
            record.balance_trimmed = True
            record.drop_reason = "balance"
    retained = [r for r in unique if not r.balance_trimmed]
    for record in retained:
        record.retained = True
    after = count(retained)

    slots = len(generated)
    first_valid = sum(r.first_attempt_valid for r in generated)
    valid = sum(r.valid for r in generated)
    validity = round(first_valid / slots, 4) if slots else 0.0
    dropped_by_check = {
        name: sum(name in r.failed for r in records)
        for name in CHECKS
        if any(name in r.failed for r in records)
    }
    dropped_by_dimension = {
        dimension: sum(any(f.startswith(prefix.lower() + "_") for f in r.failed) for r in records)
        for prefix, dimension in DIMENSION_IDS.items()
    }
    generated_counts = count(records)
    report: dict[str, object] = {
        "run_id": run_dir.name,
        "gate_version": config.version,
        "gate_config_sha256": config_sha256,
        "timestamp": utc_now(),
        "evidence_sections_sha256": evidence_sha,
        "evidence_matches_run": evidence_matches,
        "generated": slots,
        "schema_valid_first_attempt": first_valid,
        "schema_valid_first_attempt_rate": validity,
        "schema_valid_after_retries": valid,
        "schema_valid_after_retries_rate": round(valid / slots, 4) if slots else 0.0,
        "min_schema_validity": config.min_schema_validity,
        "schema_validity_pass": validity >= config.min_schema_validity,
        "passed_item_checks": len(passed),
        "item_check_pass_rate": round(len(passed) / slots, 4) if slots else 0.0,
        "dropped_by_item_checks": slots - len(passed),
        "dropped_by_check": dropped_by_check,
        "dropped_by_dimension": {k: v for k, v in dropped_by_dimension.items() if v},
        "duplicates_removed": len(duplicates),
        "balance_trimmed": sum(r.balance_trimmed for r in records),
        "retained": len(retained),
        "gate_pass_rate": round(len(retained) / slots, 4) if slots else 0.0,
        "min_retained": config.min_retained,
        "retained_per_category": config.retained_per_category,
        "retained_pass": len(retained) >= config.min_retained,
        "category_counts": {
            "generated": generated_counts,
            "passed_item_checks": count(passed),
            "after_dedup": kept,
            "retained": after,
        },
        "category_shares": {
            "generated": shares(generated_counts),
            "after_dedup": shares(kept),
            "retained": shares(after),
        },
        "min_category_share": config.min_category_share,
        "distribution_generated_pass": balanced(generated_counts, config.min_category_share),
        "distribution_retained_pass": balanced(after, config.min_category_share),
    }
    enough = bool(report["retained_pass"] and report["distribution_retained_pass"])
    report["top_up_needed"] = {} if enough else top_up_needed(kept, config.min_retained)
    report["gate_pass"] = bool(
        report["schema_validity_pass"] and report["distribution_generated_pass"] and enough
    )

    with (run_dir / "gate.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(record.model_dump_json() + "\n")
    by_trace = {r.trace_id: r for r in generated}
    with (run_dir / "retained.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for record in retained:
            source = by_trace[record.trace_id]
            handle.write(
                json.dumps(
                    {
                        "trace_id": record.trace_id,
                        "run_id": source.run_id,
                        "category": record.category,
                        "section_id": record.section_id,
                        "source": source.source or source_of[record.section_id],
                        "prompt_version": source.prompt_version,
                        "model": source.model,
                        "timestamp": source.timestamp,
                        "item": items[record.trace_id].model_dump(),
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    (run_dir / "gate_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
