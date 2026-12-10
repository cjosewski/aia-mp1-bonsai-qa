"""The curation taxonomy (config/taxonomy.toml): load it and check every ID it uses.

The rules are in docs/TAXONOMY.md: IDs never change, adding values is free, and a
rename, merge or split adds an entry to [renames] and a new version.
"""

from __future__ import annotations

import hashlib
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


class TaxonomyError(ValueError):
    """The taxonomy file refers to an ID it does not define, or is malformed."""


@dataclass(frozen=True)
class Source:
    id: str
    edition: str
    repository: str
    commit: str
    licence: str
    setup: str
    excluded_chapters: frozenset[int]
    aspect_by_chapter: dict[int, str]
    subjects_by_chapter: dict[int, tuple[str, ...]]
    difficulty_by_part: dict[int, str]
    difficulty_by_chapter: dict[int, str]
    aspect_by_subchapter: dict[str, str] = field(default_factory=dict)  # "35.1" = aspect

    def aspect(self, chapter: int, subchapter: int = 0) -> str:
        """A sub-chapter takes its chapter's aspect unless the source maps it on its own."""
        if subchapter:
            own = self.aspect_by_subchapter.get(f"{chapter}.{subchapter}")
            if own:
                return own
        return self.aspect_by_chapter[chapter]

    def subjects(self, chapter: int) -> tuple[str, ...]:
        return self.subjects_by_chapter.get(chapter, ("subject.whole_model",))

    def difficulty(self, part: int, chapter: int) -> str:
        return self.difficulty_by_chapter.get(chapter) or self.difficulty_by_part[part]


@dataclass(frozen=True)
class Taxonomy:
    version: str
    sha256: str
    aspects: tuple[str, ...]
    subjects: frozenset[str]
    content_types: tuple[str, ...]
    difficulties: tuple[str, ...]
    software: tuple[str, ...]
    sources: dict[str, Source]
    projections: dict[str, dict[str, tuple[str, ...]]] = field(default_factory=dict)

    def project(self, projection: str, aspect: str) -> str:
        """The category that `aspect` falls into under `projection`."""
        for category, aspects in self.projections[projection].items():
            if aspect in aspects:
                return category
        raise TaxonomyError(f"{aspect} is in no category of projection {projection}")


def _subject_ids(tree: dict) -> frozenset[str]:
    ids = set()
    for branch, leaves in tree.items():
        ids.add(f"subject.{branch}")
        ids.update(f"subject.{branch}.{leaf}" for leaf in leaves)
    return frozenset(ids)


def _int_keys(table: dict) -> dict[int, object]:
    return {int(key): value for key, value in table.items()}


def load_taxonomy(path: Path) -> Taxonomy:
    raw = path.read_bytes()
    data = tomllib.loads(raw.decode("utf-8"))
    aspects = tuple(a["id"] for a in data["aspect"])
    subjects = _subject_ids(data["subject"])
    content_types = tuple(c["id"] for c in data["content_type"])
    difficulties = tuple(d["id"] for d in data["difficulty"])
    software = tuple(s["id"] for s in data["software"])

    sources = {}
    by_id = {}
    for entry in data["source"]:
        if "extends" in entry:
            # A later edition: the base edition's maps, then this edition's own keys.
            base = by_id[entry["extends"]]
            entry = {**base, **{k: v for k, v in entry.items() if k != "extends"}}
        by_id.setdefault(entry["id"], entry)
        aspect_by_chapter = {
            ch: f"aspect.{suffix}" for ch, suffix in _int_keys(entry["aspect_by_chapter"]).items()
        }
        subjects_by_chapter = {
            ch: tuple(f"subject.{s}" for s in values)
            for ch, values in _int_keys(entry.get("subjects_by_chapter", {})).items()
        }
        by_part = {p: f"level.{s}" for p, s in _int_keys(entry["difficulty_by_part"]).items()}
        by_chapter = {
            c: f"level.{s}" for c, s in _int_keys(entry.get("difficulty_by_chapter", {})).items()
        }
        aspect_by_subchapter = {
            str(k): f"aspect.{v}" for k, v in entry.get("aspect_by_subchapter", {}).items()
        }
        for value in [*aspect_by_chapter.values(), *aspect_by_subchapter.values()]:
            if value not in aspects:
                raise TaxonomyError(f"{entry['id']}: unknown aspect {value}")
        for values in subjects_by_chapter.values():
            for value in values:
                if value not in subjects:
                    raise TaxonomyError(f"{entry['id']}: unknown subject {value}")
        for value in [*by_part.values(), *by_chapter.values()]:
            if value not in difficulties:
                raise TaxonomyError(f"{entry['id']}: unknown difficulty {value}")
        source = Source(
            id=entry["id"],
            edition=entry["edition"],
            repository=entry["repository"],
            commit=entry["commit"],
            licence=entry["licence"],
            setup=entry["setup"],
            excluded_chapters=frozenset(entry.get("excluded_chapters", [])),
            aspect_by_chapter=aspect_by_chapter,
            subjects_by_chapter=subjects_by_chapter,
            difficulty_by_part=by_part,
            difficulty_by_chapter=by_chapter,
            aspect_by_subchapter=aspect_by_subchapter,
        )
        # The first edition answers to the bare id; every edition to "id@edition".
        sources.setdefault(source.id, source)
        sources[f"{source.id}@{source.edition}"] = source

    projections = {}
    for name, projection in data.get("projection", {}).items():
        categories = {c["id"]: tuple(c["aspects"]) for c in projection["categories"]}
        listed = [a for values in categories.values() for a in values]
        unknown = set(listed) - set(aspects)
        if unknown:
            raise TaxonomyError(f"projection {name}: unknown aspects {sorted(unknown)}")
        if sorted(listed) != sorted(aspects):
            raise TaxonomyError(f"projection {name} must place every aspect exactly once")
        projections[name] = categories

    return Taxonomy(
        version=data["version"],
        sha256=hashlib.sha256(raw).hexdigest(),
        aspects=aspects,
        subjects=subjects,
        content_types=content_types,
        difficulties=difficulties,
        software=software,
        sources=sources,
        projections=projections,
    )
