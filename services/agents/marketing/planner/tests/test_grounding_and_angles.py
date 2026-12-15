"""P3: cited facts, invented-number check, derived credits and the angle-selection step."""

import json

from marketing_planner.planning.angles import AnglePlan, choose_angles
from marketing_planner.planning.briefs import fallback_briefs, has_reliable_number
from marketing_planner.planning.generate import generate_plans, prepare_variant
from marketing_planner.planning.grounding import ground_variant
from marketing_planner.planning.lint import lint_plan_final
from marketing_planner.planning.numbers import allowed_numbers, canonical, numbers_in, unsupported
from marketing_planner.research.prompt import build_research_block
from marketing_planner.research.refs import build_refs, publisher_of
from marketing_planner.research.sources import apply_source_policy
from stensor_agent_kit import LLMClient
from stensor_contracts.marketing.research import ResearchBundle

from .conftest import BASE_TEXT, valid_variant, with_chapter
from .test_repair_and_flow import llm_with


def research(numbers=True) -> ResearchBundle:
    return ResearchBundle.model_validate(
        {
            "decision": {"needsSearch": True, "reason": "Có số liệu mới.", "confidence": "high",
                         "queries": [{"q": "test"}], "mustVerify": []},
            "provider": "tavily", "queries": ["test"], "createdAt": "2026-12-14T00:00:00.000Z",
            "summary": "Tóm tắt dài đủ mười ký tự",
            "facts": [{"claim": "Genie 4 ra mắt cuối năm 2026", "sourceIds": ["s1"], "confidence": "high"}],
            "numbers": [
                {"value": "867", "unit": "tham số", "context": "bộ điều khiển nhỏ", "sourceIds": ["s2"],
                 "confidence": "high"},
                {"value": "1,2", "unit": "triệu", "context": "người dùng", "sourceIds": ["s1"], "confidence": "medium"},
            ] if numbers else [],
            "timeline": [{"date": "2018", "event": "mô hình đầu tiên", "sourceIds": ["s1"]}],
            "caveats": [],
            "sources": [
                {"id": "s1", "title": "World model", "url": "https://www.theverge.com/a", "publisher": "The Verge", "score": 0.8},
                {"id": "s2", "title": "NVIDIA", "url": "https://nvidia.com/n", "publisher": "NVIDIA", "score": 0.7},
            ],
        }
    )  # fmt: skip


# ------------------------------------------------------------------ numbers


def test_numbers_compare_by_value_not_by_spelling():
    assert canonical("1.200") == canonical("1,200") == "1200"
    assert canonical("1,2") == canonical("1.20") == "1.2"
    assert canonical("007") == "7"
    assert numbers_in("Năm 2018, 867 tham số, 30% và 1,2 triệu; lại 867.") == ["2018", "867", "30", "1.2"]
    assert numbers_in("không có số nào ở đây") == []


def test_only_figures_from_the_research_or_the_idea_are_allowed():
    refs = build_refs(research())
    allowed = allowed_numbers(refs, "World model 2026")
    assert unsupported("Có 867 tham số từ năm 2018 và 3 bước, 12 hãng.", allowed) == ["12"]
    assert unsupported("Hơn 1.2 triệu người dùng vào năm 2026.", allowed) == []
    assert unsupported("Khoảng 100% đúng, 10 lần.", allowed) == []  # common small figures
    assert unsupported("Có 86 tham số.", allowed) == ["86"]  # 86 is not 867


def test_refs_have_stable_ids_that_the_prompt_shows():
    refs = {r.id: r for r in build_refs(research())}
    assert set(refs) == {"F1", "N1", "N2", "T1"}
    block = build_research_block(research())
    assert "- F1 [s1 · The Verge]" in block and "- N1 867 tham số" in block and "- T1 2018" in block
    assert publisher_of(["N1"], research()) == "NVIDIA" and publisher_of(["Z9"], research()) is None


# ------------------------------------------------------------------ credits from facts


def test_credit_is_derived_from_cited_facts_and_unknown_ids_are_dropped():
    v = with_chapter(valid_variant(), 1, facts=["N1", "Z9"], source="Blog ngẫu nhiên")
    out, dropped = apply_source_policy(v, research())
    assert out.outline[1].source == "NVIDIA" and out.outline[1].facts == ["N1"]
    assert dropped == 1  # the free-text credit of the fixture chapter 5 matches nothing
    none, _ = apply_source_policy(v, None)
    assert none.outline[1].source is None and none.outline[1].facts == []


# ------------------------------------------------------------------ grounding


def _with_number(text_number: str, facts=None):
    narration = f"{BASE_TEXT} Con số đáng nhớ là {text_number} theo dữ liệu mới nhất."
    return with_chapter(valid_variant(), 2, narration=narration, facts=facts or [])


async def test_a_supported_number_only_gets_its_citation_added(profile):
    out, failures, notes = await ground_variant(
        None, _with_number("867"), profile, research(), "World model", label="A", tag="A"
    )
    assert out is not None and not failures
    assert out.outline[2].facts == ["N1"] and any("mã dữ kiện" in n for n in notes)


async def test_an_invented_number_is_rewritten_without_it(profile):
    fixed = f"{BASE_TEXT}"
    llm, script = llm_with({"viết lại ĐÚNG MỘT chương": [{"narration": fixed}]})
    out, failures, notes = await ground_variant(
        llm, _with_number("4321"), profile, research(), "World model", label="A", tag="A"
    )
    assert out is not None and not failures and out.outline[2].narration == fixed
    assert any("bỏ số không có nguồn" in n for n in notes) and script.calls == ["viết lại ĐÚNG MỘT chương"]


async def test_when_the_model_keeps_the_number_the_sentence_holding_it_is_dropped(profile):
    keeps = _with_number("4321").outline[2].narration
    llm, _ = llm_with({"viết lại ĐÚNG MỘT chương": [{"narration": keeps}] * 5})
    long_chapter = f"{BASE_TEXT} Nhưng riêng con số 4321 mới là điểm đáng nói nhất ở đây."
    v = with_chapter(valid_variant(), 2, narration=long_chapter)
    out, failures, notes = await ground_variant(llm, v, profile, research(), "x", label="A", tag="A")
    assert out is not None and "4321" not in out.outline[2].narration and not failures
    assert any("bỏ câu có số" in n for n in notes)


async def test_the_plan_is_rejected_when_an_invented_number_cannot_be_removed(profile):
    v = with_chapter(valid_variant(), 2, narration="Chỉ có đúng 4321 tham số trong toàn bộ hệ thống này, nên người ta rất ngạc nhiên khi nghe điều đó lần đầu tiên.")
    out, failures, _ = await ground_variant(None, v, profile, research(), "x", label="A", tag="A")
    assert out is None and "4321" in failures[0]


async def test_without_research_numbers_are_only_flagged(profile):
    out, failures, notes = await ground_variant(
        None, _with_number("4321"), profile, None, "x", label="A", tag="A"
    )
    assert out is not None and not failures and any("chưa có nguồn" in n and "4321" in n for n in notes)


async def test_prepare_variant_grounds_after_the_budget_and_derives_the_credit(profile, limits):
    v = with_chapter(_with_number("867"), 2, facts=["N1"])
    out, failures, _ = await prepare_variant(None, v, profile, research(), idea="x")
    assert out is not None and not failures and not lint_plan_final(out, limits)
    assert out.outline[2].source == "NVIDIA"


# ------------------------------------------------------------------ angles


SHAPES = ("explain", "myth", "news")


def _angles(*kinds, shapes=SHAPES):
    return {"angles": [{"hookKind": k, "shape": shapes[i], "angle": f"Hướng đi số {i} cho video này", "opening": f"Câu mở kiểu {k} cho phương án {i}"}
                       for i, k in enumerate(kinds)]}


async def test_the_model_picks_three_distinct_angles(profile):
    llm, script = llm_with({"trưởng biên tập": [_angles("story", "number", "myth")]})
    briefs, note = await choose_angles(llm, profile=profile, idea="x", research=research(), previous=[])
    assert note is None and [b.key for b in briefs] == ["A", "B", "C"]
    assert [b.hook_kind for b in briefs] == ["story", "number", "myth"]
    assert [b.shape_key for b in briefs] == list(SHAPES) and all(b.shape_text for b in briefs)
    assert all(b.angle in b.hook_style for b in briefs)


async def test_number_hooks_need_a_reliable_number_else_fallback(profile):
    llm, _ = llm_with({"trưởng biên tập": [_angles("story", "number", "myth")]})
    briefs, note = await choose_angles(llm, profile=profile, idea="x", research=research(numbers=False))
    assert note and "góc theo luật" in note and [b.hook_kind for b in briefs] == ["question", "contrast", "story"]


async def test_a_broken_angle_call_falls_back_and_never_raises(profile):
    llm, _ = llm_with({"trưởng biên tập": ["không phải json"] * 3})
    briefs, note = await choose_angles(llm, profile=profile, idea="x", research=None)
    assert note and briefs == fallback_briefs(profile, None)
    # a duplicate hookKind is a schema error → also a fallback
    llm2, _ = llm_with({"trưởng biên tập": [_angles("story", "story", "myth")] * 3})
    assert (await choose_angles(llm2, profile=profile, idea="x", research=None))[1] is not None


def test_a_hook_that_needs_a_figure_is_offered_only_when_the_research_has_one(profile):
    assert has_reliable_number(research()) and not has_reliable_number(research(numbers=False))
    assert fallback_briefs(profile, research())[1].hook_kind == "number"
    assert "number" not in [b.hook_kind for b in fallback_briefs(profile, research(numbers=False))]
    assert [b.shape_key for b in fallback_briefs(profile)] == [s.key for s in profile.content.story_shapes][:3]
    assert AnglePlan.model_validate(_angles("question", "story", "myth"))


async def test_an_unknown_shape_or_hook_in_the_models_choice_falls_back_to_the_rules(profile):
    llm, _ = llm_with({"trưởng biên tập": [_angles("story", "number", "myth", shapes=("explain", "không-có", "news"))]})
    briefs, note = await choose_angles(llm, profile=profile, idea="x", research=research())
    assert note and "không-có" in note and briefs == fallback_briefs(profile, research())


async def test_generate_plans_uses_the_chosen_angles_and_tells_siblings(profile):
    seen: list[str] = []
    good = valid_variant(captions=[]).wire()

    async def chat(messages, temperature, max_tokens):
        text = messages[0]["content"] + "\n" + messages[1]["content"]
        if "trưởng biên tập" in text:
            return json.dumps(_angles("story", "myth", "stakes")), None
        seen.append(messages[1]["content"])
        return json.dumps(good), None

    out = await generate_plans(LLMClient(chat=chat), idea="World model", profile=profile)
    assert len(out.variants) == 3 and not out.failures
    assert len(seen) == 3 and all("HAI PHƯƠNG ÁN CÒN LẠI" in u for u in seen)
    assert "Mở bằng MỘT TÌNH HUỐNG" in seen[0] and "Mở bằng MỘT HIỂU LẦM" in seen[1]
