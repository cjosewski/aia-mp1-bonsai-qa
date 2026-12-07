"""Cut a typeset PDF manual into sections, using font size to find the headings.

The second reference source is a PDF, not RST. Its layout is regular: one font size
for section headings, one for running headers, one for captions. Reading the PDF
needs pdfplumber (the "pdf" extra); cutting the lines into sections does not.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from pydantic import BaseModel, Field

from .sections import (
    DEFAULT_CONTEXT_WORDS,
    Section,
    attach_context,
    classify,
    menu_paths,
    slug,
    text_stats,
)

_CHAPTER = re.compile(r"CHAPTER\s+(\d+)", re.IGNORECASE)


class Line(BaseModel):
    text: str
    size: float
    bold: bool


class CategoryRule(BaseModel):
    pattern: str
    category: str


class ManualRules(BaseModel):
    """Where the manual's text goes: which chapters, which category, which fonts."""

    id: str
    title: str
    setup: str
    chapters: list[int]
    # Category for a chapter's sections unless a title pattern says otherwise.
    chapter_category: dict[str, str]
    title_category: list[CategoryRule] = Field(default_factory=list)
    include_sections: list[str] = Field(default_factory=list)
    exclude_sections: list[str] = Field(default_factory=list)
    # Font sizes in points, as typeset.
    chapter_title_size: float = 23.0
    heading_size: float = 14.0
    header_size: float = 9.0
    small_print_size: float = 8.5  # captions and footers at or below this are dropped


def load_rules(path: Path) -> ManualRules:
    return ManualRules(**tomllib.loads(path.read_text(encoding="utf-8")))


def extract_lines(pdf_path: Path) -> list[Line]:
    """Every text line of the PDF with the size and weight of its first character."""
    import pdfplumber  # optional dependency: only needed to rebuild the pack

    lines: list[Line] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for line in page.extract_text_lines(return_chars=True):
                first = line["chars"][0]
                lines.append(
                    Line(
                        text=line["text"].strip(),
                        size=round(float(first["size"]), 1),
                        bold="Bold" in first["fontname"],
                    )
                )
    return lines


def _chapter_title(lines: list[str], number: int) -> str:
    """The chapter's title from its title-sized lines.

    A part or module title can share the chapter's first page; the chapter title
    starts at the line that names the chapter.
    """
    for index, line in enumerate(lines):
        if _CHAPTER.match(line):
            return " ".join(lines[index:])
    return " ".join(lines) or f"Chapter {number}"


def cut_manual(
    lines: list[Line], rules: ManualRules, context_words: int = DEFAULT_CONTEXT_WORDS
) -> list[Section]:
    """Sections of the chosen chapters, one per section heading."""
    chapter: int | None = None
    title_lines: dict[int, list[str]] = {}
    raw: list[dict] = []
    current: dict | None = None
    for line in lines:
        if not line.text:
            continue
        if line.bold and line.size == rules.header_size:
            match = _CHAPTER.search(line.text)
            if match:
                number = int(match.group(1))
                if number != chapter:
                    chapter, current = number, None
            continue
        if line.size <= rules.small_print_size:
            continue
        if line.bold and line.size == rules.chapter_title_size:
            if chapter is not None:
                title_lines.setdefault(chapter, []).append(line.text)
            continue
        if line.bold and line.size == rules.heading_size:
            if current is not None and not current["lines"]:
                current["title"] += " " + line.text  # a heading wrapped over two lines
            else:
                current = {"chapter": chapter, "title": line.text, "lines": []}
                raw.append(current)
            continue
        if current is not None:
            current["lines"].append(line.text.replace("•", "-", 1))

    sections: list[Section] = []
    seen: dict[str, int] = {}
    for entry in raw:
        number = entry["chapter"]
        if number is None or number not in rules.chapters:
            continue
        text = "\n".join(entry["lines"]).strip()
        words, numbered, bullets, imperatives = text_stats(text)
        ui_refs = menu_paths(text)
        kind, task_like = classify(words, numbered, bullets, imperatives, ui_refs)
        base = f"manual/ch{number:02d}#{slug(entry['title'])}"
        seen[base] = seen.get(base, 0) + 1
        section_id = base if seen[base] == 1 else f"{base}-{seen[base]}"
        if section_id in rules.include_sections:
            task_like = True
            kind = "prose" if kind == "reference" else kind
        if section_id in rules.exclude_sections:
            task_like = False
        category = rules.chapter_category[str(number)]
        for rule in rules.title_category:
            if re.search(rule.pattern, entry["title"], re.IGNORECASE):
                category = rule.category
                break
        chapter_title = _chapter_title(title_lines.get(number, []), number)
        sections.append(
            Section(
                id=section_id,
                source=rules.id,
                setup=rules.setup,
                page=f"manual/chapter-{number:02d}",
                title=entry["title"],
                heading_path=[chapter_title, entry["title"]],
                category=category,
                text=text,
                words=words,
                numbered_steps=numbered,
                bullets=bullets,
                admonitions=0,
                imperatives=imperatives,
                ui_refs=ui_refs,
                kind=kind,
                task_like=task_like,
                rich=task_like and words >= 150,
            )
        )
    attach_context(sections, context_words)
    return sections
