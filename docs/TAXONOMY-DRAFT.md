# Curation taxonomy for the MP1 redo: draft for approval

Draft for Chad's approval, December 9, 2026 (D-PLAN.76). Nothing is curated until it is
approved.

**Source:** *Bonsai BIM for Blender*, v1, at commit `bbc6d4c` of
[cjosewski/bonsai-book](https://github.com/cjosewski/bonsai-book).
- Pinned to Bonsai 0.9.0post1 and Blender 5.2, the same setup as the first run.
- Text under CC BY-SA 4.0 and code samples under GPL-3.0, so a curated copy can sit in
  this public repository with its notice.
- Eight parts, 47 chapters, about 94,000 words. Chapter 47, on building the book itself,
  is left out.

## How it works

Every curated passage gets exactly one **bucket**, which is its place in the book. It
also gets labels from three closed lists:
- **Aspect** (one per passage). This is the top level. Its five values are the five
  categories the brief requires, so each must make up at least 20% of a generated set.
- **Subject** (one or more). What the passage acts on.
- **Content type** (one). What kind of text it is, which sets what a good answer looks
  like.

A passage is one `##` section of a chapter. The book already cuts its chapters the same
way: Concepts, then procedures, then "… in full" panel references, then Common problems,
then Checkpoint.

## Facet 1: Aspect (top level, one per passage)

| Aspect | What it covers | Chapters | Procedure sections |
| --- | --- | --- | --- |
| `setup_interface` | Installing, the interface and navigation, creating a project, schemas and units, spatial structure, grids and levels, georeferencing, libraries | 2–4, 6–11 | 22 |
| `modeling` | Building elements and their tools: walls, slabs and roofs, columns and beams, openings, stairs, coverings, spaces, custom elements, service runs | 12–19, 35 | 32 |
| `ifc_data_materials` | IFC concepts, types and occurrences, materials, layers and profiles, property sets, classification and bSDD, bulk editing, IDS validation | 1, 20–25 | 20 |
| `documentation_analysis` | Drawings, annotation, drawing styles, sheets, schedules, quantity take-off, costs, 4D, structural analysis, facility management, rendering | 26–34, 36, 46 | 34 |
| `coordination_files` | Exploring a received model, federation, merging and patching, clashes, BCF, interoperability, large models, IfcOpenShell scripts, ifcpatch, Git and revisions | 5, 37–45 | 20 |

Every Aspect has at least 20 procedure sections, which is enough for 16 slots each in an
80-slot run without reusing a section more than once.

## Facet 2: Subject (one or more per passage)

A closed list. A passage that acts on no single thing takes `whole_model`.

- **Building elements:** `walls`, `slabs`, `roofs`, `columns_beams`, `openings`
  (doors and windows), `stairs_railings`, `coverings`, `spaces_zones`, `furniture_custom`
- **Systems:** `services` (ducts, runs, ports, systems), `structural`
- **Project frame:** `project_file`, `spatial_structure`, `grids_levels`, `site_georef`
- **Data:** `types`, `materials`, `properties`, `classification`, `validation`
- **Outputs:** `drawings`, `annotation`, `sheets`, `schedules`, `quantities`, `costs`,
  `work_schedules`
- **Exchange:** `links_federation`, `clashes_bcf`, `scripting`, `revisions`
- **Interface:** `interface` (panels, tools, menus, hotkeys)
- **Fallback:** `whole_model`

You named electrical as an example. The book covers service runs (ducts, ports, systems)
in chapter 35 but has **no electrical chapter**, so `electrical` stays off the list
until a chapter covers it.

## Facet 3: Content type (one per passage)

This facet follows the book's own headings, so a script can assign it first and you
check the result.

| Content type | Book sections | Use in the redo |
| --- | --- | --- |
| `procedure` | Sections with numbered steps | Main source for generated Q&A. D1 judges against its steps |
| `concept` | "Concepts", chapter 1, explanation without steps | Context for procedures; a Q&A only if the question asks "what is" |
| `reference` | "… in full" panel references | Evidence for D3 (exact control names); not a Q&A source on its own |
| `troubleshooting` | "Common problems", "What can go wrong" | Evidence for D2 (the specific risk) and the source of troubleshooting questions |
| `excluded` | "Checkpoint", "Next", "Summary", part index pages | Not curated |

**Outside the taxonomy:**
- The **hotkeys appendix** is the reference list for checking shortcuts (D3).
- The **glossary** is used to normalize terms.
- **Upstream errata** and chapter 47 (building the book itself) are left out.

## What curation adds to each passage

Each curated passage is stored with these fields:
- `bucket`
- `aspect`, `subjects` and `content_type`
- `starting_state`: what must exist before step 1, written out. The book builds one
  reference building chapter by chapter, so most procedures depend on the previous
  checkpoint. Stating it fixes D5.
- `risks`: copied from the chapter's Common problems section. This fixes D2.
- `controls`: the panel, tool and menu names the passage uses, checked against the
  reference sections. This fixes D3.
- `version`: Bonsai 0.9.0post1, Blender 5.2.

Making each passage self-contained this way is the curation step the instructor said the
first run lacked.

## How the facets are used

- **Generation:** an 80-slot run draws 16 slots from each Aspect, spread across
  Subjects, from `procedure` and `troubleshooting` passages.
- **Gate and charts:** the gate checks the Aspect distribution against the 20% reference,
  and the category chart plots Aspect.
- **Phase B:** analysis segments by Aspect, Subject, content type and generator prompt
  version, so each entry can name its worst segment.
- **Later projects:** the same labels become retrieval filters for the chunking and RAG
  projects and the chatbot.

## Questions for approval

1. Are the five Aspect values and their chapter split right? Chapter 1 (BIM and IFC) is
   under `ifc_data_materials`, chapter 5 (exploring a received model) under
   `coordination_files`, and chapter 46 (rendering) under `documentation_analysis`.
2. Should anything be added to or removed from the Subject list?
3. Is the content-type mapping from the book's headings acceptable as a script's first
   pass, with you checking it?
4. Should difficulty (beginner to advanced) be a facet? The draft leaves it out to keep
   the lists small.
