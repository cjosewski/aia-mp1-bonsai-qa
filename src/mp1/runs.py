"""Helpers shared by the steps that read a run directory."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .sections import Section, pack_digest


def read_jsonl(path: Path) -> list[dict]:
    """Every record of a JSON Lines file; a missing file is an empty list."""
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def append_jsonl(path: Path, record: dict) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_jsonl(path: Path, records: list[dict]) -> None:
    """Replace a JSON Lines file in one step, so a crash cannot leave half of it."""
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    os.replace(temporary, path)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict | list) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def evidence_matches_run(run_dir: Path, sections: list[Section]) -> tuple[str, bool | None]:
    """Check that the configured section packs are the ones the run was generated from.

    Returns the packs' digest and True, or None when the run predates the digest.
    Raises when the packs differ: every later step reads the evidence the generator
    was given, or its checks and labels mean nothing.
    """
    digest = pack_digest(sections)
    recorded = read_json(run_dir / "run.json").get("sections_sha256")
    if recorded is None:
        return digest, None
    if recorded != digest:
        raise ValueError(
            f"run {run_dir.name} was generated from different section packs than the ones "
            "configured now; use the packs it was generated from"
        )
    return digest, True
