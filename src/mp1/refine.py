"""Phase B: check each generated item against its source and have it rewritten.

After the generator writes an item, two checkers read it.

- The code checks everything it can decide by itself: the gate's per-item checks,
  and whether every entry of tools_required is named in the source.
- A critic, an LLM with its own prompt, reads the item against the source and lists
  statements that are invented or contradict it, actions of the section the steps
  leave out, and a safety note whose risk comes from neither the source nor the
  hazard list.

When either finds a problem, the generator gets its item back with the problems
listed and writes the whole item again. This repeats for a set number of rounds.
An item that still has problems after the last round is kept as it is, with its
problems on record, so the run is not cleaned up by dropping what the loop could not
fix.

The critic is not the judge. It has a prompt of its own, fixed before the corrected
run, and the judge that scores the run never sees the loop or its findings. The
reviewer's labels, which neither the critic nor the judge sees, are the independent
measure of the result.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from string import Template

from pydantic import BaseModel, ConfigDict, Field

from .gate import GateConfig, check_item
from .judge import _plain, _words, render_item
from .llm import StructuredLLM
from .schemas import Attempt, QAItem
from .sections import Section

# Messages the generator reads for a failed gate check, keyed by check name.
GATE_MESSAGES = {
    "d1_answer_length": "The answer is too short: write at least {min_answer_words} words.",
    "d1_step_detail": "A step is too short: give each step at least {min_step_words} words.",
    "d2_safety_length": "The safety note is too short: write at least {min_safety_chars} characters.",
    "d2_generic_safety": "The safety note is generic: name what goes wrong in these steps.",
    "d3_out_of_scope_tools": "tools_required names a tool from outside Bonsai's scope.",
    "d3_hotkeys_in_evidence": "The item gives a keyboard shortcut the source does not give.",
    "d4_hedging": "The item hedges about what the software has (may, might, possibly).",
    "d5_question_form": "The question is not a full question ending in a question mark.",
    "d5_addresses_problem": "The steps and answer do not address the question asked.",
    "d6_specific_tip": "No tip is specific to this task.",
    "d6_tip_not_step": "The tips repeat the steps.",
}

# Entries of tools_required that name the product, not a control. They are not
# looked up in the source.
_PRODUCT = re.compile(
    r"(blender|bonsai)( bim)?( add-?on| addon| extension)?( v?\d[\w.-]*)?", re.IGNORECASE
)


class Critique(BaseModel):
    """The critic's answer for one item."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    problems: list[str] = Field(default_factory=list)
    passed: bool


class CriticPrompt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template: str = Field(min_length=1)
    revise: str = Field(min_length=1)


class Round(BaseModel):
    """One check of an item, and the rewrite it led to, if any."""

    round: int
    code_problems: list[str] = Field(default_factory=list)
    critic_problems: list[str] = Field(default_factory=list)
    critic_error: str | None = None
    critic_attempts: list[Attempt] = Field(default_factory=list)
    rewrite_attempts: list[Attempt] = Field(default_factory=list)
    rewrite_error: str | None = None
    latency_seconds: float = 0.0
    item_before: QAItem


def load_critic(path: Path) -> CriticPrompt:
    import tomllib

    return CriticPrompt(**tomllib.loads(path.read_text(encoding="utf-8")))


def tool_named_in_source(tool: str, evidence: str) -> bool:
    """Whether a tools_required entry names something the source names.

    Four fifths of the entry's words must stand in the source, so "Create Wall tool"
    matches a source that says "the Create Wall tool" and a name the source never uses
    does not.
    """
    if _PRODUCT.fullmatch(_plain(tool)):
        return True
    words = [w for w in _words(tool) if len(w) > 1]
    if not words:
        return True
    source = set(_words(evidence))
    return sum(w in source for w in words) >= 0.8 * len(words)


def code_problems(item: QAItem, section: Section, gate: GateConfig) -> list[str]:
    """What the code finds wrong with an item, in words the generator can act on."""
    settings = gate.model_dump()
    problems = [
        GATE_MESSAGES[name].format(**settings)
        for name, passed in check_item(item, section.evidence, gate).items()
        if not passed and name in GATE_MESSAGES
    ]
    problems += [
        f'tools_required names "{tool}", which the source does not name: use the '
        "source's own name for the control, or remove it."
        for tool in item.tools_required
        if not tool_named_in_source(tool, section.evidence)
    ]
    return problems


def render_critic_prompt(
    critic: CriticPrompt, section: Section, item: QAItem, hazards: list[str]
) -> str:
    context = f"<page_context>\n{section.context}\n</page_context>" if section.context else ""
    return Template(critic.template).substitute(
        setup=section.setup,
        section_title=section.title,
        section_text=section.text,
        page_context=context,
        hazards="; ".join(hazards),
        item=render_item(item.model_dump()),
    )


def refine_item(
    item: QAItem,
    first_prompt: str,
    section: Section,
    gate: GateConfig,
    hazards: list[str],
    generator: StructuredLLM,
    critic_llm: StructuredLLM,
    critic: CriticPrompt,
    rounds: int,
) -> tuple[QAItem, list[Round], list[str]]:
    """Check and rewrite an item up to rounds times.

    Returns the final item, the rounds, and the problems still open after the last
    check (empty when the item came through clean).
    """
    history: list[Round] = []
    for number in range(1, rounds + 2):
        started = time.monotonic()
        found_by_code = code_problems(item, section, gate)
        result = critic_llm.call(
            Critique,
            [{"role": "user", "content": render_critic_prompt(critic, section, item, hazards)}],
        )
        found_by_critic = result.parsed.problems if result.parsed else []
        if result.parsed and result.parsed.passed and not result.parsed.problems:
            found_by_critic = []
        step = Round(
            round=number,
            code_problems=found_by_code,
            critic_problems=found_by_critic,
            critic_error=None if result.parsed else (result.error or "no valid answer"),
            critic_attempts=result.attempts,
            item_before=item,
        )
        problems = found_by_code + found_by_critic
        # A review that never came back is not a clean review: the item keeps it as an
        # open problem, so the run cannot count it as checked (corrected-001 did).
        unchecked = (
            []
            if result.parsed
            else [f"Review incomplete: the critic gave no answer ({step.critic_error})."]
        )
        if not problems or number > rounds:
            step.latency_seconds = time.monotonic() - started
            history.append(step)
            return item, history, problems + unchecked
        listed = "\n".join(f"- {problem}" for problem in problems)
        request = Template(critic.revise).substitute(problems=listed)
        rewrite = generator.call(
            QAItem,
            [
                {"role": "user", "content": first_prompt},
                {"role": "assistant", "content": json.dumps(item.model_dump(), ensure_ascii=False)},
                {"role": "user", "content": request},
            ],
        )
        step.rewrite_attempts = rewrite.attempts
        step.latency_seconds = time.monotonic() - started
        history.append(step)
        if rewrite.parsed is None:
            step.rewrite_error = rewrite.error or "no valid answer"
            return item, history, problems + unchecked
        item = rewrite.parsed
    return item, history, problems  # not reached
