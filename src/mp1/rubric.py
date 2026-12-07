"""The six dimensions as the human reviewer and the LLM judge apply them.

Both read the same anchors from one file, so a disagreement between them is about
the item and not about two wordings of the rule.
"""

from __future__ import annotations

import hashlib
import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .schemas import DIMENSION_IDS


class Dimension(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str  # D1 to D6
    id: str  # the label record's field name
    name: str
    anchor: str = Field(min_length=1)


class Rubric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str
    # False until the anchors are agreed. No label is collected under a draft rubric.
    approved: bool = False
    evidence: str = Field(min_length=1)
    hazards: list[str] = Field(default_factory=list)
    # The file of the rubric this one revises, next to this file. Labels made under it
    # keep their verdicts on every dimension the revision leaves unchanged.
    revises: str | None = None
    dimensions: list[Dimension] = Field(alias="dimension")

    @model_validator(mode="after")
    def _six_dimensions_in_order(self) -> Rubric:
        found = [(d.code, d.id) for d in self.dimensions]
        if found != list(DIMENSION_IDS.items()):
            raise ValueError("the rubric must define D1 to D6, in order, with the brief's names")
        return self


def load_rubric(path: Path) -> tuple[Rubric, str]:
    """The rubric and the SHA-256 of the file it came from."""
    raw = path.read_bytes()
    rubric = Rubric(**tomllib.loads(raw.decode("utf-8")))
    return rubric, hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def unchanged_dimensions(new: Rubric, old: Rubric) -> set[str]:
    """The dimensions a label under the old rubric still answers under the new one.

    A dimension carries over when its anchor is word for word the same and so is
    everything else the reviewer reads for it: the evidence rule for all six, and the
    hazard list for D2.
    """
    if new.evidence != old.evidence:
        return set()
    old_anchor = {d.id: d.anchor for d in old.dimensions}
    same = {d.id for d in new.dimensions if old_anchor.get(d.id) == d.anchor}
    if new.hazards != old.hazards:
        same.discard("safety_specificity")
    return same


def load_earlier(path: Path, rubric: Rubric) -> tuple[Rubric, str] | None:
    """The rubric that the one at path revises, if it names one."""
    if rubric.revises is None:
        return None
    return load_rubric(path.parent / rubric.revises)
