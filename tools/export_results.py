"""Copy the run results that go into the repository from runs/ (git-ignored) to results/.

runs/ holds everything a run wrote, including raw model responses for every attempt.
results/ holds what a reader needs to check the figures in the README: the items, the
gate's decisions, every human and judge label with its reasons, the per-item traces,
the metrics and the reviewer loop's record. Raw judge logs are left out for size.

No prompt text is stored in a run (only its version and hash), so no section text is
copied. The only source words in these files are the short phrases the judge and the
critic copied as evidence in their findings.

The script refuses to finish when a copied file names a local host, address, port or
user path, so nothing from the workstation reaches the repository.

    uv run python tools/export_results.py
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
OUT = ROOT / "results"

# The runs the README's figures come from. pilot-gen-v3 holds 25 of the 50 labeled
# items the judge was calibrated against.
RUN_IDS = ["baseline-001", "pilot-gen-v3", "corrected-001", "corrected-002"]

RUN_FILES = [
    "run.json",
    "plan.json",
    "generation.jsonl",
    "generation_summary.json",
    "items.jsonl",
    "gate.jsonl",
    "gate_report.json",
    "retained.jsonl",
    "labeling.json",
    "human_labels.jsonl",
    "human_labels_superseded.jsonl",
    "human_labels.old-criteria-20261207.jsonl",
    "traces.jsonl",
    "disagreements.jsonl",
    "metrics.json",
]
JUDGE_FILES = ["labels.jsonl", "run.json", "summary.json"]

# Addresses that only make sense on the machine that ran the models.
LOCAL = re.compile(r"127\.0\.0\.1|localhost|:\d{4,5}/v1", re.IGNORECASE)

# Names of the machines, user accounts and folders that must not be published (one per
# line). The list stays local: tools/local_identifiers.txt is ignored by Git, so the
# names it holds never reach the repository either.
IDENTIFIERS = ROOT / "tools" / "local_identifiers.txt"


def local_pattern() -> re.Pattern[str]:
    names = []
    if IDENTIFIERS.exists():
        names = [
            line.strip()
            for line in IDENTIFIERS.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        ]
    if not names:
        return LOCAL
    return re.compile(LOCAL.pattern + "|" + "|".join(map(re.escape, names)), re.IGNORECASE)


def copy(source: Path, target: Path, copied: list[Path]) -> None:
    if not source.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    copied.append(target)


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    copied: list[Path] = []
    for run_id in RUN_IDS:
        run_dir = RUNS / run_id
        if not run_dir.is_dir():
            print(f"missing run: {run_id}", file=sys.stderr)
            return 1
        for name in RUN_FILES:
            copy(run_dir / name, OUT / run_id / name, copied)
        judge_dir = run_dir / "judge"
        if judge_dir.is_dir():
            for version in sorted(p for p in judge_dir.iterdir() if p.is_dir()):
                for name in JUDGE_FILES:
                    copy(version / name, OUT / run_id / "judge" / version.name / name, copied)
    if not IDENTIFIERS.exists():
        print(f"warning: {IDENTIFIERS.relative_to(ROOT)} is missing; only addresses are checked")
    pattern = local_pattern()
    flagged = []
    for path in copied:
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in pattern.finditer(text):
            flagged.append(f"{path.relative_to(ROOT)}: {match.group(0)!r}")
            break
    if flagged:
        print("local details found; nothing should be committed until they are removed:")
        print("\n".join(flagged))
        return 1
    size = sum(p.stat().st_size for p in copied) / 1e6
    print(f"{len(copied)} files, {size:.1f} MB, in {OUT.relative_to(ROOT)}; no local details found")
    return 0


if __name__ == "__main__":
    sys.exit(main())
