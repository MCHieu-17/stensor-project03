import json
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError
from stensor_contracts.marketing.format import (
    FormatIndex,
    FormatProfile,
    default_format_profile,
    format_profile_issues,
)
from stensor_contracts.marketing.research import ResearchDecision, ResearchDecisionWire
from stensor_contracts.marketing.video import (
    ILLUSTRATION_NAMES,
    SCENE_LAYOUTS,
    ExplainerProps,
    PlanVariant,
    Scene,
)
from stensor_contracts.tasks import TaskEvent, TaskStatus

LEGACY_FORMATS = Path(__file__).resolve().parents[3] / "apps" / "backend" / "departments" / "marketing" / "fixtures" / "legacy_formats"


def _variant(**over):
    data = {
        "angle": "Góc nhìn mới",
        "title": "World model là gì",
        "hook": "Bạn có biết AI đang học thế giới?",
        "captions": [
            {"platform": p, "caption": "Một caption đủ dài để hợp lệ nhé", "hashtags": ["#ai"]}
            for p in ("tiktok", "reels", "shorts")
        ],
        "whyItWorks": "Dễ hiểu, gần gũi, có ví dụ.",
        "estDurationSec": 60,
        "outline": [
            {"label": f"Ch {i}", "narration": "x" * 45, "visualIdea": "một hình minh hoạ"}
            for i in range(4)
        ],
    }
    return {**data, **over}


def test_plan_variant_camel_roundtrip():
    variant = PlanVariant.model_validate(_variant())
    wire = variant.wire()
    assert wire["whyItWorks"] and wire["outline"][0]["visualIdea"]
    assert "why_it_works" not in wire
    assert PlanVariant.model_validate(wire) == variant


def test_plan_variant_keeps_one_caption_per_platform():
    variant = PlanVariant.model_validate(_variant())
    assert [c.platform for c in variant.captions] == ["tiktok", "reels", "shorts"]


def test_plan_variant_rejects_a_bad_caption_but_allows_none_yet():
    bad = _variant()
    bad["captions"][0]["platform"] = "myspace"
    with pytest.raises(ValidationError):
        PlanVariant.model_validate(bad)
    # captions are written after the plan is picked, so a fresh plan has none
    assert PlanVariant.model_validate(_variant(captions=[])).captions == []
    with pytest.raises(ValidationError):
        PlanVariant.model_validate(
            _variant(captions=[{"platform": "tiktok", "caption": "Một caption đủ dài nhé", "hashtags": []}])
        )


def test_scene_union_discriminates_and_enforces_limits():
    adapter = TypeAdapter(Scene)
    scene = adapter.validate_python(
        {"layout": "statHero", "value": "42", "unit": "%", "label": "một nhãn"}
    )
    assert scene.layout == "statHero"
    with pytest.raises(ValidationError):
        adapter.validate_python(
            {"layout": "statHero", "value": "x" * 11, "unit": "%", "label": "l"}
        )
    with pytest.raises(ValidationError):
        adapter.validate_python({"layout": "nope"})


def test_all_scene_layouts_and_illustrations_registered():
    assert len(SCENE_LAYOUTS) == 17
    assert len(ILLUSTRATION_NAMES) == 26


def test_research_decision_wire_infers_needs_search():
    wire = ResearchDecisionWire.model_validate(
        {"reason": "tin mới", "queries": [{"q": "world model 2026"}]}
    )
    assert wire.normalize().needs_search is True
    with pytest.raises(ValidationError):
        ResearchDecision.model_validate({"needsSearch": True, "reason": "cần tìm", "queries": []})


def test_legacy_format_profile_is_valid_and_roundtrips():
    raw = json.loads((LEGACY_FORMATS / "v1.json").read_text(encoding="utf-8"))
    profile = FormatProfile.model_validate(raw)
    assert format_profile_issues(profile) == []
    # lossless against the stored legacy JSON (wire() drops nulls, basedOn is nullable)
    # v1 files are upgraded on load: the version number and the new soft-tolerance default appear
    # (and the sections added later come with their defaults: sentence cap, audio rules)
    upgraded = {**raw, "schemaVersion": 2, "limits": {"wordsTolerancePct": 15, "sentenceWordsMax": 24, **raw["limits"]}}
    upgraded["sourcePolicy"] = {"defaultText": "stensor tổng hợp", "generalSourcesMax": 2}  # the per-chapter cap is gone
    wire = {**profile.wire(), "basedOn": None}
    audio = wire.pop("audio")
    assert wire == upgraded
    assert audio["lexicon"]["GPU"] == "gi pi iu" and audio["bgm"]["duckTo"] == 0.45 and audio["sfx"]["maxPerVideo"] == 6


def test_legacy_format_index_is_valid():
    raw = json.loads((LEGACY_FORMATS / "index.json").read_text(encoding="utf-8"))
    assert FormatIndex.model_validate(raw).active.startswith("v")


def test_format_profile_cross_field_rule_fires():
    raw = json.loads((LEGACY_FORMATS / "v1.json").read_text(encoding="utf-8"))
    raw["limits"]["durationSecMax"] = 45
    with pytest.raises(ValidationError, match="Thời lượng tối đa"):
        FormatProfile.model_validate(raw)


def test_explainer_props_json_schema_exports():
    schema = ExplainerProps.model_json_schema(by_alias=True)
    assert "chapters" in schema["properties"] and "mediaBase" in schema["properties"]


def test_task_event_and_status():
    event = TaskEvent(task_id="t1", type="progress", progress=0.5)
    assert event.model_dump(mode="json")["type"] == "progress"
    with pytest.raises(ValidationError):
        TaskEvent(task_id="t1", type="progress", progress=1.5)
    assert TaskStatus.SUCCEEDED.terminal and not TaskStatus.RUNNING.terminal


def test_generated_schemas_are_up_to_date():
    """Fails when a contract changed but `make contracts` was not run."""
    import importlib.util

    root = Path(__file__).resolve().parents[3]
    spec = importlib.util.spec_from_file_location(
        "gen_contracts", root / "scripts" / "gen_contracts.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    committed = json.loads((root / "packages/contracts/generated/schemas.json").read_text("utf-8"))
    assert module.build_schema() == committed


# ------------------------------------------------------------------ rule cards


def test_cards_are_deterministic_and_carry_every_rule():
    from stensor_contracts.marketing.cards import INVARIANTS, director_card, planner_card

    profile = default_format_profile()
    assert planner_card(profile) == planner_card(default_format_profile())  # cacheable prefix
    card, director = planner_card(profile), director_card(profile)
    L = profile.limits
    for needle in (str(L.narration_words_max), str(L.narration_words_total_max), str(L.caption_chars_max),
                   profile.language.tone, profile.visual.brief, profile.structure[0].label,
                   profile.brand.wordmark, "52"):  # 52 = soft maximum (45 + 15 %)
        assert needle in card
    for layout in profile.visual.layout_policy.first + profile.visual.layout_policy.last:
        assert layout in director
    assert all(b.goal in director for b in profile.structure)  # the director knows each beat's goal
    assert INVARIANTS in card


def test_cards_do_not_repeat_what_the_system_already_forces():
    from stensor_contracts.marketing.cards import planner_card

    profile = default_format_profile()
    card = planner_card(profile)
    # the default profile restates these as rules; the card prints each invariant only once
    assert card.count("dấu ba chấm") == 1 and card.count("markdown") == 1
    assert "Viết số bằng chữ trong lời thoại." not in card  # replaced by the numbersAsWords line
    assert "Tiếng Việt tự nhiên" in card  # a real format rule survives


def test_cards_follow_the_profile_not_hardcoded_text():
    from stensor_contracts.marketing.cards import planner_card

    base = default_format_profile()
    raw = base.model_dump(mode="json", by_alias=True)
    raw["language"]["numbersAsWords"] = False
    raw["language"]["rules"] = [*raw["language"]["rules"], "Luôn gọi người xem là bạn."]
    card = planner_card(FormatProfile.model_validate(raw))
    assert "Luôn gọi người xem là bạn." in card and "giọng đọc đọc đúng chữ số" in card
    assert "năm hai nghìn" not in card


def test_v1_profiles_upgrade_on_load():
    raw = default_format_profile().model_dump(mode="json", by_alias=True)
    raw["schemaVersion"] = 1
    del raw["limits"]["wordsTolerancePct"]
    profile = FormatProfile.model_validate(raw)
    assert profile.schema_version == 2 and profile.limits.words_tolerance_pct == 15


# ------------------------------------------------------------------ every audio rule has a reader


def test_every_audio_rule_is_read_by_the_producer_or_the_renderer():
    """A rule nobody reads is a lie in the UI: editing it would change nothing."""
    from stensor_contracts.marketing.format import AudioRules, BgmRules, SfxRules

    root = Path(__file__).resolve().parents[3]
    sources = "\n".join(
        p.read_text("utf-8")
        for folder in ("services/agents/marketing/producer/marketing_producer", "services/tools/renderer/remotion")
        for p in (root / folder).rglob("*")
        if p.suffix in {".py", ".ts", ".tsx"} and "tests" not in p.parts
    )
    nested = {"bgm": BgmRules, "sfx": SfxRules}
    plain = [name for name in AudioRules.model_fields if name not in nested]
    missing = [f"audio.{name}" for name in plain if f"audio.{name}" not in sources]
    for group, model in nested.items():  # these are read as <group>.<field> (rules.bgm.moods, …)
        missing += [f"{group}.{name}" for name in model.model_fields if f"{group}.{name}" not in sources]
    assert not missing, f"nobody reads: {missing}"
