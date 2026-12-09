"""Cut the pinned Bonsai documentation into sections and pick the task-like ones.

Each generated item is written from exactly one section. The same section, with a
little context from the rest of its page, is the evidence shown to the generator,
the judge and the human reviewer. This module builds that section pack.
"""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from pathlib import Path

from pydantic import BaseModel, Field

# A heading adornment line: one punctuation character repeated, nothing else.
_ADORNMENT = re.compile(r"^([=\-~^\"`#*+_:.'])\1{2,}\s*$")
_DIRECTIVE = re.compile(r"^(\s*)\.\.\s+([A-Za-z][\w:-]*)::\s*(.*)$")
_ROLE = re.compile(r":[A-Za-z][\w:+-]*:`([^`]+)`")
_LINK = re.compile(r"`([^`<]+?)\s*<[^>]+>`__?")
_UI_ROLE = re.compile(r":(?:kbd|guilabel|menuselection):`")
_MENU_PATH = re.compile(r"\b[A-Z][\w ]* > [A-Z]")
_NUMBERED = re.compile(r"(?m)^\s*(?:\d+|#)[.)]\s+\S")
_BULLET = re.compile(r"(?m)^\s*[-*•]\s+\S")
_IMPERATIVE = re.compile(
    r"\b(click|select|press|open|choose|go to|enable|disable|set|use|navigate|type|enter|"
    r"save|load|add|create|pick|hover|toggle|check|uncheck|drag|switch|run|install|edit|"
    r"change|assign|apply)\b",
    re.IGNORECASE,
)

ADMONITIONS = {
    "note": "Note",
    "warning": "Warning",
    "tip": "Tip",
    "important": "Important",
    "caution": "Caution",
    "hint": "Hint",
    "danger": "Danger",
    "attention": "Attention",
    "seealso": "See also",
}
# Directives whose whole indented block is dropped (no text the reader needs).
_DROPPED = {"image", "figure", "toctree", "raw", "contents", "include", "youtube", "video"}

MIN_WORDS = 80  # list and prose sections
MIN_PROCEDURE_WORDS = 40  # numbered procedures are short by nature
MAX_WORDS = 900
DEFAULT_CONTEXT_WORDS = 600


class SourceInfo(BaseModel):
    """A body of reference text and the software setup it describes."""

    id: str
    title: str
    setup: str


class Category(BaseModel):
    id: str
    name: str
    description: str
    pages: list[str] = Field(default_factory=list)
    # Manual corrections to the automatic choice, by section id.
    include_sections: list[str] = Field(default_factory=list)
    exclude_sections: list[str] = Field(default_factory=list)


class Section(BaseModel):
    """One heading-level chunk of a source page, with context from the same page."""

    id: str
    source: str = "bonsai-docs"
    setup: str = ""
    page: str
    title: str
    heading_path: list[str]
    category: str
    text: str
    context: str = Field(default="", description="other sections of the same page")
    words: int
    numbered_steps: int
    bullets: int
    admonitions: int
    imperatives: int
    ui_refs: int = Field(description="keyboard, button and menu references in the source")
    kind: str = Field(description="procedure, list, prose or reference")
    task_like: bool
    rich: bool
    # Taxonomy labels (docs/TAXONOMY.md), set for curated sources and empty otherwise.
    aspect: str = ""
    subjects: list[str] = Field(default_factory=list)
    content_type: str = ""
    difficulty: str = ""

    @property
    def evidence(self) -> str:
        """Everything an item from this section may rely on."""
        return f"{self.text}\n\n{self.context}" if self.context else self.text


def load_categories(path: Path) -> list[Category]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    categories = [Category(**entry) for entry in data["category"]]
    if len({c.id for c in categories}) != len(categories):
        raise ValueError("category ids must be unique")
    return categories


def load_source(path: Path) -> SourceInfo:
    return SourceInfo(**tomllib.loads(path.read_text(encoding="utf-8"))["source"])


def _unwrap_role(match: re.Match[str]) -> str:
    inner = match.group(1)
    # :doc:`Title </path>` and :ref:`Title <label>` keep the title only.
    titled = re.match(r"^(.*?)\s*<[^>]+>$", inner)
    if titled:
        return titled.group(1).strip()
    return inner.replace("-->", ">").strip()


def _clean_inline(line: str) -> str:
    line = _ROLE.sub(_unwrap_role, line)
    line = _LINK.sub(lambda m: m.group(1).strip(), line)
    line = line.replace("``", "").replace("**", "")
    return re.sub(r"`([^`]+)`_?", r"\1", line)


def rst_to_text(body: str) -> tuple[str, int]:
    """Plain text of a section body, and how many admonitions it holds.

    Roles such as :kbd:`Shift+G` become their text, admonitions become a labelled
    line, and image, figure and include blocks are dropped.
    """
    out: list[str] = []
    admonitions = 0
    lines = body.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        directive = _DIRECTIVE.match(line)
        if directive:
            indent = directive.group(1)
            name = directive.group(2).lower()
            argument = directive.group(3)
            block: list[str] = []
            j = i + 1
            while j < len(lines) and (not lines[j].strip() or lines[j].startswith(indent + " ")):
                block.append(lines[j])
                j += 1
            while block and not block[-1].strip():
                block.pop()
                j -= 1
            if name in _DROPPED:
                i = j
                continue
            content = [b for b in block if not re.match(r"^\s*:[\w-]+:", b)]
            if name in ADMONITIONS or name == "admonition":
                admonitions += 1
                label = ADMONITIONS.get(name, argument.strip() or "Note")
                first = argument.strip() if name != "admonition" else ""
                text = " ".join(
                    part for part in [first] + [_clean_inline(c.strip()) for c in content] if part
                )
                out.append(f"{indent}{label}: {text}".rstrip())
            else:
                # code-block, grid, container and similar: keep the content lines.
                if argument.strip() and name not in {"code-block", "code", "sourcecode"}:
                    out.append(indent + _clean_inline(argument.strip()))
                out.extend(_clean_inline(c) for c in content)
            i = j
            continue
        stripped = line.strip()
        if stripped.startswith(".. ") or stripped == "..":
            # Comment, link target or substitution definition, with its indented block.
            i += 1
            while i < len(lines) and lines[i].startswith((" ", "\t")) and lines[i].strip():
                i += 1
            continue
        out.append(_clean_inline(line))
        i += 1
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text, admonitions


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "section"


def split_headings(text: str) -> list[tuple[list[str], str]]:
    """Split one RST page into (heading path, raw body) pairs, in page order."""
    lines = text.splitlines()
    heads: list[tuple[int, int, str, str]] = []  # (start line, body start, style, title)
    i = 0
    while i < len(lines) - 1:
        line, underline = lines[i], lines[i + 1]
        is_title = (
            line.strip()
            and not line.startswith((" ", "\t", ".. "))
            and not _ADORNMENT.match(line)
            and _ADORNMENT.match(underline)
            and len(underline.rstrip()) >= len(line.rstrip())
        )
        if is_title:
            overlined = i > 0 and _ADORNMENT.match(lines[i - 1]) and lines[i - 1][0] == underline[0]
            start = i - 1 if overlined else i
            style = underline[0] + ("o" if overlined else "")
            heads.append((start, i + 2, style, line.strip()))
            i += 2
            continue
        i += 1
    levels: dict[str, int] = {}
    result: list[tuple[list[str], str]] = []
    path: list[tuple[int, str]] = []
    for index, (_start, body_start, style, title) in enumerate(heads):
        level = levels.setdefault(style, len(levels) + 1)
        body_end = heads[index + 1][0] if index + 1 < len(heads) else len(lines)
        path = [entry for entry in path if entry[0] < level] + [(level, title)]
        result.append(([t for _, t in path], "\n".join(lines[body_start:body_end])))
    return result


def classify(
    words: int, numbered: int, bullets: int, imperatives: int, ui_refs: int
) -> tuple[str, bool]:
    """Kind of section, and whether a how-to question can be written from it alone."""
    if numbered >= 3:
        kind = "procedure"
    elif bullets >= 3:
        kind = "list"
    elif imperatives >= 4 or ui_refs >= 2:
        kind = "prose"
    else:
        kind = "reference"
    minimum = MIN_PROCEDURE_WORDS if kind == "procedure" else MIN_WORDS
    task_like = kind != "reference" and minimum <= words <= MAX_WORDS
    return kind, task_like


def text_stats(text: str) -> tuple[int, int, int, int]:
    """Words, numbered steps, bullets and imperative verbs in a cleaned section."""
    return (
        len(text.split()),
        len(_NUMBERED.findall(text)),
        len(_BULLET.findall(text)),
        len(_IMPERATIVE.findall(text)),
    )


def menu_paths(text: str) -> int:
    return len(_MENU_PATH.findall(text))


def attach_context(sections: list[Section], budget_words: int) -> None:
    """Give each section the nearest other sections of its page, up to a word budget.

    Short sections leave a model nothing to draw a tip or a risk from, so it invents
    one. The rest of the page is the natural place for that material.
    """
    by_page: dict[tuple[str, str], list[Section]] = {}
    for section in sections:
        by_page.setdefault((section.source, section.page), []).append(section)
    for page_sections in by_page.values():
        for index, section in enumerate(page_sections):
            if budget_words <= 0:
                section.context = ""
                continue
            others = sorted(
                (i for i in range(len(page_sections)) if i != index),
                key=lambda i: (abs(i - index), i),
            )
            chosen: list[int] = []
            used = 0
            for i in others:
                size = page_sections[i].words
                if size == 0 or used + size > budget_words:
                    continue
                chosen.append(i)
                used += size
            parts = [
                f"[{' > '.join(page_sections[i].heading_path)}]\n{page_sections[i].text}"
                for i in sorted(chosen)
            ]
            section.context = "\n\n".join(parts)


def build_pack(
    docs_root: Path,
    categories: list[Category],
    source: SourceInfo,
    context_words: int = DEFAULT_CONTEXT_WORDS,
) -> list[Section]:
    """All sections of the category pages, flagged task-like or not."""
    sections: list[Section] = []
    seen: dict[str, int] = {}
    for category in categories:
        for page in category.pages:
            path = docs_root / page
            if not path.is_file():
                raise FileNotFoundError(f"category {category.id}: missing docs page {page}")
            stem = page.removesuffix(".rst")
            for heading_path, body in split_headings(path.read_text(encoding="utf-8")):
                text, admonitions = rst_to_text(body)
                words, numbered, bullets, imperatives = text_stats(text)
                ui_refs = len(_UI_ROLE.findall(body))
                kind, task_like = classify(words, numbered, bullets, imperatives, ui_refs)
                base = f"{stem}#{slug(heading_path[-1])}"
                seen[base] = seen.get(base, 0) + 1
                section_id = base if seen[base] == 1 else f"{base}-{seen[base]}"
                if section_id in category.include_sections:
                    task_like = True
                    kind = "prose" if kind == "reference" else kind
                if section_id in category.exclude_sections:
                    task_like = False
                sections.append(
                    Section(
                        id=section_id,
                        source=source.id,
                        setup=source.setup,
                        page=page,
                        title=heading_path[-1],
                        heading_path=heading_path,
                        category=category.id,
                        text=text,
                        words=words,
                        numbered_steps=numbered,
                        bullets=bullets,
                        admonitions=admonitions,
                        imperatives=imperatives,
                        ui_refs=ui_refs,
                        kind=kind,
                        task_like=task_like,
                        rich=task_like and (admonitions >= 1 or words >= 150),
                    )
                )
    attach_context(sections, context_words)
    return sections


def write_pack(sections: list[Section], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for section in sections:
            handle.write(section.model_dump_json() + "\n")


def read_pack(path: Path) -> list[Section]:
    with path.open(encoding="utf-8") as handle:
        return [Section(**json.loads(line)) for line in handle if line.strip()]


def read_packs(paths: list[Path]) -> list[Section]:
    """Sections from every pack, with ids checked for clashes between packs."""
    sections: list[Section] = []
    for path in paths:
        sections.extend(read_pack(path))
    ids = [s.id for s in sections]
    if len(set(ids)) != len(ids):
        raise ValueError("section ids clash between packs")
    return sections


def pack_digest(sections: list[Section]) -> str:
    """SHA-256 over everything a run takes from the sections.

    Two runs with the same digest drew on the same sections, with the same text, the
    same context and the same categories, whatever files the sections came from.
    """
    rows = sorted(
        (
            s.id,
            s.source,
            s.setup,
            s.category,
            s.page,
            s.heading_path,
            s.text,
            s.context,
            s.task_like,
            s.rich,
            # Taxonomy labels count only where they are set, so the digest of a pack
            # without them (the first run's) is unchanged.
            *((s.aspect, s.subjects, s.content_type, s.difficulty) if s.aspect else ()),
        )
        for s in sections
    )
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def summarize(sections: list[Section], categories: list[Category]) -> list[dict[str, object]]:
    rows = []
    for category in categories:
        mine = [s for s in sections if s.category == category.id]
        tasks = [s for s in mine if s.task_like]
        rows.append(
            {
                "category": category.id,
                "sections": len(mine),
                "task_like": len(tasks),
                "procedure": sum(s.kind == "procedure" for s in tasks),
                "list": sum(s.kind == "list" for s in tasks),
                "prose": sum(s.kind == "prose" for s in tasks),
                "rich": sum(s.rich for s in tasks),
            }
        )
    return rows
