"""Command line: one subcommand per pipeline step, each runnable on its own."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from pathlib import Path

from .analyze import TARGETS, analyze
from .config import load_config
from .gate import load_gate_config, run_gate
from .generate import Refiner, run_generation
from .judge import judge_dir, rescore_judge, run_judge
from .label import label_plan, label_status, run_labeling
from .llm import StructuredLLM
from .refine import load_critic
from .rubric import load_earlier, load_rubric
from .runs import read_jsonl
from .schemas import DIMENSION_IDS, DIMENSIONS
from .sections import (
    DEFAULT_CONTEXT_WORDS,
    Category,
    Section,
    build_pack,
    load_categories,
    load_source,
    read_packs,
    summarize,
    write_pack,
)


def _report_pack(
    pack: list[Section], categories: list[Category], out: Path, list_all: bool
) -> None:
    for row in summarize(pack, categories):
        if row["sections"]:
            print(json.dumps(row))
    print(f"wrote {len(pack)} sections ({sum(s.task_like for s in pack)} task-like) to {out}")
    if list_all:
        for section in pack:
            if section.task_like:
                print(f"{section.category}\t{section.kind}\t{section.words}\t{section.id}")


def _cmd_sections(args: argparse.Namespace) -> int:
    categories = load_categories(args.categories)
    source = load_source(args.categories)
    pack = build_pack(args.docs_root, categories, source, args.context_words)
    write_pack(pack, args.out)
    _report_pack(pack, categories, args.out, args.list)
    return 0


def _cmd_manual_sections(args: argparse.Namespace) -> int:
    from .manual import cut_manual, extract_lines, load_rules

    categories = load_categories(args.categories)
    rules = load_rules(args.rules)
    pack = cut_manual(extract_lines(args.pdf), rules, args.context_words)
    unknown = sorted({s.category for s in pack} - {c.id for c in categories})
    if unknown:
        raise SystemExit(f"{args.rules} names categories that do not exist: {', '.join(unknown)}")
    write_pack(pack, args.out)
    _report_pack(pack, categories, args.out, args.list)
    return 0


def _cmd_generate(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.per_category is not None:
        config.run.per_category = args.per_category
    categories = load_categories(config.run.categories_path)
    sections = read_packs(config.run.sections_paths)
    run_dir = config.run.runs_dir / args.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stderr),
            logging.FileHandler(run_dir / "step1.log", encoding="utf-8"),
        ],
    )
    refiner = None
    if args.critic is not None:
        if config.judge is None:
            raise SystemExit("cannot refine: the critic uses the [judge] model settings")
        gate_config, gate_sha = load_gate_config(config.run.gate_path)
        rubric, _ = load_rubric(config.run.rubric_path)
        critic_text = args.critic.read_bytes()
        # The critic runs on the judge's model settings, with its own output limit: a
        # list of problems for a whole item runs longer than one judge check.
        critic_settings = config.judge.model_copy(
            update={"max_tokens": args.critic_max_tokens or config.judge.max_tokens}
        )
        refiner = Refiner(
            critic=load_critic(args.critic),
            critic_version=args.critic.stem,
            critic_sha256=hashlib.sha256(critic_text.replace(b"\r\n", b"\n")).hexdigest(),
            critic_llm=StructuredLLM(critic_settings),
            critic_settings=critic_settings.model_dump(),
            gate=gate_config,
            gate_sha256=gate_sha,
            hazards=rubric.hazards,
            rounds=args.rounds,
        )
    summary = run_generation(
        config,
        categories,
        sections,
        args.prompt,
        args.run_id,
        StructuredLLM(config.generator),
        limit=args.limit,
        only_category=args.category,
        only_source=args.source,
        refiner=refiner,
    )
    print(json.dumps(summary, indent=2))
    return 0


def _cmd_gate(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    gate_config, gate_sha = load_gate_config(args.gate or config.run.gate_path)
    report = run_gate(
        config.run.runs_dir / args.run_id,
        read_packs(config.run.sections_paths),
        load_categories(config.run.categories_path),
        gate_config,
        gate_sha,
    )
    print(json.dumps(report, indent=2))
    print(
        f"gate {'passed' if report['gate_pass'] else 'FAILED'}: "
        f"{report['retained']} of {report['generated']} items retained",
        file=sys.stderr,
    )
    return 0 if report["gate_pass"] else 1


def _cmd_label(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    run_dir = config.run.runs_dir / args.run_id
    categories = load_categories(config.run.categories_path)
    per_category = args.per_category or config.run.label_per_category
    if args.status:
        retained = read_jsonl(run_dir / "retained.jsonl")
        plan = label_plan(retained, categories, per_category, config.run.seed)
        print(json.dumps(label_status(run_dir, plan), indent=2))
        return 0
    # Item text can hold characters a Windows console cannot print; show a mark instead.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    rubric_path = args.rubric or config.run.rubric_path
    rubric, rubric_sha = load_rubric(rubric_path)
    only = None
    if args.only:
        codes = [code.strip().upper() for code in args.only.split(",") if code.strip()]
        unknown = [code for code in codes if code not in DIMENSION_IDS]
        if unknown:
            raise SystemExit(f"cannot label: unknown dimension {', '.join(unknown)}; use D1 to D6")
        only = [DIMENSION_IDS[code] for code in codes]
    try:
        status = run_labeling(
            run_dir,
            read_packs(config.run.sections_paths),
            categories,
            rubric,
            rubric_sha,
            per_category,
            config.run.seed,
            redo=args.redo,
            allow_failed_gate=args.allow_failed_gate,
            only=only,
            revision=load_earlier(rubric_path, rubric) if only else None,
        )
    except ValueError as error:
        raise SystemExit(f"cannot label: {error}") from error
    print(json.dumps(status, indent=2))
    return 0


def _cmd_judge(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if config.judge is None:
        raise SystemExit(f"cannot judge: {args.config} has no [judge] table")
    rubric, rubric_sha = load_rubric(args.rubric or config.run.rubric_path)
    if not rubric.approved:  # checked again by run_judge; here so a refusal leaves no folder
        raise SystemExit(f"cannot judge: rubric {rubric.version} is not approved yet")
    if args.rescore:
        try:
            summary = rescore_judge(config, read_packs(config.run.sections_paths), rubric,
                                    args.prompt, args.run_id)
        except ValueError as error:
            raise SystemExit(f"cannot rescore: {error}") from error
        print(json.dumps(summary, indent=2))
        return 0
    out_dir = judge_dir(config.run.runs_dir / args.run_id, args.prompt.stem)
    out_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stderr),
            logging.FileHandler(out_dir / "step4.log", encoding="utf-8"),
        ],
    )
    try:
        summary = run_judge(
            config,
            read_packs(config.run.sections_paths),
            rubric,
            rubric_sha,
            args.prompt,
            args.run_id,
            StructuredLLM(config.judge),
            only_labeled=args.only_labeled,
            limit=args.limit,
        )
    except ValueError as error:
        raise SystemExit(f"cannot judge: {error}") from error
    print(json.dumps(summary, indent=2))
    return 0


def _agreement_table(run: dict) -> list[str]:
    """Human/judge agreement for each judge prompt version of one run, one line each."""
    found = {v: run["agreement"][v] for v in run["judge_versions"] if v in run["agreement"]}
    found = {version: agreed for version, agreed in found.items() if agreed["n"]}
    if not found:
        return []
    width = max(len("judge prompt"), *(len(version) for version in found))
    header = "  ".join(f"D{n}".rjust(4) for n in range(1, len(DIMENSIONS) + 1))
    lines = [
        f"{run['run_id']}: share of items where the judge gives the reviewer's label",
        f"  {'judge prompt'.ljust(width)}  items  {header}  lowest",
    ]
    for version, agreed in found.items():
        cells = "  ".join(
            f"{agreed['by_dimension'][name]['agreement']:.0%}".rjust(4) for name in DIMENSIONS
        )
        lowest = f"{agreed['min_agreement']:.0%}"
        if agreed["min_agreement"] < 1:
            lowest += f" {agreed['worst_dimension']}"
        verdict = "meets" if agreed["meets_target"] else "below"
        lines.append(
            f"  {version.ljust(width)}  {agreed['n']:5}  {cells}  "
            f"{lowest}, {verdict} the {TARGETS['agreement_min']:.0%} target"
        )
    return lines


def _cmd_analyze(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    try:
        result = analyze(
            config.run.runs_dir,
            load_categories(config.run.categories_path),
            args.baseline,
            args.corrected,
            args.judge,
            args.out,
            read_packs(config.run.sections_paths),
        )
    except ValueError as error:
        raise SystemExit(f"cannot analyze: {error}") from error
    comparison = result["comparison"]
    marks = {True: "pass", False: "FAIL", None: "open"}
    for check in comparison["checks"]:
        value = "-" if check["value"] is None else f"{check['value']:g}"
        print(f"{marks[check['pass']]:5} {check['check']}: {value} (target {check['target']})")
    judge = comparison["judge"] or "none yet"
    print(f"judge prompt: {judge}; comparison written to {args.out / 'comparison.json'}")
    for side, covered in comparison["judge_coverage"].items():
        if covered and not covered["complete"]:
            print(
                f"{judge} has labeled {covered['labeled']} of {covered['retained']} gated items "
                f"of the {side} run: its pass rates stay open until it has labeled all of them"
            )
    for run in result["metrics"].values():
        for line in _agreement_table(run):
            print(line)
    if args.no_charts:
        return 0
    try:
        from .charts import draw_charts
    except ImportError:
        print("charts skipped: Matplotlib is not installed (uv sync --extra analysis)")
        return 0
    charts = draw_charts(result, args.charts)
    print(f"charts written to {args.charts}: {', '.join(charts['written']) or 'none'}")
    if charts["skipped"]:
        print(f"charts waiting for labels: {', '.join(charts['skipped'])}")
    return 0


def _cmd_curate(args: argparse.Namespace) -> int:
    from .curate import book_sections, curate_source, load_overrides, summarize, write_curation
    from .sections import write_pack
    from .taxonomy import load_taxonomy

    taxonomy = load_taxonomy(args.taxonomy)
    source = taxonomy.sources[args.source]
    out = args.out or Path("curation") / f"{source.id}-{source.edition}"
    overrides = load_overrides(args.overrides or out / "overrides.toml")
    passages = curate_source(args.book, taxonomy, args.source, overrides)
    summary = summarize(passages, taxonomy, args.projection)
    write_curation(passages, summary, source, out)
    pack = book_sections(passages, taxonomy, args.projection)
    write_pack(pack, out / "sections.jsonl")
    print(json.dumps({k: summary[k] for k in ("passages", "curated", "excluded", "words")}))
    for aspect, counts in summary["by_aspect"].items():
        print(f"{aspect}\t" + "  ".join(f"{k.split('.', 1)[1]}={v}" for k, v in sorted(counts.items())))
    print(f"procedures by {args.projection} category: "
          + json.dumps(summary[f"procedures_by_{args.projection}_category"]))
    print(f"wrote {len(passages)} passages and a pack of {len(pack)} sections "
          f"({sum(s.task_like for s in pack)} task-like) to {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mp1", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    sections = commands.add_parser("sections", help="cut the docs into a section pack")
    sections.add_argument("--docs-root", type=Path, default=Path("data/docs"))
    sections.add_argument("--categories", type=Path, default=Path("config/categories.toml"))
    sections.add_argument("--out", type=Path, default=Path("data/sections.jsonl"))
    sections.add_argument("--context-words", type=int, default=DEFAULT_CONTEXT_WORDS)
    sections.add_argument("--list", action="store_true", help="print every task-like section")
    sections.set_defaults(handler=_cmd_sections)

    manual = commands.add_parser(
        "manual-sections", help="cut the PDF manual into a section pack (needs the pdf extra)"
    )
    manual.add_argument("--pdf", type=Path, required=True)
    manual.add_argument("--rules", type=Path, default=Path("config/manual.toml"))
    manual.add_argument("--categories", type=Path, default=Path("config/categories.toml"))
    manual.add_argument("--out", type=Path, default=Path("data/sections_manual.jsonl"))
    manual.add_argument("--context-words", type=int, default=DEFAULT_CONTEXT_WORDS)
    manual.add_argument("--list", action="store_true", help="print every task-like section")
    manual.set_defaults(handler=_cmd_manual_sections)

    curate = commands.add_parser(
        "curate", help="cut a book edition into passages labeled from the taxonomy (first pass)"
    )
    curate.add_argument("--book", type=Path, required=True, help="the book's git checkout")
    curate.add_argument("--taxonomy", type=Path, default=Path("config/taxonomy.toml"))
    curate.add_argument("--source", default="bonsai-book")
    curate.add_argument("--projection", default="mp1-v1")
    curate.add_argument("--out", type=Path, help="default: curation/<source>-<edition>")
    curate.add_argument("--overrides", type=Path, help="default: <out>/overrides.toml")
    curate.set_defaults(handler=_cmd_curate)

    generate = commands.add_parser("generate", help="Step 1: generate items")
    generate.add_argument("--config", type=Path, default=Path("config.toml"))
    generate.add_argument("--run-id", required=True)
    generate.add_argument("--prompt", type=Path, required=True)
    generate.add_argument("--per-category", type=int, help="override run.per_category")
    generate.add_argument("--limit", type=int, help="only the first N slots (for a trial)")
    generate.add_argument("--category", help="only this category's slots")
    generate.add_argument("--source", help="only slots whose section comes from this source")
    generate.add_argument(
        "--critic",
        type=Path,
        help="Phase B: check each item with this critic prompt and have it rewritten",
    )
    generate.add_argument(
        "--rounds", type=int, default=2, help="rewrites allowed per item with --critic"
    )
    generate.add_argument(
        "--critic-max-tokens",
        type=int,
        help="output limit for each critic call (default: the judge's max_tokens)",
    )
    generate.set_defaults(handler=_cmd_generate)

    gate = commands.add_parser("gate", help="Step 2: gate a generation run")
    gate.add_argument("--config", type=Path, default=Path("config.toml"))
    gate.add_argument("--run-id", required=True)
    gate.add_argument("--gate", type=Path, help="gate settings (default: run.gate_path)")
    gate.set_defaults(handler=_cmd_gate)

    label = commands.add_parser("label", help="Step 3: label the gated items by hand")
    label.add_argument("--config", type=Path, default=Path("config.toml"))
    label.add_argument("--run-id", required=True)
    label.add_argument("--per-category", type=int, help="override run.label_per_category")
    label.add_argument("--redo", metavar="TRACE_ID", help="label one item again")
    label.add_argument("--status", action="store_true", help="show progress and stop")
    label.add_argument("--rubric", type=Path, help="rubric file (default: run.rubric_path)")
    label.add_argument(
        "--allow-failed-gate", action="store_true", help="label a trial run the gate did not pass"
    )
    label.add_argument(
        "--only",
        metavar="D4[,D2]",
        help="ask only these dimensions and keep the others from the label under the "
        "rubric this one revises",
    )
    label.set_defaults(handler=_cmd_label)

    judge = commands.add_parser("judge", help="Step 4: label the gated items with the LLM judge")
    judge.add_argument("--config", type=Path, default=Path("config.toml"))
    judge.add_argument("--run-id", required=True)
    judge.add_argument("--prompt", type=Path, required=True)
    judge.add_argument("--rubric", type=Path, help="rubric file (default: run.rubric_path)")
    judge.add_argument(
        "--only-labeled", action="store_true", help="only the items the human has labeled"
    )
    judge.add_argument("--limit", type=int, help="only the first N items (for a trial)")
    judge.add_argument("--rescore", action="store_true",
                       help="apply the current code checks again to a finished run, from its log")
    judge.set_defaults(handler=_cmd_judge)

    analysis = commands.add_parser("analyze", help="Step 5: metrics, traces and charts")
    analysis.add_argument("--config", type=Path, default=Path("config.toml"))
    analysis.add_argument("--baseline", required=True, help="run id of the baseline run")
    analysis.add_argument("--corrected", help="run id of the corrected run, once there is one")
    analysis.add_argument(
        "--judge",
        help="judge prompt version to trust (default: the newest that labeled the whole baseline)",
    )
    analysis.add_argument("--out", type=Path, default=Path("analysis"))
    analysis.add_argument("--charts", type=Path, default=Path("visualizations"))
    analysis.add_argument("--no-charts", action="store_true")
    analysis.set_defaults(handler=_cmd_analyze)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
