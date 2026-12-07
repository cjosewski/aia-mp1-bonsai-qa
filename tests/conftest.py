"""Shared test helpers: a scripted fake endpoint and a tiny docs tree."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from mp1.llm import LLMSettings, StructuredLLM
from mp1.sections import build_pack, load_categories, load_source, pack_digest

GOOD_ITEM = {
    "question": "How do I add a door to a wall?",
    "answer": "Select the wall, place the 3D cursor, then use the Create Door tool and press Add.",
    "equipment_problem": "Adding a door to an existing wall",
    "tools_required": ["Create Door tool"],
    "steps": ["Select the wall.", "Set the 3D cursor on the wall.", "Click Create Door, then Add."],
    "safety_info": "Select the wall first, or the void relation is not created.",
    "tips": ["Press SHIFT+A to add the door without the mouse."],
}


# Written from the door section of the test docs: every name and shortcut is in it.
DOOR_ITEM = {
    "question": "How do I add a door to a wall in Bonsai?",
    "answer": (
        "Select the wall that should hold the door and set the 3D cursor on the wall where "
        "the door belongs. Click the Create Door tool in the Bonsai toolbar, then click Add "
        "or press Shift+A to create a door with its own type. Adjust the width and height of "
        "the door with the parameters in the top bar."
    ),
    "equipment_problem": "Adding a door to an existing wall",
    "tools_required": ["Create Door tool", "3D cursor", "Add button (Shift+A)"],
    "steps": [
        "Select the wall where the door should go.",
        "Set the 3D cursor on the wall at the door location.",
        "Click the Create Door tool in the Bonsai toolbar, then click Add or press Shift+A.",
        "Adjust the door width and height in the top bar.",
    ],
    "safety_info": (
        "Select the wall before you add the door: without a selected wall the void relation "
        "is not created, and the door does not cut an opening in the wall."
    ),
    "tips": [
        (
            "Selecting the wall first makes Bonsai create the void relation, so no opening "
            "has to be modelled by hand."
        )
    ],
}

# Written from the saving page of the test docs.
SAVE_ITEM = {
    "question": "How do I save my IFC project for the first time?",
    "answer": (
        "Select the file type IFC and set the schema, then use File > Save IFC Project, "
        "choose a folder, type a file name and click Save. Press Ctrl+S to save again "
        "later. Load the saved file in a viewer afterwards to check that the model is "
        "complete and that every storey is present."
    ),
    "equipment_problem": "Saving an IFC project for the first time",
    "tools_required": ["File > Save IFC Project", "Ctrl+S"],
    "steps": [
        "Select the file type IFC and set the schema.",
        "Choose File > Save IFC Project and pick a folder.",
        "Type a file name and click Save.",
        "Load the saved file in a viewer and check every storey.",
    ],
    "safety_info": (
        "Set the schema before the first save and open the saved file in a viewer "
        "afterwards: a storey that is missing there is missing from the IFC file."
    ),
    "tips": ["Use Save As when you want to keep the earlier file next to the new one."],
}


def completion(content: str, model: str = "fake-model", finish_reason: str = "stop") -> dict:
    return {
        "id": "cmpl-test",
        "object": "chat.completion",
        "created": 1,
        "model": model,
        "choices": [
            {
                "index": 0,
                "finish_reason": finish_reason,
                "message": {"role": "assistant", "content": content},
            }
        ],
        "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
    }


class FakeEndpoint:
    """Answers chat requests from a script: a JSON-able dict, raw text or an HTTP status.

    A ("length", text) pair is an answer that the output limit cut off.
    """

    def __init__(self, script: list) -> None:
        self.script = list(script)
        self.requests: list[dict] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(json.loads(request.content))
        if not self.script:
            raise AssertionError("fake endpoint ran out of scripted responses")
        reply = self.script.pop(0)
        if isinstance(reply, int):
            return httpx.Response(reply, json={"error": {"message": "scripted failure"}})
        finish = "stop"
        if isinstance(reply, tuple):
            finish, reply = reply
        text = reply if isinstance(reply, str) else json.dumps(reply)
        return httpx.Response(200, json=completion(text, finish_reason=finish))

    def llm(self, **overrides) -> StructuredLLM:
        defaults = {
            "base_url": "http://fake.test/v1",
            "model": "fake-model",
            "temperature": 0.7,
            "backoff_seconds": 0,
        }
        settings = LLMSettings(**{**defaults, **overrides})
        client = httpx.Client(transport=httpx.MockTransport(self.handler))
        return StructuredLLM(settings, http_client=client)


@pytest.fixture
def fake_endpoint():
    return FakeEndpoint


DOOR_SECTION, SAVING_SECTION = "guides/door#adding-a-door", "guides/saving#saving"


def make_gated_run(tmp_path: Path, sections, per_category: int = 3, gate_pass: bool = True) -> Path:
    """A run directory as the gate leaves it, with per_category items in each category."""
    run_dir = tmp_path / "runs" / "base"
    run_dir.mkdir(parents=True)
    manifest = {"run_id": "base", "sections_sha256": pack_digest(sections)}
    (run_dir / "run.json").write_text(json.dumps(manifest), encoding="utf-8")
    report = {"gate_pass": gate_pass}
    (run_dir / "gate_report.json").write_text(json.dumps(report), encoding="utf-8")
    with (run_dir / "retained.jsonl").open("w", encoding="utf-8") as handle:
        for slot in range(per_category * 2):
            category, section_id = (("modeling", DOOR_SECTION), ("files", SAVING_SECTION))[slot % 2]
            row = {
                "trace_id": f"base-{slot:03d}",
                "run_id": "base",
                "category": category,
                "section_id": section_id,
                "source": "test-docs",
                "item": {**GOOD_ITEM, "question": f"Question number {slot}?"},
            }
            handle.write(json.dumps(row) + "\n")
    return run_dir


PAGE_A = """\
Door
====

A door is a wall opening that allows passage between spaces.

Adding a Door
-------------

1. Select the wall where you want to place the door.
2. Set the 3D cursor on the wall at the desired door location.
3. Click on the "Create Door" tool in the Bonsai toolbar.
4. Click :guilabel:`Add` (or press :kbd:`Shift+A`) to create a door with its own type.
5. Adjust the door's width and height using the parameters in the top bar.

.. note::
   Selecting the wall first creates the void relation automatically.

.. image:: images/door.png

Background
----------

Doors affect circulation and accessibility in a building design.
"""

PAGE_B = """\
Saving
======

Save the project with :menuselection:`File --> Save IFC Project`. Choose a folder,
type a file name and click Save. Use Save As to keep the earlier file, and open the
saved file again to check it. Press :kbd:`Ctrl+S` to save again later, and enable
auto-save in the preferences if you want Bonsai to save for you. Select the file type
IFC and set the schema before you save for the first time, then load the file in a
viewer to check that the model is complete and that every storey is present, with the
same names and the same elevations that you entered in the spatial structure panel.
"""


SETUP = "Blender 5.2 with Bonsai 0.9.0-post1, IFC schema IFC4"


@pytest.fixture
def docs_tree(tmp_path: Path) -> tuple[Path, Path]:
    """A two-category docs tree and its categories file."""
    docs = tmp_path / "docs"
    (docs / "guides").mkdir(parents=True)
    (docs / "guides" / "door.rst").write_text(PAGE_A, encoding="utf-8")
    (docs / "guides" / "saving.rst").write_text(PAGE_B, encoding="utf-8")
    categories = tmp_path / "categories.toml"
    categories.write_text(
        f'[source]\nid = "test-docs"\ntitle = "Test docs"\nsetup = "{SETUP}"\n\n'
        '[[category]]\nid = "modeling"\nname = "Modeling"\ndescription = "Doors"\n'
        'pages = ["guides/door.rst"]\n\n'
        '[[category]]\nid = "files"\nname = "Files"\ndescription = "Saving"\n'
        'pages = ["guides/saving.rst"]\n',
        encoding="utf-8",
    )
    return docs, categories


@pytest.fixture
def pack(docs_tree):
    """The categories and the section pack of the test docs tree."""
    docs, categories_path = docs_tree
    categories = load_categories(categories_path)
    return categories, build_pack(docs, categories, load_source(categories_path))
