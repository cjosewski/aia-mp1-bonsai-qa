"""Step 4: the LLM judge labels every item that cleared the gate.

The judge reads the same rubric as the human reviewer and the same evidence as the
generator, at a lower temperature than the generator, and returns its verdicts as
structured output. Each judge prompt version writes to its own folder, so a revised
prompt can be run on the same items and compared with the one before.

A prompt file takes one of two shapes. A Markdown file is one template that asks for
all six verdicts in one call. A TOML file asks about one dimension per call: every
call shows that dimension's anchor and check and nothing about the other five, and
the judge lists what the check found before it gives the verdict.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import statistics
import tomllib
from pathlib import Path
from string import Template
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator

from .config import Config
from .label import LABELS_FILE
from .llm import StructuredLLM
from .rubric import Rubric
from .runs import append_jsonl, evidence_matches_run, read_json, read_jsonl, write_json
from .schemas import DIMENSIONS, Attempt, LabelRecord, utc_now
from .sections import Section

log = logging.getLogger("mp1.judge")


class DimensionVerdict(BaseModel):
    """One dimension: the reason first, so the judge argues before it decides."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    reason: str = Field(min_length=1)
    passed: bool = Field(validation_alias=AliasChoices("passed", "pass"))


class JudgeVerdict(BaseModel):
    """The judge's structured output: a verdict for each of the six dimensions."""

    model_config = ConfigDict(extra="ignore")

    answer_completeness: DimensionVerdict
    safety_specificity: DimensionVerdict
    tool_realism: DimensionVerdict
    scope_appropriateness: DimensionVerdict
    context_clarity: DimensionVerdict
    tip_usefulness: DimensionVerdict


class DimensionCheck(BaseModel):
    """One call of a per-dimension prompt: what the check found, then the verdict."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    findings: list[str] = Field(default_factory=list)
    reason: str = Field(min_length=1)
    passed: bool = Field(validation_alias=AliasChoices("passed", "pass"))

    @model_validator(mode="after")
    def _findings_do_not_repeat(self) -> DimensionCheck:
        # At temperature 0 a list can fall into repeating one entry. Such an answer is
        # refused, so the model is asked again with this message in front of it.
        repeated = {f for f in self.findings if self.findings.count(f) > 2}
        if repeated or len(self.findings) > 40:
            raise ValueError(
                "the findings repeat or run on: write each finding once and end the list "
                "when it is complete"
            )
        return self

    def as_reason(self) -> str:
        """The reason as the label record keeps it, with the findings behind it."""
        found = [finding for finding in self.findings if finding]
        return self.reason if not found else f"{self.reason} Findings: " + " | ".join(found)


ITEM_PARTS = ("question", "problem", "answer", "tools", "steps", "safety", "tips")


class DimensionPrompt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Whether the page context is shown, and so counts as source, for this dimension.
    context: bool = True
    # The parts of the item this dimension is shown. Empty means all of them.
    parts: list[Literal["question", "problem", "answer", "tools", "steps", "safety", "tips"]] = (
        Field(default_factory=list)
    )
    # Where the words the judge quotes in its findings must come from. The code looks
    # each quote up there, and a finding it cannot confirm fails the dimension.
    quotes: Literal["steps", "source"] | None = None
    # Whether the copied words must stand in double quotation marks (judge_v5). When
    # they need not, everything after "=>" is taken as the copied words.
    quote_marks: bool = True
    # Patterns for findings that are not about what the check looks for (judge_v7),
    # such as the product itself (Blender 5.2, Bonsai Add-on) or a key on the
    # keyboard. A finding whose subject, the words before "=>", matches one in full
    # is left out of the quote check.
    skip_subjects: list[str] = Field(default_factory=list)
    # Whether the code, not the judge, gives the verdict (judge_v7). The check states
    # the verdict as a rule over the findings, so with the findings confirmed the
    # code applies that rule: pass when no finding fails the quote check.
    verdict_from_findings: bool = False
    # For quotes = "steps" (judge_v7): a stage the judge marked "no Step" still
    # counts as covered when its own words stand in one step, four fifths of them
    # or more, so a stage copied almost word for word cannot be missed by the judge.
    stage_lookup: bool = False
    # For quotes = "steps" (judge_v19): a stage counts as covered only when every value it
    # names, its numbers and the names it gives in code or quotation marks, stands in the
    # step the finding points to. A step that names the action without its values does
    # not cover the stage (rubric-v4 D1).
    stage_values: bool = False
    # A first call (judge_v7) that writes down what the check needs before the
    # judge sees the parts of the item that could sway it: for D1, the stages of the
    # task asked about, listed from the source with only the question in view. Its
    # findings fill ${stages} in check.
    prepare: str | None = None
    prepare_parts: list[
        Literal["question", "problem", "answer", "tools", "steps", "safety", "tips"]
    ] = Field(default_factory=lambda: ["question"])
    # Marks the judge writes right after "=>" for a finding that fails whatever words
    # follow (judge_v9): for D4, "changed" before source words whose condition the
    # item's claim drops or alters.
    fail_marks: list[str] = Field(default_factory=list)
    check: str = Field(min_length=1)


class SplitPrompt(BaseModel):
    """A judge prompt that asks about one dimension per call (a TOML prompt file).

    Every call starts with the same opening, so the server can reuse its work on the
    section and the item; what differs between the six calls comes last.
    """

    model_config = ConfigDict(extra="forbid")

    opening: str = Field(min_length=1)
    closing: str = Field(min_length=1)
    # Added to the request, once, when an answer was cut off at the output limit. The
    # same request would be cut off the same way at temperature 0. Without this text
    # a cut-off answer is not asked for again.
    cut_off_note: str | None = None
    dimensions: dict[str, DimensionPrompt]

    @model_validator(mode="after")
    def _one_check_for_each_dimension(self) -> SplitPrompt:
        if set(self.dimensions) != set(DIMENSIONS):
            raise ValueError("a per-dimension judge prompt needs a check for each of D1 to D6")
        return self


class JudgeRecord(BaseModel):
    """Step 4 log line: everything about one judge call, including failures."""

    trace_id: str
    run_id: str
    judge_prompt_version: str
    prompt_sha256: str
    rubric_version: str
    model: str
    reported_model: str | None = None
    temperature: float
    timestamp: str = Field(default_factory=utc_now)
    latency_seconds: float = 0.0
    attempts: list[Attempt] = Field(default_factory=list)
    valid: bool = False
    error: str | None = None
    label: LabelRecord | None = None


def render_rubric(rubric: Rubric) -> str:
    """The six anchors as the judge reads them, word for word from the rubric file."""
    blocks = []
    for dimension in rubric.dimensions:
        lines = [f"{dimension.code} {dimension.name} (key: {dimension.id})", dimension.anchor]
        if dimension.id == "safety_specificity" and rubric.hazards:
            lines.append("Hazard list: " + "; ".join(rubric.hazards) + ".")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def render_item(item: dict, parts: list[str] | None = None) -> str:
    """The item as the judge reads it: every part, or only the parts named."""
    blocks = {
        "question": [f"Question: {item['question']}"],
        "problem": [f"Problem: {item['equipment_problem']}"],
        "answer": [f"Answer: {item['answer']}"],
        "tools": ["Tools:", *[f"- {tool}" for tool in item["tools_required"]]],
        "steps": [
            "Steps:",
            *[f"{number}. {step}" for number, step in enumerate(item["steps"], start=1)],
        ],
        "safety": [f"Safety: {item['safety_info']}"],
        "tips": ["Tips:", *[f"- {tip}" for tip in item["tips"]]],
    }
    return "\n".join(
        line for part in ITEM_PARTS if not parts or part in parts for line in blocks[part]
    )


def render_judge_prompt(template: str, rubric: Rubric, section: Section, item: dict) -> str:
    """Fill one judge prompt template for one item."""
    context = ""
    if section.context:
        context = f"<page_context>\n{section.context}\n</page_context>\n"
    rendered = Template(template).substitute(
        evidence_rule=rubric.evidence,
        setup=section.setup,
        section_title=" > ".join(section.heading_path),
        section_text=section.text,
        page_context=context,
        item=render_item(item),
        rubric=render_rubric(rubric),
    )
    return re.sub(r"\n{3,}", "\n\n", rendered)


def render_dimension_prompt(
    prompt: SplitPrompt,
    rubric: Rubric,
    section: Section,
    item: dict,
    name: str,
    stages: list[str] | None = None,
    preparing: bool = False,
) -> str:
    """Fill a per-dimension prompt for one item and one dimension.

    preparing fills the dimension's first call instead (its prepare text, with only
    prepare_parts of the item); stages are that call's findings, for ${stages}.
    """
    dimension = next(d for d in rubric.dimensions if d.id == name)
    part = prompt.dimensions[name]
    if preparing:
        part = part.model_copy(update={"check": part.prepare, "parts": part.prepare_parts})
    elif part.prepare is not None:
        listed = "\n".join(f"- {stage}" for stage in stages or []) or "- (none listed)"
        part = part.model_copy(
            update={"check": Template(part.check).safe_substitute(stages=listed)}
        )
    anchor = [f"{dimension.code} {dimension.name}", dimension.anchor]
    if name == "safety_specificity" and rubric.hazards:
        anchor.append("Hazard list: " + "; ".join(rubric.hazards) + ".")
    opening = Template(prompt.opening).substitute(
        evidence_rule=rubric.evidence,
        setup=section.setup,
        section_title=" > ".join(section.heading_path),
        section_text=section.text,
        item=render_item(item, part.parts),
    )
    context = ""
    if part.context and section.context:
        context = f"<page_context>\n{section.context}\n</page_context>"
    closing = Template(prompt.closing).substitute(
        anchor="\n".join(anchor), check=part.check.strip()
    )
    rendered = "\n\n".join(block.strip() for block in (opening, context, closing) if block)
    return re.sub(r"\n{3,}", "\n\n", rendered) + "\n"


_QUOTED = re.compile(r'["\u201c]([^"\u201c\u201d]+)["\u201d]')
_NOT_THERE = re.compile(r"=>\s*(none|no step|not found|different place)\b", re.IGNORECASE)
_NOTHING_TO_CHECK = re.compile(r"^\s*nothing to check\b", re.IGNORECASE)


def _plain(text: str) -> str:
    """Text reduced to what a copied quote must share with its origin: the words."""
    text = text.lower().replace("\u00a0", " ").replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub(r"[\"'`\u2018\u2019\u201c\u201d*]", "", text)
    text = re.sub(r"\s*\+\s*", "+", text)  # Shift + A and Shift+A are the same shortcut
    text = re.sub(r"\s*(\|>\||-->|\u2192|\u203a|>)\s*", " > ", text)  # one way to write a menu path
    return re.sub(r"\s+", " ", text).strip(" .,;:")


_STEP_LABEL = re.compile(
    r"(?:^|;|,|\band\b)?\s*steps?\s*\d+(?:\s*[-\u2013,&]\s*\d+)*\s*:", re.IGNORECASE
)


_LIST_NUMBER = re.compile(r"(?:^|(?<=\s))\d{1,2}[.)]\s")


def _unlisted(plain: str) -> str:
    """Plain text without the numbers of a numbered list ("4. "), for copies across them."""
    return re.sub(r"\s+", " ", _LIST_NUMBER.sub("", plain)).strip()


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9+]+", _plain(text))


def skipped(finding: str, skip_subjects: list[str]) -> bool:
    """Whether a finding's subject, the words before "=>", matches a skip pattern in full."""
    subject = _plain(finding.partition("=>")[0])
    return any(re.fullmatch(pattern, subject, re.IGNORECASE) for pattern in skip_subjects)


_STEP_REF = re.compile(r"=>\s*step\s+(\d+)\s*:", re.IGNORECASE)
_ANY_STEP_REF = re.compile(r"\bsteps?\s+(\d+)\s*:", re.IGNORECASE)
_PATH_SEPARATOR = re.compile(r"\s*(?:\u203a|>|\u2192)\s*")
_NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?(?![\w])")
_NAMED = re.compile(r"`([^`]+)`|[\"\u201c]([^\"\u201c\u201d]+)[\"\u201d]|\*([^*\s][^*]*?)\*")


def stage_values(stage: str) -> list[str]:
    """The values a stage names: its numbers, and names in code, quotes or italics."""
    found = _NUMBER.findall(stage)
    for match in _NAMED.finditer(stage):
        found.append(next(group for group in match.groups() if group))
    return [value for value in found if _plain(value)]


def findings_missing_values(findings: list[str], steps: list[str]) -> list[str]:
    """Findings "<stage> => step N: ..." whose stage names a value the cited steps lack.

    Every step the finding cites counts together, since one stage can be covered over
    two steps. A menu path is checked part by part (checks-2, 2026-12-11): an item that
    names "the Schedule tools section" and "the Generate Gantt button" covers the
    stage's "Schedule tools \u203a Generate Gantt" as well as one that writes the path.
    """
    failed = []
    for finding in findings:
        if not _STEP_REF.search(finding):
            continue
        stage, _, evidence = finding.partition("=>")
        numbers = {int(n) for n in _ANY_STEP_REF.findall(evidence)}
        cited = _plain(" ".join(steps[n - 1] for n in sorted(numbers) if 0 < n <= len(steps)))
        parts = [part for value in stage_values(stage) for part in _PATH_SEPARATOR.split(value)]
        if any(_plain(part) and _plain(part) not in cited for part in parts):
            failed.append(finding)
    return failed


def unconfirmed_findings(
    findings: list[str],
    origin: str,
    quote_marks: bool = True,
    units: list[str] | None = None,
    skip_subjects: list[str] | None = None,
    stage_lookup: bool = False,
) -> list[str]:
    """The findings whose evidence the code cannot confirm in the origin text.

    Each finding reads "<what was looked for> => <evidence>". The evidence is either
    words copied from the origin or the plain statement that there are none. A
    finding fails the check when it says there are none, when it brings no copied
    words, or when the copied words are not in the origin. An ellipsis splits copied
    words into pieces that must each be there. A finding that begins "nothing to
    check" says the check does not apply and is left alone.

    With quote_marks the copied words are what stands in double quotation marks, at
    least three characters of it. Without, they are what stands in quotation marks
    if anything does, and otherwise everything after "=>", cut at each "step N:".

    units, when given, are the parts of the origin (the numbered steps) that a copy
    must come from. A copy of four words or more is then also accepted when at least
    four fifths of its words stand in one unit, so that a quote the judge shortened
    still counts while words from nowhere do not.
    """
    plain_origin = _plain(origin)
    unlisted_origin = _unlisted(plain_origin)
    unit_words = [set(_words(unit)) for unit in units or []]

    def stands_in_origin(piece: str) -> bool:
        if _plain(piece) in plain_origin:
            return True
        # checks-2 (2026-12-11): a copy that runs across a numbered step of the source
        # ("... `IfcWindow`. 4. Highlight ...") is the source's words without the number.
        if _unlisted(_plain(piece)) in unlisted_origin:
            return True
        words = _words(piece)
        if len(words) < 4:
            return False
        return any(sum(w in unit for w in words) / len(words) >= 0.8 for unit in unit_words)

    failed = []
    for finding in findings:
        if _NOTHING_TO_CHECK.match(finding) or skipped(finding, skip_subjects or []):
            continue
        subject, arrow, evidence = finding.partition("=>")
        if stage_lookup and units and _NOT_THERE.search(finding) and stands_in_origin(subject):
            continue
        copied = _QUOTED.findall(evidence)
        if not copied and not quote_marks:
            copied = _STEP_LABEL.split(evidence)
        shortest = 3 if quote_marks else 1
        pieces = [
            piece
            for words in copied
            for piece in re.split(r"\.{3}|\u2026", words)
            if len(_plain(piece)) >= shortest
        ]
        confirmed = bool(pieces) and all(stands_in_origin(piece) for piece in pieces)
        if not arrow or _NOT_THERE.search(finding) or not confirmed:
            failed.append(finding)
    return failed


def checks_to_label(
    trace_id: str, checks: dict[str, DimensionCheck], rubric_version: str, prompt_version: str
) -> LabelRecord:
    """Six per-dimension answers in the record shape the human reviewer's labels have."""
    labels = {name: int(checks[name].passed) for name in DIMENSIONS}
    return LabelRecord(
        trace_id=trace_id,
        labeler="llm_judge",
        overall_pass=all(labels.values()),
        rubric_version=rubric_version,
        judge_prompt_version=prompt_version,
        reasons={name: checks[name].as_reason() for name in DIMENSIONS},
        **labels,
    )


def to_label(
    trace_id: str, verdict: JudgeVerdict, rubric_version: str, prompt_version: str
) -> LabelRecord:
    """The judge's verdict in the record shape the human reviewer's labels have."""
    labels = {name: int(getattr(verdict, name).passed) for name in DIMENSIONS}
    return LabelRecord(
        trace_id=trace_id,
        labeler="llm_judge",
        overall_pass=all(labels.values()),
        rubric_version=rubric_version,
        judge_prompt_version=prompt_version,
        reasons={name: getattr(verdict, name).reason for name in DIMENSIONS},
        **labels,
    )


def summarize(
    labels: list[dict], records: list[dict], retained: list[dict], human_labeled: set[str]
) -> dict[str, object]:
    """Coverage and pass rates of one judge run so far."""
    done = len(labels)
    judged = {r["trace_id"] for r in labels}
    latencies = [r["latency_seconds"] for r in records if r["attempts"]]
    passed = sum(bool(r["overall_pass"]) for r in labels)
    return {
        "retained_items": len(retained),
        "labeled_items": done,
        "missing_items": sum(row["trace_id"] not in judged for row in retained),
        "human_labeled_items": len(human_labeled),
        "human_labeled_and_judged": len(human_labeled & judged),
        "calls": len(records),
        "failed_calls": sum(not r["valid"] for r in records),
        "overall_pass": passed,
        "overall_pass_rate": round(passed / done, 4) if done else None,
        "pass_rate_by_dimension": {
            name: round(sum(r[name] for r in labels) / done, 4) if done else None
            for name in DIMENSIONS
        },
        "median_latency_seconds": round(statistics.median(latencies), 2) if latencies else None,
    }


def judge_dir(run_dir: Path, prompt_version: str) -> Path:
    return run_dir / "judge" / prompt_version


def _judge_by_dimension(
    llm: StructuredLLM, prompt: SplitPrompt, rubric: Rubric, section: Section, item: dict
) -> tuple[dict[str, DimensionCheck] | None, list[Attempt], str | None, float, str | None]:
    """Ask about each dimension in its own call.

    Returns the six answers, or None as soon as one call gives no valid answer: an
    item gets a label only when all six dimensions have one. The attempts of every
    call made are returned either way, each marked with its dimension.
    """
    checks: dict[str, DimensionCheck] = {}
    attempts: list[Attempt] = []
    latency = 0.0
    reported: str | None = None

    def ask(name: str, text: str):
        nonlocal latency, reported
        requests = [text]
        if prompt.cut_off_note:
            requests.append(f"{text}\n{prompt.cut_off_note.strip()}\n")
        for request in requests:
            result = llm.call(DimensionCheck, [{"role": "user", "content": request}])
            base = len(attempts)
            attempts.extend(
                attempt.model_copy(update={"dimension": name, "attempt": base + n})
                for n, attempt in enumerate(result.attempts, start=1)
            )
            latency += result.latency_seconds
            reported = result.reported_model or reported
            cut_off = bool(result.attempts) and result.attempts[-1].finish_reason == "length"
            if result.parsed is not None or not cut_off:
                break
        return result

    for name in DIMENSIONS:
        stages = None
        if prompt.dimensions[name].prepare is not None:
            first = ask(
                name, render_dimension_prompt(prompt, rubric, section, item, name, preparing=True)
            )
            if first.parsed is None:
                return (
                    None,
                    attempts,
                    f"{name}: {first.error or 'no valid answer'}",
                    latency,
                    reported,
                )
            stages = first.parsed.findings
        result = ask(name, render_dimension_prompt(prompt, rubric, section, item, name, stages))
        if result.parsed is None:
            return None, attempts, f"{name}: {result.error or 'no valid answer'}", latency, reported
        checks[name] = _confirm_quotes(result.parsed, prompt.dimensions[name], section, item)
    return checks, attempts, None, latency, reported


def _confirm_quotes(
    check: DimensionCheck, part: DimensionPrompt, section: Section, item: dict
) -> DimensionCheck:
    """Fail a dimension whose findings rest on words that are not where they should be.

    The judge decides what to look for and copies the words it relies on. Whether
    those words are in the numbered steps, or in the source, is looked up here, so a
    stage or a name cannot pass on the judge's say-so.
    """
    if part.quotes is None:
        return check
    units = None
    if part.quotes == "steps":
        origin, where = "\n".join(item["steps"]), "the numbered steps"
        # judge_v5 wanted the copy letter for letter; later prompts allow a shortened one.
        units = None if part.quote_marks else item["steps"]
    else:
        origin = section.evidence if part.context else section.text
        where = "the source"
    marked = [
        finding
        for finding in check.findings
        if part.fail_marks
        and re.search(
            r"=>\s*(" + "|".join(map(re.escape, part.fail_marks)) + r")\b", finding, re.IGNORECASE
        )
    ]
    failed = marked + unconfirmed_findings(
        [finding for finding in check.findings if finding not in marked],
        origin,
        part.quote_marks,
        units,
        part.skip_subjects,
        part.stage_lookup,
    )
    if part.stage_values and units:
        failed += [f for f in findings_missing_values(check.findings, units) if f not in failed]
    if not failed:
        if part.verdict_from_findings and not check.passed and check.findings:
            note = "Every finding is confirmed, so the check's rule passes it."
            return check.model_copy(update={"passed": True, "reason": f"{check.reason} {note}"})
        return check
    note = f"Not confirmed in {where}: " + " | ".join(failed)
    reason = check.reason if not check.passed else "The judge passed this, but a finding fails."
    return check.model_copy(update={"passed": False, "reason": f"{reason} {note}"})


CHECKS_VERSION = "checks-2"  # the code checks applied to the judge's findings


def rescore_judge(
    config: Config, sections: list[Section], rubric: Rubric, prompt_path: Path, run_id: str
) -> dict[str, object]:
    """Apply the current code checks again to a finished judge run, from its log.

    The model's answers are not asked for again: each dimension's last valid answer to
    its check call is read from log.jsonl and the quote and value checks are run on it.
    The labels before are kept as labels.<old checks version>.jsonl.
    """
    split = SplitPrompt(**tomllib.loads(prompt_path.read_text(encoding="utf-8")))
    run_dir = config.run.runs_dir / run_id
    out_dir = judge_dir(run_dir, prompt_path.stem)
    retained = {r["trace_id"]: r for r in read_jsonl(run_dir / "retained.jsonl")}
    section_of = {s.id: s for s in sections}
    manifest_path = out_dir / "run.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    before = manifest.get("checks_version", "checks-1")
    if before == CHECKS_VERSION:
        raise ValueError(f"{out_dir} was already scored with {CHECKS_VERSION}")
    labels_path = out_dir / "labels.jsonl"
    labels_path.replace(out_dir / f"labels.{before}.jsonl")
    rows = []
    for record in read_jsonl(out_dir / "log.jsonl"):
        if record.get("label") is None:
            continue
        row = retained[record["trace_id"]]
        section = section_of[row["section_id"]]
        checks = {}
        for name in DIMENSIONS:
            answers = [a for a in record["attempts"] if a.get("dimension") == name and a.get("valid")]
            check = DimensionCheck.model_validate_json(answers[-1]["raw_response"])
            checks[name] = _confirm_quotes(check, split.dimensions[name], section, row["item"])
        label = checks_to_label(record["trace_id"], checks, record["rubric_version"],
                                record["judge_prompt_version"])
        rows.append(label.model_dump_json())
    labels_path.write_text("".join(f"{line}\n" for line in rows), encoding="utf-8")
    manifest["checks_version"] = CHECKS_VERSION
    manifest.setdefault("rescored", []).append({"from": before, "to": CHECKS_VERSION,
                                                "at": utc_now()})
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"rescored": len(rows), "from": before, "to": CHECKS_VERSION}


def run_judge(
    config: Config,
    sections: list[Section],
    rubric: Rubric,
    rubric_sha256: str,
    prompt_path: Path,
    run_id: str,
    llm: StructuredLLM,
    only_labeled: bool = False,
    limit: int | None = None,
) -> dict[str, object]:
    """Judge every retained item of a run that this prompt version has not labeled yet.

    only_labeled restricts the call to the items the human reviewer has labeled,
    which is all a calibration pass needs. Returns the summary.
    """
    if config.judge is None:
        raise ValueError("the config has no [judge] table")
    if config.judge.temperature >= config.generator.temperature:
        raise ValueError(
            f"the judge's temperature ({config.judge.temperature}) must be lower than the "
            f"generator's ({config.generator.temperature})"
        )
    if not rubric.approved:
        raise ValueError(
            f"rubric {rubric.version} is not approved yet; the judge applies the same anchors "
            "as the human reviewer, so it waits for them too"
        )
    run_dir = config.run.runs_dir / run_id
    retained_path = run_dir / "retained.jsonl"
    if not retained_path.is_file():
        raise ValueError(f"run {run_id} has not been through the gate; run `mp1 gate` first")
    evidence_matches_run(run_dir, sections)
    retained = read_jsonl(retained_path)
    section_of = {s.id: s for s in sections}

    template = prompt_path.read_text(encoding="utf-8")
    prompt_sha = hashlib.sha256(template.encode("utf-8")).hexdigest()
    prompt_version = prompt_path.stem
    # A TOML prompt file asks about one dimension per call; a Markdown one asks once.
    split = SplitPrompt(**tomllib.loads(template)) if prompt_path.suffix == ".toml" else None
    out_dir = judge_dir(run_dir, prompt_version)
    out_dir.mkdir(parents=True, exist_ok=True)
    # What must stay the same for the labels of one judge run to be comparable.
    identity = {
        "run_id": run_id,
        "step": "judge",
        "judge_prompt_version": prompt_version,
        "prompt_sha256": prompt_sha,
        "rubric_version": rubric.version,
        "rubric_sha256": rubric_sha256,
        "model": config.judge.model,
        "temperature": config.judge.temperature,
        "mode": config.judge.mode,
        "max_tokens": config.judge.max_tokens,
        "max_attempts": config.judge.max_attempts,
    }
    manifest_path = out_dir / "run.json"
    started = utc_now()
    if manifest_path.is_file():
        previous = read_json(manifest_path)
        changed = [k for k, v in identity.items() if previous.get(k) != v]
        if changed:
            raise ValueError(
                f"judge run {prompt_version} of {run_id} already exists with different "
                f"{', '.join(changed)}; a changed judge prompt gets a new version file"
            )
        started = previous.get("started", started)
    write_json(
        manifest_path,
        {**identity, "generator_temperature": config.generator.temperature, "started": started,
         "checks_version": CHECKS_VERSION},
    )

    labels_path = out_dir / "labels.jsonl"
    log_path = out_dir / "log.jsonl"
    human = {r["trace_id"] for r in read_jsonl(run_dir / LABELS_FILE)}
    todo = [row for row in retained if row["trace_id"] in human] if only_labeled else retained
    if limit is not None:
        todo = todo[:limit]
    done = {r["trace_id"] for r in read_jsonl(labels_path)}

    for row in todo:
        trace_id = row["trace_id"]
        if trace_id in done:
            continue
        section = section_of[row["section_id"]]
        if split is None:
            prompt = render_judge_prompt(template, rubric, section, row["item"])
            result = llm.call(JudgeVerdict, [{"role": "user", "content": prompt}])
            label = (
                to_label(trace_id, result.parsed, rubric.version, prompt_version)
                if result.parsed is not None
                else None
            )
            attempts, error = result.attempts, result.error
            latency, reported = result.latency_seconds, result.reported_model
        else:
            checks, attempts, error, latency, reported = _judge_by_dimension(
                llm, split, rubric, section, row["item"]
            )
            label = (
                checks_to_label(trace_id, checks, rubric.version, prompt_version)
                if checks is not None
                else None
            )
        record = JudgeRecord(
            trace_id=trace_id,
            run_id=run_id,
            judge_prompt_version=prompt_version,
            prompt_sha256=prompt_sha,
            rubric_version=rubric.version,
            model=config.judge.model,
            reported_model=reported,
            temperature=config.judge.temperature,
            latency_seconds=round(latency, 3),
            attempts=attempts,
            valid=label is not None,
            error=error,
            label=label,
        )
        append_jsonl(log_path, record.model_dump())
        if label is not None:
            append_jsonl(labels_path, label.model_dump())
            done.add(trace_id)
        failed = [name for name in DIMENSIONS if label is not None and getattr(label, name) == 0]
        log.info(
            "%s -> %s in %.1fs",
            trace_id,
            "no label" if label is None else ("pass" if not failed else "fail " + ",".join(failed)),
            record.latency_seconds,
        )

    summary = summarize(read_jsonl(labels_path), read_jsonl(log_path), retained, human)
    write_json(out_dir / "summary.json", {**summary, "finished": utc_now()})
    return summary
