"""Step 1: generate items from one prompt, parameterized by category and section.

Every slot is logged to generation.jsonl whether it worked or not; valid items also
go to items.jsonl. A run can be resumed or extended, and its slot plan depends only
on the seed and the section packs, so a baseline and a corrected run share the plan.
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import statistics
from pathlib import Path
from string import Template

from pydantic import BaseModel, ConfigDict, Field

from .config import Config
from .gate import GateConfig
from .llm import StructuredLLM
from .refine import CriticPrompt, refine_item
from .schemas import GenerationRecord, QAItem, utc_now
from .sections import Category, Section, pack_digest

log = logging.getLogger("mp1.generate")


class Refiner(BaseModel):
    """What Phase B's check-and-rewrite loop needs, and what it adds to a run's identity."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    critic: CriticPrompt
    critic_version: str
    critic_sha256: str
    critic_llm: StructuredLLM
    critic_settings: dict
    gate: GateConfig
    gate_sha256: str
    hazards: list[str]
    rounds: int = Field(ge=1)

    def identity(self) -> dict[str, object]:
        return {
            "critic_version": self.critic_version,
            "critic_sha256": self.critic_sha256,
            "critic_model": self.critic_settings.get("model"),
            "critic_temperature": self.critic_settings.get("temperature"),
            "critic_max_tokens": self.critic_settings.get("max_tokens"),
            "refine_rounds": self.rounds,
            "gate_sha256": self.gate_sha256,
            "hazards": self.hazards,
        }


REFINE_KEYS = (
    "critic_version",
    "critic_sha256",
    "critic_model",
    "critic_temperature",
    "critic_max_tokens",
    "refine_rounds",
    "gate_sha256",
    "hazards",
)


class Slot(BaseModel):
    slot: int
    category: str
    section_id: str
    source: str = ""
    variation: int = 0  # 0 = first question from this section, 1 = second, ...


def build_plan(
    sections: list[Section], categories: list[Category], per_category: int, seed: int
) -> list[Slot]:
    """Deterministic slot plan, interleaved by category.

    Each category gets per_category slots. Sections are used once each, in a seeded
    order; if a category has fewer task-like sections than slots, its richest
    sections are reused with a higher variation number. A plan for a larger
    per_category starts with the plan for a smaller one, so a run can be extended.
    """
    by_id = {s.id: s for s in sections}
    per_category_slots: list[list[tuple[str, int]]] = []
    for category in categories:
        pool = sorted(
            (s for s in sections if s.category == category.id and s.task_like),
            key=lambda s: s.id,
        )
        if not pool:
            raise ValueError(f"category {category.id} has no task-like sections")
        random.Random(f"{seed}:{category.id}").shuffle(pool)
        chosen: list[tuple[str, int]] = [(s.id, 0) for s in pool[:per_category]]
        reuse = sorted(pool, key=lambda s: (not s.rich, -s.words, s.id))
        variation = 1
        while len(chosen) < per_category:
            for section in reuse:
                if len(chosen) == per_category:
                    break
                chosen.append((section.id, variation))
            variation += 1
        per_category_slots.append(chosen)
    plan: list[Slot] = []
    for index in range(per_category):
        for category, chosen in zip(categories, per_category_slots):
            section_id, variation = chosen[index]
            plan.append(
                Slot(
                    slot=len(plan),
                    category=category.id,
                    section_id=section_id,
                    source=by_id[section_id].source,
                    variation=variation,
                )
            )
    return plan


def render_prompt(
    template: str, category: Category, section: Section, earlier_questions: list[str]
) -> str:
    """Fill one prompt template for one slot.

    The setup line comes from the section's source, so an item is always written for
    the software version its evidence describes.
    """
    context = ""
    if section.context:
        lead = (
            "Curation notes for this passage (its starting state, the risks the source names "
            "for it, and the chapter's panel references):"
            if section.aspect
            else "Other sections of the same page, for context:"
        )
        context = f"{lead}\n\n<page_context>\n{section.context}\n</page_context>\n"
    earlier = ""
    if earlier_questions:
        listed = "\n".join(f"- {q}" for q in earlier_questions)
        earlier = (
            "Questions already written from this section; ask about a different task or "
            f"situation:\n{listed}\n"
        )
    rendered = Template(template).substitute(
        setup=section.setup,
        category_name=category.name,
        category_description=category.description,
        section_title=" > ".join(section.heading_path),
        section_page=section.page,
        section_source=section.source,
        section_text=section.text,
        page_context=context,
        earlier_questions=earlier,
    )
    return re.sub(r"\n{3,}", "\n\n", rendered)


def _read_records(path: Path) -> list[GenerationRecord]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as handle:
        return [GenerationRecord(**json.loads(line)) for line in handle if line.strip()]


def _append(path: Path, payload: str) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(payload + "\n")


def summarize(records: list[GenerationRecord], planned: int) -> dict[str, object]:
    done = len(records)
    first_valid = sum(r.first_attempt_valid for r in records)
    valid = sum(r.valid for r in records)
    latencies = [r.latency_seconds for r in records if r.attempts]
    by_category: dict[str, int] = {}
    by_source: dict[str, int] = {}
    for record in records:
        if record.valid:
            by_category[record.category] = by_category.get(record.category, 0) + 1
            by_source[record.source] = by_source.get(record.source, 0) + 1
    return {
        "planned_slots": planned,
        "completed_slots": done,
        "first_attempt_valid": first_valid,
        "first_attempt_valid_rate": round(first_valid / done, 4) if done else None,
        "valid_after_retries": valid,
        "recovered_by_retry": valid - first_valid,
        "schema_failures": sum((not r.valid) and r.error is None for r in records),
        "transport_failures": sum(r.error is not None for r in records),
        "valid_by_category": by_category,
        "valid_by_source": by_source,
        "median_latency_seconds": round(statistics.median(latencies), 2) if latencies else None,
    }


def run_generation(
    config: Config,
    categories: list[Category],
    sections: list[Section],
    prompt_path: Path,
    run_id: str,
    llm: StructuredLLM,
    limit: int | None = None,
    only_category: str | None = None,
    only_source: str | None = None,
    refiner: Refiner | None = None,
) -> dict[str, object]:
    """Generate every slot of the plan that has no record yet. Returns the summary.

    With a refiner, each valid item is checked against its source and rewritten until
    it comes through clean or the rounds run out (Phase B, see refine.py).

    limit, only_category and only_source pick which of the planned slots this call
    works on; they never change which section a slot uses.
    """
    template = prompt_path.read_text(encoding="utf-8")
    prompt_sha = hashlib.sha256(template.encode("utf-8")).hexdigest()
    prompt_version = prompt_path.stem
    by_id = {s.id: s for s in sections}
    category_by_id = {c.id: c for c in categories}
    if only_category and only_category not in category_by_id:
        raise ValueError(f"unknown category {only_category}")
    if only_source and only_source not in {s.source for s in sections}:
        raise ValueError(f"unknown source {only_source}")

    run_dir = config.run.runs_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = run_dir / "run.json"
    # What must stay the same for the items of one run to be comparable.
    identity = {
        "run_id": run_id,
        "step": "generate",
        "prompt_version": prompt_version,
        "prompt_sha256": prompt_sha,
        "model": config.generator.model,
        "temperature": config.generator.temperature,
        "mode": config.generator.mode,
        "max_tokens": config.generator.max_tokens,
        "max_attempts": config.generator.max_attempts,
        "seed": config.run.seed,
        "sections_sha256": pack_digest(sections),
    }
    if refiner is not None:
        identity.update(refiner.identity())
    per_category = config.run.per_category
    started = utc_now()
    if manifest_path.is_file():
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        changed = [k for k, v in identity.items() if previous.get(k) != v]
        # A run made with the rewrite loop cannot be carried on without it.
        changed += [k for k in REFINE_KEYS if k in previous and k not in identity]
        if changed:
            raise ValueError(
                f"run {run_id} already exists with different {', '.join(changed)}; "
                "use a new run id so runs stay comparable"
            )
        per_category = max(per_category, int(previous.get("per_category", 0)))
        started = previous.get("started", started)

    full_plan = build_plan(sections, categories, per_category, config.run.seed)
    task_like = [s for s in sections if s.task_like]
    manifest = {
        **identity,
        "per_category": per_category,
        "sources": {
            source: sum(s.source == source for s in task_like)
            for source in sorted({s.source for s in sections})
        },
        "setups": sorted({s.setup for s in task_like}),
        "started": started,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (run_dir / "plan.json").write_text(
        json.dumps([slot.model_dump() for slot in full_plan], indent=2) + "\n", encoding="utf-8"
    )

    plan = build_plan(sections, categories, config.run.per_category, config.run.seed)
    if only_category:
        plan = [slot for slot in plan if slot.category == only_category]
    if only_source:
        plan = [slot for slot in plan if slot.source == only_source]
    if limit is not None:
        plan = plan[:limit]

    records_path = run_dir / "generation.jsonl"
    items_path = run_dir / "items.jsonl"
    records = _read_records(records_path)
    done = {r.slot for r in records}
    questions: dict[str, list[str]] = {}
    for record in records:
        if record.item:
            questions.setdefault(record.section_id, []).append(record.item.question)

    for slot in plan:
        if slot.slot in done:
            continue
        section = by_id[slot.section_id]
        category = category_by_id[slot.category]
        earlier = questions.get(section.id, []) if slot.variation else []
        prompt = render_prompt(template, category, section, earlier)
        result = llm.call(QAItem, [{"role": "user", "content": prompt}])
        final, rounds, still_open = result.parsed, [], []
        if refiner is not None and result.parsed is not None:
            final, history, still_open = refine_item(
                result.parsed,
                prompt,
                section,
                refiner.gate,
                refiner.hazards,
                llm,
                refiner.critic_llm,
                refiner.critic,
                refiner.rounds,
            )
            rounds = [step.model_dump() for step in history]
        record = GenerationRecord(
            trace_id=f"{run_id}-{slot.slot:03d}",
            run_id=run_id,
            slot=slot.slot,
            category=slot.category,
            section_id=slot.section_id,
            source=section.source,
            variation=slot.variation,
            prompt_version=prompt_version,
            prompt_sha256=prompt_sha,
            model=config.generator.model,
            reported_model=result.reported_model,
            temperature=config.generator.temperature,
            latency_seconds=result.latency_seconds,
            attempts=result.attempts,
            first_attempt_valid=result.first_attempt_valid,
            valid=result.valid,
            error=result.error,
            item=final,
            refine_rounds=rounds,
            first_item=result.parsed if refiner is not None else None,
            open_problems=still_open,
        )
        _append(records_path, record.model_dump_json())
        records.append(record)
        if record.item:
            questions.setdefault(section.id, []).append(record.item.question)
            _append(
                items_path,
                json.dumps(
                    {
                        "trace_id": record.trace_id,
                        "run_id": run_id,
                        "category": record.category,
                        "section_id": record.section_id,
                        "source": record.source,
                        "prompt_version": prompt_version,
                        "model": record.model,
                        "timestamp": record.timestamp,
                        "item": record.item.model_dump(),
                    },
                    ensure_ascii=False,
                ),
            )
        status = "valid" if record.valid else ("error" if record.error else "invalid")
        checked = ""
        if rounds:
            rewrites = sum(bool(step["rewrite_attempts"]) for step in rounds)
            left = f", {len(still_open)} problem(s) left" if still_open else ", clean"
            checked = f"; {rewrites} rewrite(s){left}"
        log.info(
            "slot %03d %s %s -> %s in %.1fs (%d attempt%s%s)",
            slot.slot,
            slot.category,
            slot.section_id,
            status,
            record.latency_seconds + sum(step["latency_seconds"] for step in rounds),
            len(record.attempts),
            "" if len(record.attempts) == 1 else "s",
            checked,
        )

    summary = summarize(sorted(records, key=lambda r: r.slot), len(full_plan))
    (run_dir / "generation_summary.json").write_text(
        json.dumps({**summary, "finished": utc_now()}, indent=2) + "\n", encoding="utf-8"
    )
    return summary
