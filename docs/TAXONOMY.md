# Curation taxonomy for the MP1 redo

Approved by Chad on December 9, 2026 (D-PLAN.76). Version `taxonomy-v1`. The
machine-readable form is [`config/taxonomy.toml`](../config/taxonomy.toml); this page
explains it.

Agreed with Chad on December 9:
- Aspect is the top tier.
- The book's own sections are **provenance**: they say where a passage comes from. They
  are not part of the classification.
- The design must scale to v2 of the book (about four times larger, with ten times the
  topics) and to other sources later.
- There are six Aspects; visualization is one of its own.
- Difficulty is a layer.

**First source:** *Bonsai BIM for Blender*, v1, at commit `bbc6d4c` of
[cjosewski/bonsai-book](https://github.com/cjosewski/bonsai-book).
- Pinned to Bonsai 0.9.0post1 and Blender 5.2, the same setup as the first run.
- Text under CC BY-SA 4.0 and code samples under GPL-3.0, so a curated copy can sit in
  this public repository with its notice.
- Eight parts, 47 chapters, about 94,000 words. Chapter 47, on building the book itself,
  is left out.

## The layers

| Layer | Role | Per passage | How it grows |
| --- | --- | --- | --- |
| **Provenance** | Where the passage comes from | one path | A new source or edition is a new path; nothing else changes |
| **Aspect** (top tier) | The task area | one | Rarely changes. MP1's five categories are a fixed view of it |
| **Subject** | What the passage acts on, as a tree | one or more | New topics are new branches and leaves |
| **Content type** | What kind of text it is | one | Stable |
| **Difficulty** | How advanced the passage is | one | Core, intermediate, advanced |
| **Software** (later) | Which product it is about | one or more | One value per platform component |

A passage is one `##` section of a chapter. The book already cuts its chapters the same
way: Concepts, then procedures, then "… in full" panel references, then Common problems,
then Checkpoint.

## Rules that keep it extensible

1. **Stable IDs.** Every value has an ID, such as `aspect.modeling` or
   `subject.elements.walls`. The label shown to people can change; the ID never does.
2. **Adding is free.** A new Subject leaf or branch, or a new source, needs no other
   change.
3. **Renaming, merging or splitting needs a mapping.** The old ID points to its new IDs,
   and the taxonomy version goes up. Each run records the version it used, so earlier
   runs stay comparable.
4. **Provenance gives defaults, not rules.** Each part of a source maps to a default
   Aspect to speed up curation, and a single passage can override it.
5. **Projections for the course.** A mini project that needs fixed categories reads them
   through a projection, a fixed map from Aspect to its categories. MP1's five categories
   are the first projection. If a later version adds Aspects, MP1 runs still map onto
   the same five, so the 20% rule and the before and after comparison hold.

## Provenance

The path is `source / edition / part / chapter / section`, for example
`bonsai-book / v1 / part-3-building-elements / 12-walls / draw-the-ground-floor-walls`.
The passage also stores the source commit, so the exact text can always be found again.
Other sources (the Bonsai documentation, the Blender Manual, v2) are new paths under the
same scheme.

## Aspect (top tier, one per passage)

| ID | Covers | v1 default parts (chapters) | v1 procedure sections |
| --- | --- | --- | --- |
| `aspect.setup_interface` | Installing, interface and navigation, creating a project, schemas and units, spatial structure, grids and levels, georeferencing, libraries | 1 · Foundations (2–4, 6), 2 · Setup (7–11) | 22 |
| `aspect.modeling` | Building elements and their tools, service runs | 3 · Elements (12–19); chapter 35 | 32 |
| `aspect.ifc_data_materials` | IFC concepts, types, materials, property sets, classification, bulk editing, validation | 4 · Data (20–25); chapter 1 | 20 |
| `aspect.documentation_analysis` | Drawings, annotation, styles, sheets, schedules, take-off, costs, 4D, structural analysis, facility management | 5 · Drawings (26–30), 6 · Analysis (31–34, 36) | 31 |
| `aspect.coordination_files` | Exploring received models, federation, patching, clashes, BCF, interoperability, large models, scripting, revisions | 7 · Coordination (37–42), 8 · Extending (43–45); chapter 5 | 20 |
| `aspect.visualization` | Rendering and presentation: render styles, appearance, render scenes, cameras and lighting, stills and animations | chapter 46 (in v2, its own topic in the Advanced section) | 3 |

**Chapters that differ from their part's default:**
- chapter 1 (BIM and IFC) goes to `ifc_data_materials`
- chapter 5 (exploring a received model) goes to `coordination_files`
- chapter 35 (services) goes to `modeling`
- chapter 46 (rendering) goes to `visualization`

**MP1 projection (`projection.mp1-v1`):** six Aspects onto the brief's five categories.

| MP1 category | Aspects |
| --- | --- |
| 1 | `setup_interface` |
| 2 | `modeling` |
| 3 | `ifc_data_materials` |
| 4 | `documentation_analysis` and `visualization` |
| 5 | `coordination_files` |

Visualization has only 3 procedure sections in v1, far too few to carry 20% of a run on
its own, so the projection folds it into category 4. Every MP1 category then has at
least 20 procedure sections, enough for 16 slots each in an 80-slot run. A later project
with enough v2 material can use a projection that keeps visualization separate. That
needs no renaming, and earlier runs stay comparable.

## Subject (a tree, one or more per passage)

A passage takes the deepest node that fits. Leaves added for v2 don't change the
branches.

```
subject
├── elements
│   ├── walls           ├── slabs          ├── roofs
│   ├── columns_beams   ├── openings       ├── stairs_railings
│   ├── coverings       ├── spaces_zones   └── furniture_custom
├── systems
│   ├── services        (ducts, runs, ports, systems; v1 chapter 35)
│   └── structural
├── project_frame
│   ├── project_file    ├── spatial_structure
│   ├── grids_levels    └── site_georef
├── data
│   ├── types           ├── materials      ├── properties
│   ├── classification  └── validation
├── outputs
│   ├── drawings        ├── annotation     ├── sheets
│   ├── schedules       ├── quantities     ├── costs
│   └── work_schedules
├── exchange
│   ├── links_federation ├── clashes_bcf   ├── scripting
│   └── revisions
├── visualization
│   ├── render_styles   ├── appearance     (surface styles, textures; tag data › materials too)
│   ├── render_scene    (scenes, cameras, lighting)
│   └── output          (stills, animations)
├── interface           (panels, tools, menus, hotkeys)
└── whole_model         (acts on no single thing)
```

**Kept out of v1 for now:** `systems.electrical` and its leaves, because v1 has no
electrical chapter (chapter 35 covers service runs). They are added when a source
covers them.

## Content type (one per passage)

This layer follows the book's own headings, so a script assigns it first and Chad checks
the result.

| ID | Book sections | Use in the redo |
| --- | --- | --- |
| `type.procedure` | Sections with numbered steps | Main source for generated Q&A. D1 judges against its steps |
| `type.concept` | "Concepts", chapter 1, explanation without steps | Context; a Q&A only for "what is" questions |
| `type.reference` | "… in full" panel references | Evidence for D3 (exact control names) |
| `type.troubleshooting` | "Common problems", "What can go wrong" | Evidence for D2, and the source of troubleshooting questions |
| `type.excluded` | "Checkpoint", "Next", "Summary", part index pages | Not curated |

**Outside the taxonomy:**
- The **hotkeys appendix** is the shortcut reference (D3).
- The **glossary** normalizes terms.
- **Upstream errata** and chapter 47 are left out.

## Difficulty (one per passage)

| ID | Meaning |
| --- | --- |
| `level.core` | Needs only the foundations: the interface, a first project, basic navigation |
| `level.intermediate` | Assumes a working project and the core tools |
| `level.advanced` | Assumes earlier parts, scripting or specialist tools, or is filed as advanced in the source |

**Defaults by provenance, overridden per passage:**
- **v1:** Part 1 (Foundations) is core; Parts 2 to 7 are intermediate; Part 8
  (Extending) and chapter 46 are advanced.
- **v2** is three books, and v1 is its Book 1:
  - Book 1 (Core) keeps the v1 defaults.
  - Book 2 (Intermediate) defaults to intermediate.
  - Book 3 (Advanced) defaults to advanced.

The level names follow the v2 books.

Difficulty becomes a segment in the analysis and a balance check in generation, so a run
isn't all core material. It doesn't replace Aspect.

## Software (later)

For v1 every passage is `software.bonsai`, with Blender as its host. The layer exists so
that other AEC platform components can use the same taxonomy without changing it.

## What curation adds to each passage

Each curated passage is stored with:
- `provenance`, `aspect`, `subjects`, `content_type` and `difficulty` (stable IDs)
- `taxonomy_version`
- `starting_state`: what must exist before step 1. The book builds one reference
  building chapter by chapter, so this is written out. It fixes D5.
- `risks`: taken from the chapter's Common problems section. This fixes D2.
- `controls`: the panel, tool and menu names the passage uses, checked against the
  reference sections. This fixes D3.
- `version`: Bonsai 0.9.0post1, Blender 5.2.

## How the layers are used

- **Generation:** an 80-slot run takes 16 slots from each Aspect (through the MP1
  projection), spread across Subjects, from procedure and troubleshooting passages.
- **Gate and charts:** the gate checks the projected distribution against the 20%
  reference.
- **Analysis:** segments by Aspect, Subject branch, content type, difficulty and
  generator prompt version, so every Phase B entry can name its worst segment.
- **Later projects:** the IDs become retrieval filters for the chunking and RAG projects
  and the chatbot.

## Format

On approval the taxonomy becomes a versioned file, `config/taxonomy.toml`. It holds the
IDs and labels, the Subject tree, each source's default map from part to Aspect, the
per-chapter overrides, the difficulty defaults, and the projections. The gate and the analysis read it, and its
SHA-256 goes into every run record.

## Approval record (December 9, 2026)

- **Aspect:** six Aspects, with Aspect as the top tier and the book's sections as
  provenance.
- **Subjects:** the list stands. The visualization branch comes from v2; everything
  else is in v1.
- **Content types:** a script assigns them first, and Chad checks the result.
- **Difficulty:** the defaults are as above. v1 is Book 1 (Core) of v2, Book 2 is
  Intermediate and Book 3 is Advanced.
