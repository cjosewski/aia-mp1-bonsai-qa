from pathlib import Path

from mp1.config import load_config
from mp1.gate import CHECKS, load_gate_config
from mp1.sections import load_categories, load_source

ROOT = Path(__file__).resolve().parents[1]


def test_example_config_loads():
    config = load_config(ROOT / "config.example.toml")
    assert config.judge is not None
    assert config.judge.temperature < config.generator.temperature
    assert config.run.sections_paths[0] == Path("data/sections.jsonl")


def test_categories_file_has_five_categories_and_a_source():
    categories = load_categories(ROOT / "config" / "categories.toml")
    assert len(categories) == 5 and all(c.pages for c in categories)
    source = load_source(ROOT / "config" / "categories.toml")
    assert source.id == "bonsai-docs" and "Bonsai 0.9.0-post1" in source.setup


def test_gate_settings_load_and_cover_every_dimension():
    config, digest = load_gate_config(ROOT / "config" / "gate.toml")
    assert config.version == "gate-v1" and len(digest) == 64
    assert config.min_category_share == 0.18 and config.min_schema_validity == 0.95
    assert config.generic_safety_phrases and config.generic_tip_phrases
    assert config.out_of_scope_tools and config.hedge_phrases
    # At least one per-item check for each of the six dimensions.
    assert {name[:2] for name in CHECKS if name != "schema"} == {f"d{i}" for i in range(1, 7)}
