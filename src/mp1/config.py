"""Run configuration, read from a TOML file."""

from __future__ import annotations

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from .llm import LLMSettings


class RunSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Slots generated per category. The gate must keep at least 10 of them, so the
    # default leaves room for the items it drops.
    per_category: int = Field(default=16, ge=1)
    seed: int = 20261204
    categories_path: Path = Path("config/categories.toml")
    # Section packs, one per reference source. Every run draws on all of them.
    sections_paths: list[Path] = Field(
        default_factory=lambda: [Path("data/sections.jsonl")], min_length=1
    )
    gate_path: Path = Path("config/gate.toml")
    rubric_path: Path = Path("config/rubric.toml")
    # Items per category the human reviewer labels: 5 gives 25, the brief asks for 20.
    label_per_category: int = Field(default=5, ge=1)
    runs_dir: Path = Path("runs")


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generator: LLMSettings
    judge: LLMSettings | None = None
    run: RunSettings = Field(default_factory=RunSettings)


def load_config(path: Path) -> Config:
    return Config(**tomllib.loads(path.read_text(encoding="utf-8")))
