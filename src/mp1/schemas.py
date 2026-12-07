"""Pydantic models for every structured record in the pipeline.

The seven item fields and the six label dimensions keep the course brief's names.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# The six quality dimensions, in the brief's order (D1 to D6).
DIMENSIONS: tuple[str, ...] = (
    "answer_completeness",
    "safety_specificity",
    "tool_realism",
    "scope_appropriateness",
    "context_clarity",
    "tip_usefulness",
)
DIMENSION_IDS: dict[str, str] = {f"D{i}": name for i, name in enumerate(DIMENSIONS, start=1)}


def utc_now() -> str:
    """Current UTC time as an ISO 8601 string, to the second."""
    return datetime.now(UTC).isoformat(timespec="seconds")


class QAItem(BaseModel):
    """One generated help item: the brief's seven fields.

    Validation is the brief's schema rule set: non-empty strings, at least three
    steps, at least one tool and one tip, and safety_info present.
    """

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)
    equipment_problem: str = Field(min_length=1)
    tools_required: list[str] = Field(min_length=1)
    steps: list[str] = Field(min_length=3)
    safety_info: str = Field(min_length=1)
    tips: list[str] = Field(min_length=1)

    @field_validator("tools_required", "steps", "tips")
    @classmethod
    def _no_blank_entries(cls, value: list[str]) -> list[str]:
        if any(not entry.strip() for entry in value):
            raise ValueError("list entries must be non-empty strings")
        return value


class LabelRecord(BaseModel):
    """Six pass/fail labels for one item, from the human reviewer or the LLM judge."""

    model_config = ConfigDict(extra="forbid")

    trace_id: str = Field(min_length=1)
    labeler: Literal["human", "llm_judge"]
    answer_completeness: Literal[0, 1]
    safety_specificity: Literal[0, 1]
    tool_realism: Literal[0, 1]
    scope_appropriateness: Literal[0, 1]
    context_clarity: Literal[0, 1]
    tip_usefulness: Literal[0, 1]
    overall_pass: bool
    timestamp: str = Field(default_factory=utc_now)
    rubric_version: str | None = None
    judge_prompt_version: str | None = None
    # Why a dimension got its label, keyed by dimension name. Optional.
    reasons: dict[str, str] = Field(default_factory=dict)
    # Dimensions whose label was kept from a label under an earlier rubric that words
    # them the same, and that rubric's version. Empty when every label is new.
    carried: list[str] = Field(default_factory=list)
    carried_from: str | None = None

    @model_validator(mode="after")
    def _overall_matches_dimensions(self) -> LabelRecord:
        expected = all(getattr(self, name) == 1 for name in DIMENSIONS)
        if self.overall_pass != expected:
            raise ValueError("overall_pass must be true exactly when all six dimensions are 1")
        unknown = sorted(set(self.reasons) - set(DIMENSIONS))
        if unknown:
            raise ValueError(f"reasons name unknown dimensions: {', '.join(unknown)}")
        return self


class Attempt(BaseModel):
    """One model response for a slot, valid or not."""

    attempt: int
    raw_response: str | None = None
    finish_reason: str | None = None
    valid: bool = False
    errors: list[str] = Field(default_factory=list)
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    # Set when a judge prompt asks about one dimension per call.
    dimension: str | None = None


class GenerationRecord(BaseModel):
    """Step 1 log line: everything about one generation slot, including failures."""

    trace_id: str
    run_id: str
    slot: int
    category: str
    section_id: str
    source: str = ""
    variation: int = 0
    prompt_version: str
    prompt_sha256: str
    model: str
    reported_model: str | None = None
    temperature: float
    timestamp: str = Field(default_factory=utc_now)
    latency_seconds: float = 0.0
    attempts: list[Attempt] = Field(default_factory=list)
    first_attempt_valid: bool = False
    valid: bool = False
    error: str | None = None
    item: QAItem | None = None
    # Phase B: the checks and rewrites the item went through (see refine.py), the
    # item as first written, and the problems still open after the last check.
    refine_rounds: list[dict] = Field(default_factory=list)
    first_item: QAItem | None = None
    open_problems: list[str] = Field(default_factory=list)
