import re
from pathlib import Path

from marketing_producer.spec.catalog import ILLUSTRATION_DOC, LAYOUT_CATALOG, STAGING_EXAMPLE
from pydantic import TypeAdapter
from stensor_contracts.marketing.video import (
    ILLUSTRATION_NAMES,
    KIND_LAYOUTS,
    SCENE_LAYOUTS,
    VISUAL_KIND_HELP,
    VISUAL_KINDS,
    Scene,
    Shot,
    ShotMotion,
)

RENDERER = Path(__file__).resolve().parents[5] / "services/tools/renderer/remotion/blocks/layouts.tsx"


def test_every_layout_is_documented_and_its_example_is_valid():
    assert {e.layout for e in LAYOUT_CATALOG} == set(SCENE_LAYOUTS)
    adapter = TypeAdapter(Scene)
    for entry in LAYOUT_CATALOG:
        assert adapter.validate_python(entry.example).layout == entry.layout, entry.layout


def test_every_illustration_is_described():
    assert set(ILLUSTRATION_DOC) <= set(ILLUSTRATION_NAMES)
    assert {n for n in ILLUSTRATION_NAMES if n not in {"check", "cross"}} == set(ILLUSTRATION_DOC)


def test_every_visual_kind_has_help_and_known_layouts():
    assert set(VISUAL_KIND_HELP) == set(VISUAL_KINDS) == set(KIND_LAYOUTS)
    assert {x for layouts in KIND_LAYOUTS.values() for x in layouts} <= set(SCENE_LAYOUTS)


def test_the_renderer_draws_every_layout():
    cases = set(re.findall(r'case "(\w+)":', RENDERER.read_text("utf-8")))
    assert set(SCENE_LAYOUTS) <= cases


def test_the_staging_example_is_valid():
    ShotMotion.model_validate(STAGING_EXAMPLE["motion"])
    shots = [Shot.model_validate(s) for s in STAGING_EXAMPLE["shots"]]
    assert [s.from_sentence for s in shots] == [1, None] and shots[1].from_phrase
