"""Curation, first pass: cut a book edition into passages and label them from the taxonomy.

A passage is one `##` section of a chapter; the text before the first `##` becomes an
`intro` passage. The book is read from its git repository at the commit the taxonomy
pins, so the passages can always be traced back to their exact text.

Every label here is a draft. Aspect and difficulty come from the source's defaults,
content type from the section heading, and subjects from the chapter's suggestions;
starting state, risks and controls are extracted from the text. Chad checks each
passage (docs/TAXONOMY.md), and his corrections are recorded on top of this pass.
"""

from __future__ import annotations

import csv
import json
import re
import subprocess
import tomllib
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .sections import Section
from .taxonomy import Source, Taxonomy

# A chapter is `NN-slug.md`, or (from v1.3) a folder `NN-slug/` holding `index.md` and its
# sub-chapters `K-slug.md`. `index.md` keeps the chapter's v1 passage IDs.
PART_DIR = re.compile(
    r"^docs/part-(\d+)-[^/]+/(\d\d)-([^/]+?)(?:\.md|/index\.md|/(\d+)-([^/]+)\.md)$"
)
PART_INDEX = re.compile(r"^docs/part-(\d+)-[^/]+/index\.md$")
NUMBERED_STEP = re.compile(r"^\s*\d+\.\s")
FENCE = re.compile(r"^\s*(```|~~~)")
SNIPPET = re.compile(r"^\s*--8<--")
IMAGE = re.compile(r"^\s*!\[[^\]]*\]\([^)]*\)(\{[^}]*\})?\s*$")
LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
HOTKEY = re.compile(r"\+\+([A-Za-z0-9_\-]+(?:\+[A-Za-z0-9_\-]+)*)\+\+")
BOLD = re.compile(r"\*\*([^*]+?)\*\*")
MENU_PATH = re.compile(r"\*([^*\n]*›[^*\n]*)\*")
ADMONITION = re.compile(r'^!!!\s+(warning|danger|caution)\b(?:\s+"([^"]*)")?', re.IGNORECASE)
START_FILE = re.compile(r"If you're starting here, open \[`([^`]+)`\]")
LINKED_IFC = re.compile(r"\[`([^`/]+\.ifc)`\]")
DEFINITION_TERM = re.compile(r"^\*\*(.+?)\*\*\s*$")

TROUBLESHOOTING_HEADINGS = (
    "common problems",
    "what can go wrong",
    "when installation goes wrong",
    "when bonsai shows",
)
EXCLUDED_HEADINGS = ("checkpoint", "next", "summary", "part 1 complete")


@dataclass
class Passage:
    id: str
    source: str
    edition: str
    commit: str
    part: int
    part_title: str
    chapter: int
    chapter_slug: str
    chapter_title: str
    section: str
    section_slug: str
    path: str
    aspect: str
    subjects: list[str]
    content_type: str
    difficulty: str
    software: list[str]
    taxonomy_version: str
    setup: str
    text: str
    words: int
    steps: int
    starting_state: dict
    risks: list[dict] = field(default_factory=list)
    controls: list[str] = field(default_factory=list)
    review: dict = field(default_factory=dict)
    subchapter: int = 0


def slug(text: str) -> str:
    text = re.sub(r"\{[^}]*\}", "", text)
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"


def hotkey(match: re.Match) -> str:
    return "+".join(part.capitalize() if len(part) > 1 else part.upper()
                    for part in match.group(1).split("+"))


def clean_line(line: str) -> str:
    line = HOTKEY.sub(hotkey, line)
    return LINK.sub(r"\1", line)


FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
HTML_COMMENT = re.compile(r"<!--.*?-->\n?", re.DOTALL)
TESTED_ON = re.compile(r'<div class="tested-on"[^>]*>.*?</div>\n?', re.DOTALL)


def strip_page_furniture(markdown: str) -> str:
    """Drop what isn't the book's text: YAML front matter (from v1.3, the screenshot
    recipes), HTML comments, and the "Tested on" block (a snippet include in v1, inline in
    the v1.3 chapter folders)."""
    markdown = FRONT_MATTER.sub("", markdown.replace("\r\n", "\n"), count=1)
    return TESTED_ON.sub("", HTML_COMMENT.sub("", markdown))


def split_sections(markdown: str) -> tuple[str, str, list[tuple[str, list[str]]]]:
    """The chapter title, the intro and each `##` section, ignoring headings in code."""
    markdown = strip_page_furniture(markdown)
    title = ""
    intro: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    in_code = False
    for line in markdown.splitlines():
        if FENCE.match(line):
            in_code = not in_code
        if not in_code:
            if SNIPPET.match(line) or IMAGE.match(line):
                continue
            if line.startswith("# ") and not title:
                title = line[2:].strip()
                continue
            if line.startswith("## "):
                sections.append((line[3:].strip(), []))
                continue
        (sections[-1][1] if sections else intro).append(line)
    return title, "\n".join(intro).strip(), sections


def count_steps(lines: list[str]) -> int:
    in_code = False
    steps = 0
    for line in lines:
        if FENCE.match(line):
            in_code = not in_code
        elif not in_code and NUMBERED_STEP.match(line):
            steps += 1
    return steps


def content_type(heading: str, steps: int, chapter: int) -> str:
    lowered = re.sub(r"\{[^}]*\}", "", heading).strip().lower()
    if lowered.startswith(EXCLUDED_HEADINGS):
        return "type.excluded"
    if lowered.startswith(TROUBLESHOOTING_HEADINGS):
        return "type.troubleshooting"
    if "in full" in lowered:
        return "type.reference"
    if lowered.startswith("concepts") or chapter == 1:
        return "type.concept"
    if steps:
        return "type.procedure"
    return "type.concept"


def extract_controls(text: str) -> list[str]:
    found: list[str] = []
    for pattern in (MENU_PATH, BOLD):
        for match in pattern.finditer(text):
            value = match.group(1).strip()
            if value and len(value.split()) <= 6 and value not in found:
                found.append(value)
    return found


LEAD_BOLD = re.compile(r"^\s*(?:\d+\.|[-*])\s+\*\*(.+?)\*\*")
PROBLEM_COLUMNS = ("symptom", "problem", "warning", "error")
# "**The corner flickers.** Two walls occupy…": a paragraph led by a bold sentence (v1.3).
LEAD_BOLD_PARAGRAPH = re.compile(r"^\*\*(.+?[.?!])\*\*\s+\S")


def extract_problems(lines: list[str], heading: str = "") -> list[str]:
    """The problems a troubleshooting section names.

    Bold definition terms, the bold lead of list items, or the first column of a table
    whose first header is a symptom, problem, warning or error; failing those, paragraphs
    led by a bold sentence. A section that names none is one problem in itself, its heading.
    """
    problems = [m.group(1).strip() for line in lines if (m := DEFINITION_TERM.match(line))]
    problems += [m.group(1).strip().rstrip(".") for line in lines if (m := LEAD_BOLD.match(line))]
    rows = [line for line in lines if line.lstrip().startswith("|")]
    if len(rows) > 2:
        header = rows[0].strip("| ").split("|")[0].strip().lower()
        if header.startswith(PROBLEM_COLUMNS):
            for row in rows[2:]:
                cell = row.strip().strip("|").split("|")[0].strip().replace("**", "")
                if cell:
                    problems.append(cell)
    if not problems:
        problems = [m.group(1).strip() for line in lines if (m := LEAD_BOLD_PARAGRAPH.match(line))]
    if not problems and heading:
        problems.append(re.sub(r"\{[^}]*\}", "", heading).strip())
    return problems


def extract_warnings(lines: list[str]) -> list[str]:
    warnings = []
    for index, line in enumerate(lines):
        match = ADMONITION.match(line)
        if match:
            following = next((l.strip() for l in lines[index + 1:] if l.strip()), "")
            warnings.append((match.group(2) or following).strip())
    return warnings


def git_show(book: Path, commit: str, path: str) -> str:
    return subprocess.run(
        ["git", "-C", str(book), "show", f"{commit}:{path}"],
        capture_output=True, check=True, text=True, encoding="utf-8",
    ).stdout


def chapter_files(book: Path, commit: str) -> list[str]:
    listing = subprocess.run(
        ["git", "-C", str(book), "ls-tree", "-r", "--name-only", commit, "docs"],
        capture_output=True, check=True, text=True, encoding="utf-8",
    ).stdout.split()
    return sorted(path for path in listing if PART_DIR.match(path) or PART_INDEX.match(path))


@dataclass
class Overrides:
    """Chad's review, applied on top of the defaults (curation/<source>/overrides.toml)."""

    reviewed_by: str = ""
    date: str = ""
    content_type: dict[str, str] = field(default_factory=dict)
    attach: list[dict] = field(default_factory=list)
    start_fallback: str = ""
    start_by_chapter: dict[str, str] = field(default_factory=dict)  # "7" or "7.1"
    drop_risks: dict[str, set[str]] = field(default_factory=dict)
    problems: dict[str, list[str]] = field(default_factory=dict)
    subjects_add: dict[str, list[str]] = field(default_factory=dict)


def load_overrides(path: Path | None) -> Overrides:
    if not path or not path.exists():
        return Overrides()
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Overrides(
        reviewed_by=data.get("reviewed_by", ""),
        date=data.get("date", ""),
        content_type=dict(data.get("content_type", {})),
        attach=list(data.get("attach", [])),
        start_fallback=data.get("starting_state", {}).get("fallback", ""),
        start_by_chapter={str(k): v for k, v in
                          data.get("starting_state", {}).get("chapters", {}).items()},
        drop_risks={rule["from"]: set(rule["problems"]) for rule in data.get("drop_risk", [])},
        problems={k: list(v) for k, v in data.get("problems", {}).items()},
        subjects_add={k: list(v) for k, v in data.get("subjects_add", {}).items()},
    )


def curate_chapter(
    source: Source, taxonomy: Taxonomy, path: str, markdown: str, part_title: str,
    overrides: Overrides | None = None,
) -> list[Passage]:
    overrides = overrides or Overrides()
    match = PART_DIR.match(path)
    part, chapter = int(match.group(1)), int(match.group(2))
    subchapter = int(match.group(4)) if match.group(4) else 0
    chapter_slug = f"{match.group(2)}-{match.group(3)}"
    if subchapter:
        chapter_slug += f"/{match.group(4)}-{match.group(5)}"
    title, intro, sections = split_sections(markdown)
    start = START_FILE.search(markdown)
    if not start and subchapter:
        # Sub-chapters open with "Open [`file.ifc`](...)" in their introduction.
        start = LINKED_IFC.search(intro)
    start_file = start.group(1) if start else None

    raw = [("Introduction", intro.splitlines(), True)] if intro else []
    raw += [(heading, lines, False) for heading, lines in sections]
    def kind_of(heading: str, lines: list[str], is_intro: bool) -> str:
        pid = f"{source.id}/{source.edition}/{chapter_slug}/{'intro' if is_intro else slug(heading)}"
        if pid in overrides.content_type:
            return overrides.content_type[pid]
        return "type.concept" if is_intro else content_type(heading, count_steps(lines), chapter)

    typed = [(heading, lines, is_intro, kind_of(heading, lines, is_intro))
             for heading, lines, is_intro in raw]

    risks = []
    for heading, lines, _, kind in typed:
        if kind == "type.troubleshooting":
            ref = f"{source.id}/{source.edition}/{chapter_slug}/{slug(heading)}"
            named = overrides.problems.get(ref) or extract_problems(lines, heading)
            risks += [{"problem": clean_line(p), "from": ref} for p in named]

    passages = []
    earlier: list[str] = []
    for heading, lines, is_intro, kind in typed:
        text = "\n".join(clean_line(l) for l in lines).strip()
        section_slug = "intro" if is_intro else slug(heading)
        own_warnings = [{"problem": clean_line(w), "from": "this passage"} for w in extract_warnings(lines)]
        passages.append(Passage(
            id=f"{source.id}/{source.edition}/{chapter_slug}/{section_slug}",
            source=source.id,
            edition=source.edition,
            commit=source.commit,
            part=part,
            part_title=part_title,
            chapter=chapter,
            chapter_slug=chapter_slug,
            chapter_title=title,
            section=re.sub(r"\{[^}]*\}", "", heading).strip(),
            section_slug=section_slug,
            path=path,
            aspect=source.aspect(chapter, subchapter),
            subjects=list(source.subjects(chapter)),
            content_type=kind,
            difficulty=source.difficulty(part, chapter),
            software=["software.bonsai"],
            taxonomy_version=taxonomy.version,
            setup=source.setup,
            text=text,
            words=len(re.findall(r"\w+", text)),
            steps=count_steps(lines),
            starting_state={"file": start_file, "after_sections": list(earlier),
                            "source": "book" if start_file else None},
            risks=own_warnings + (risks if kind in ("type.procedure", "type.reference") else []),
            controls=extract_controls(text) if kind != "type.excluded" else [],
            review=_review(f"{source.id}/{source.edition}/{chapter_slug}/{section_slug}", overrides),
            subchapter=subchapter,
        ))
        if kind == "type.procedure":
            earlier.append(passages[-1].section)
    return passages


CHECKS = ["aspect", "subjects", "content_type", "difficulty", "starting_state", "controls"]


def _review(passage_id: str, overrides: Overrides) -> dict:
    if passage_id in overrides.content_type:
        return {"status": "partly reviewed", "reviewed": {"content_type": overrides.date},
                "check": [c for c in CHECKS if c != "content_type"]}
    return {"status": "auto", "check": list(CHECKS)}


def _bullets(text: str) -> list[str]:
    items = []
    for line in text.splitlines():
        match = re.match(r"^\s*[-*]\s+(.*)$", line)
        if match:
            item = match.group(1).replace("**", "").strip()
            items.append(re.split(r"(?<=[.:])\s", item, maxsplit=1)[0])
    return items


CHECKPOINT_FILE = re.compile(r"`([^`/]+\.ifc)`")


def apply_starting_states(passages: list[Passage], overrides: Overrides) -> None:
    """Fill in procedures that name no starting file: a written state, or the rule."""
    checkpoint = {}
    for p in passages:
        if p.section_slug == "checkpoint":
            found = CHECKPOINT_FILE.search(p.text)
            if found:
                checkpoint[p.chapter] = found.group(1)
    for p in passages:
        state = p.starting_state
        if p.content_type != "type.procedure" or state.get("file"):
            continue
        key = f"{p.chapter}.{p.subchapter}" if p.subchapter else str(p.chapter)
        if key in overrides.start_by_chapter:
            state["description"] = overrides.start_by_chapter[key]
            state["source"] = f"written, reviewed {overrides.date}"
        elif (overrides.start_fallback == "previous_checkpoint" and not p.subchapter
              and (p.chapter - 1) in checkpoint):
            state["file"] = checkpoint[p.chapter - 1]
            state["source"] = f"previous chapter's checkpoint (rule reviewed {overrides.date})"


def _risk_items(origin: Passage) -> list[str]:
    """A passage's risks: its bullets, else its named problems, else its first sentence."""
    items = _bullets(origin.text) or extract_problems(origin.text.splitlines())
    if not items:
        text = re.sub(r"^!!!\s*\w+(\s+\"[^\"]*\")?\s*", "", origin.text.strip()).replace("**", "")
        items = [re.split(r"(?<=[.!?])\s", text.strip(), maxsplit=1)[0]]
    return items


def apply_risk_drops(passages: list[Passage], overrides: Overrides) -> None:
    for p in passages:
        p.risks = [r for r in p.risks
                   if r["problem"] not in overrides.drop_risks.get(r["from"], set())]


def apply_subjects(passages: list[Passage], overrides: Overrides, taxonomy: Taxonomy) -> None:
    """Add the reviewed extra subjects; every one must be a subject the taxonomy defines."""
    for p in passages:
        for subject in overrides.subjects_add.get(p.id, []):
            if subject not in taxonomy.subjects:
                raise ValueError(f"{p.id}: unknown subject {subject}")
            if subject not in p.subjects:
                p.subjects.append(subject)
        if p.id in overrides.subjects_add:
            p.review.setdefault("reviewed", {})["subjects"] = overrides.date


def apply_attachments(passages: list[Passage], overrides: Overrides) -> None:
    """Attach a reviewed passage's text, as starting state or risks, to the passages it governs."""
    by_id = {p.id: p for p in passages}
    for rule in overrides.attach:
        origin = by_id.get(rule["from"])
        if origin is None:
            raise ValueError(f"override refers to an unknown passage: {rule['from']}")
        targets = [p for p in passages if p.id != origin.id
                   and p.content_type == rule.get("content_type", p.content_type)
                   and p.chapter == rule.get("chapter", p.chapter)
                   # a rule naming a chapter covers its own file, not its sub-chapters
                   and ("chapter" not in rule or p.subchapter == rule.get("subchapter", 0))
                   and f"{p.chapter}.{p.subchapter}" not in rule.get("except_subchapters", [])
                   and p.aspect == rule.get("aspect", p.aspect)]
        for target in targets:
            if rule["field"] == "starting_state":
                notes = target.starting_state.setdefault("notes", [])
                notes.append({"note": origin.text, "from": origin.id})
            elif rule["field"] == "risks":
                target.risks += [{"problem": item, "from": origin.id} for item in _risk_items(origin)]
            else:
                raise ValueError(f"unknown attach field: {rule['field']}")


def curate_source(
    book: Path, taxonomy: Taxonomy, source_id: str, overrides: Overrides | None = None
) -> list[Passage]:
    overrides = overrides or Overrides()
    source = taxonomy.sources[source_id]
    files = chapter_files(book, source.commit)
    part_titles = {}
    for path in files:
        index = PART_INDEX.match(path)
        if index:
            title, _, _ = split_sections(git_show(book, source.commit, path))
            part_titles[int(index.group(1))] = title
    passages: list[Passage] = []
    for path in files:
        match = PART_DIR.match(path)
        if not match or int(match.group(2)) in source.excluded_chapters:
            continue
        part = int(match.group(1))
        passages += curate_chapter(
            source, taxonomy, path, git_show(book, source.commit, path), part_titles.get(part, ""),
            overrides,
        )
    unknown = (set(overrides.content_type) | set(overrides.problems)
               | set(overrides.subjects_add)) - {p.id for p in passages}
    if unknown:
        raise ValueError(f"overrides refer to unknown passages: {sorted(unknown)[:5]}")
    apply_subjects(passages, overrides, taxonomy)
    apply_attachments(passages, overrides)
    apply_risk_drops(passages, overrides)
    apply_starting_states(passages, overrides)
    ids = Counter(p.id for p in passages)
    duplicates = [i for i, n in ids.items() if n > 1]
    if duplicates:
        raise ValueError(f"duplicate passage IDs: {duplicates[:5]}")
    return passages


def summarize(passages: list[Passage], taxonomy: Taxonomy, projection: str) -> dict:
    kept = [p for p in passages if p.content_type != "type.excluded"]
    by_aspect: dict[str, Counter] = {a: Counter() for a in taxonomy.aspects}
    for p in kept:
        by_aspect[p.aspect][p.content_type] += 1
    by_category: Counter = Counter()
    for p in kept:
        if p.content_type == "type.procedure":
            by_category[taxonomy.project(projection, p.aspect)] += 1
    return {
        "taxonomy_version": taxonomy.version,
        "taxonomy_sha256": taxonomy.sha256,
        "source": passages[0].source if passages else None,
        "edition": passages[0].edition if passages else None,
        "commit": passages[0].commit if passages else None,
        "passages": len(passages),
        "curated": len(kept),
        "excluded": len(passages) - len(kept),
        "words": sum(p.words for p in kept),
        "by_aspect": {a: dict(c) for a, c in by_aspect.items()},
        "by_difficulty": dict(Counter(p.difficulty for p in kept)),
        f"procedures_by_{projection}_category": dict(by_category),
        "review": dict(Counter(p.review["status"] for p in passages)),
    }


NOTICE = """# Curated passages: notice

The text in `passages.jsonl` is taken from *Bonsai BIM for Blender* ({repository}),
edition {edition}, commit `{commit}`. Copyright 2026 Chad Josewski and contributors.
Licence: {licence}. The passages are cut into sections and lightly cleaned (image lines
and snippet includes removed, links reduced to their text, hotkeys written out); the
wording is unchanged.
"""

REVIEW_COLUMNS = ["id", "chapter", "section", "content_type", "aspect", "subjects",
                  "difficulty", "steps", "words", "starting_file", "controls"]


def write_curation(passages: list[Passage], summary: dict, source: Source, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (out / "passages.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for passage in passages:
            handle.write(json.dumps(asdict(passage), ensure_ascii=False) + "\n")
    with (out / "review.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(REVIEW_COLUMNS)
        for p in passages:
            writer.writerow([p.id, p.chapter, p.section, p.content_type, p.aspect,
                             " ".join(p.subjects), p.difficulty, p.steps, p.words,
                             p.starting_state.get("file") or "", len(p.controls)])
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (out / "NOTICE.md").write_text(
        NOTICE.format(repository=source.repository, edition=source.edition,
                      commit=source.commit, licence=source.licence),
        encoding="utf-8",
    )


CONTEXT_WORDS = 600
GENERATION_TYPES = ("type.procedure", "type.troubleshooting")


def _starting_state_text(state: dict) -> str:
    lines = []
    if state.get("file"):
        lines.append(f"Open `{state['file']}`.")
    if state.get("description"):
        lines.append(state["description"])
    for note in state.get("notes", []):
        lines.append(re.sub(r"\s+", " ", note["note"]).strip())
    if state.get("after_sections"):
        lines.append("Earlier in this chapter: " + "; ".join(state["after_sections"]) + ".")
    return " ".join(lines)


def _clip(text: str, words: int) -> str:
    found = text.split()
    return text if len(found) <= words else " ".join(found[:words]) + " …"


def passage_context(passage: Passage, chapter_references: list[Passage]) -> str:
    """What the curation adds to a passage, written out as its evidence context.

    The starting state, the risks named for it and, while the word budget lasts, the
    chapter's panel references (exact control names for D3).
    """
    parts = []
    state = _starting_state_text(passage.starting_state)
    if state:
        parts.append(f"Starting state: {state}")
    if passage.risks:
        seen: list[str] = []
        for risk in passage.risks:
            if risk["problem"] not in seen:
                seen.append(risk["problem"])
        parts.append("Risks named in the book for this task:\n" + "\n".join(f"- {r}" for r in seen))
    budget = CONTEXT_WORDS - sum(len(part.split()) for part in parts)
    for reference in chapter_references:
        if budget <= 40:
            break
        block = f"{reference.section} (panel reference):\n{_clip(reference.text, budget)}"
        parts.append(block)
        budget -= len(block.split())
    return "\n\n".join(parts)


def book_sections(passages: list[Passage], taxonomy: Taxonomy, projection: str) -> list[Section]:
    """The curated passages as a section pack the pipeline reads.

    Every passage that isn't excluded becomes a section; only procedures and
    troubleshooting passages are task-like, so only they are drawn for generation.
    The category is the passage's Aspect under the projection.
    """
    references: dict[int, list[Passage]] = {}
    for p in passages:
        if p.content_type == "type.reference":
            references.setdefault(p.chapter_slug, []).append(p)
    sections = []
    for p in passages:
        if p.content_type == "type.excluded":
            continue
        task_like = p.content_type in GENERATION_TYPES
        text = p.text
        sections.append(Section(
            id=p.id,
            source=f"{p.source}-{p.edition}",
            setup=p.setup,
            page=p.path,
            title=p.section,
            heading_path=[p.chapter_title, p.section],
            category=taxonomy.project(projection, p.aspect),
            text=text,
            context=passage_context(p, references.get(p.chapter_slug, [])) if task_like else "",
            words=p.words,
            numbered_steps=p.steps,
            bullets=len(re.findall(r"(?m)^\s*[-*]\s+\S", text)),
            admonitions=len(re.findall(r"(?m)^!!!", text)),
            imperatives=0,
            ui_refs=len(p.controls),
            kind=p.content_type.split(".", 1)[1],
            task_like=task_like,
            rich=task_like and (bool(p.risks) or p.words >= 150),
            aspect=p.aspect,
            subjects=list(p.subjects),
            content_type=p.content_type,
            difficulty=p.difficulty,
        ))
    return sections
