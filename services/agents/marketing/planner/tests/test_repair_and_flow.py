"""Repair patching plus the full generate → repair → normalize → lint flow with a scripted LLM."""

import json
import re

from marketing_planner.planning.generate import generate_plans, prepare_variant
from marketing_planner.planning.lint import lint_plan_final
from marketing_planner.planning.repair import RepairPatch, apply_repair_patch, rewrite_chapter
from marketing_planner.research.collect import Researcher
from marketing_planner.settings import PlannerSettings
from stensor_agent_kit import LLMClient

from .conftest import BASE_TEXT, OVER_WORDS, valid_variant, with_chapter, words_text


class Script:
    """Scripted ``chat`` function: each call pops the next reply for the matching label."""

    def __init__(self, replies: dict[str, list]):
        self.replies, self.calls = replies, []

    async def __call__(self, messages, temperature, max_tokens):
        system = messages[0]["content"] + "\n" + str(messages[1]["content"])
        for key, queue in self.replies.items():
            if key in system and queue:
                self.calls.append(key)
                reply = queue.pop(0)
                return (reply if isinstance(reply, str) else json.dumps(reply)), None
        raise AssertionError(f"unscripted call: {system[:80]}")


def llm_with(replies) -> tuple[LLMClient, Script]:
    script = Script(replies)
    return LLMClient(chat=script), script


def test_repair_patch_changes_only_what_it_names():
    v = valid_variant()
    original = v.outline[2].narration
    narration = words_text(30, "mới")
    patch = RepairPatch.model_validate(
        {
            "captions": [
                {
                    "platform": "reels",
                    "caption": "Caption mới ngắn gọn cho video này, chỉ một hai câu.",
                    "hashtags": ["ai", "congnghe", "stensor"],
                }
            ],
            "chapters": [{"index": 3, "narration": narration}],
        }
    )
    out = apply_repair_patch(v, patch)
    assert out.outline[2].narration == narration
    assert out.outline[0].narration == v.outline[0].narration
    assert len(out.outline) == 8
    # only the named platform changes; order stays tiktok, reels, shorts
    assert [c.platform for c in out.captions] == ["tiktok", "reels", "shorts"]
    assert out.captions[1].caption == patch.captions[0].caption
    assert out.captions[0] == v.captions[0] and out.captions[2] == v.captions[2]
    assert v.outline[2].narration == original  # input untouched


def test_repair_patch_ignores_out_of_range_chapters():
    v = valid_variant()
    patch = RepairPatch.model_validate({"chapters": [{"index": 11, "narration": BASE_TEXT}]})
    assert apply_repair_patch(v, patch).outline == v.outline


async def test_rewrite_chapter_feeds_the_measured_error_back(profile):
    llm, script = llm_with(
        {"viết lại ĐÚNG MỘT chương": [{"narration": words_text(OVER_WORDS) + "."}, {"narration": BASE_TEXT}]}
    )
    out = await rewrite_chapter(
        llm, chapter=valid_variant().outline[0], index=0, total=8, label="plan", profile=profile
    )
    assert out == BASE_TEXT and len(script.calls) == 2


async def test_rewrite_chapter_gives_up_after_four_bad_answers(profile):
    llm, _ = llm_with({"viết lại ĐÚNG MỘT chương": [{"narration": words_text(OVER_WORDS) + "."}] * 4})
    out = await rewrite_chapter(
        llm, chapter=valid_variant().outline[0], index=0, total=8, label="plan", profile=profile
    )
    assert out is None


async def test_prepare_variant_rewrites_over_budget_chapter(profile):
    bad = with_chapter(valid_variant(), 3, narration=words_text(OVER_WORDS) + ".")
    llm, script = llm_with({"viết lại ĐÚNG MỘT chương": [{"narration": BASE_TEXT}]})
    out, failures, adjustments = await prepare_variant(llm, bad, profile)
    assert out is not None and not failures
    assert out.outline[3].narration == BASE_TEXT
    assert any("viết lại 1 chương" in a for a in adjustments)
    assert script.calls == ["viết lại ĐÚNG MỘT chương"]


async def test_prepare_variant_drops_variant_it_cannot_fix(profile):
    bad = with_chapter(valid_variant(), 3, narration=words_text(OVER_WORDS) + ".")
    llm, _ = llm_with({"viết lại ĐÚNG MỘT chương": [{"narration": words_text(OVER_WORDS) + "."}] * 4})
    out, _, adjustments = await prepare_variant(llm, bad, profile)
    assert any("dừng vì không viết lại được" in a for a in adjustments)
    assert out is None  # dropped without raising; the reason is reported in the adjustments


async def test_prepare_variant_removes_credits_without_research(profile, limits):
    out, _, adjustments = await prepare_variant(None, valid_variant(), profile)
    assert out and all(c.source is None for c in out.outline)
    assert not lint_plan_final(out, limits)
    assert any("bỏ 1 nguồn" in a for a in adjustments)


async def test_generate_plans_full_flow_keeps_good_and_reports_failed(profile):
    good = valid_variant().wire()
    replies = {
        "GÓC TIẾP CẬN BẮT BUỘC CHO PHƯƠNG ÁN A": [good],
        "GÓC TIẾP CẬN BẮT BUỘC CHO PHƯƠNG ÁN B": [good],
        "GÓC TIẾP CẬN BẮT BUỘC CHO PHƯƠNG ÁN C": ["không phải json"] * 4,
    }
    llm, script = llm_with(replies)
    out = await generate_plans(llm, idea="World model", profile=profile)
    assert len(out.variants) == 2
    assert len(out.failures) == 1 and "Phương án C" in out.failures[0]
    for v in out.variants:
        assert [c.platform for c in v.captions] == ["tiktok", "reels", "shorts"]
        assert "platform" not in v.wire()  # the plan itself is not tied to a platform


async def test_prompt_has_no_captions_and_the_angle_comes_last(profile):
    from marketing_planner.planning.briefs import fallback_briefs
    from marketing_planner.planning.prompts import build_planner_system, build_planner_user

    PLANNER_BRIEFS = fallback_briefs(profile)
    assert [b.key for b in PLANNER_BRIEFS] == ["A", "B", "C"]
    system = build_planner_system(False, profile)
    assert '"platform"' not in system and "captions" not in system.split("ĐỊNH DẠNG ĐẦU RA")[1]
    assert "visualKind" in system and "CHỮ SỐ" in system and '"facts"' not in system
    assert '"facts"' in build_planner_system(True, profile)  # only when there is research to cite
    users = [build_planner_user(idea="x", brief=b, siblings=list(PLANNER_BRIEFS)) for b in PLANNER_BRIEFS]
    for brief, user in zip(PLANNER_BRIEFS, users, strict=True):
        assert not re.search(r"tiktok|reels|shorts|youtube|instagram", brief.hook_style, re.I)
        assert brief.hook_style in user and brief.hook_style not in system
        assert user.rindex("GÓC TIẾP CẬN") > user.index("HAI PHƯƠNG ÁN CÒN LẠI")
        others = [b for b in PLANNER_BRIEFS if b.key != brief.key]
        assert all(o.summary in user for o in others) and brief.summary not in user.split("GÓC TIẾP CẬN")[0]
    # everything before the sibling block is identical for A, B and C → shared cacheable prefix
    heads = {u.split("HAI PHƯƠNG ÁN CÒN LẠI")[0] for u in users}
    assert len(heads) == 1


async def test_repair_pass_fixes_a_single_platform_caption(profile, limits):
    bad = valid_variant(captions=[
        *valid_variant().wire()["captions"][:2],
        {"platform": "shorts", "caption": words_text(60), "hashtags": ["ai", "congnghe", "stensor"]},
    ])  # fmt: skip
    fixed = {
        "captions": [
            {
                "platform": "shorts",
                "caption": "Caption Shorts gọn hơn, nói đúng điều video sẽ giải thích cho bạn.",
                "hashtags": ["ai", "congnghe", "shorts"],
            }
        ]
    }
    llm, _ = llm_with({"sửa ĐÚNG các lỗi": [fixed]})
    out, failures, _ = await prepare_variant(llm, bad, profile)
    assert out is not None and not failures
    assert not lint_plan_final(out, limits)
    assert out.captions[2].hashtags[-1] == "#shorts"


async def test_generate_plans_mock_mode_returns_three_valid_variants(profile, limits):
    out = await generate_plans(None, idea="World model là gì", profile=profile, mock=True)
    assert len(out.variants) == 3 and not out.failures
    assert all(not lint_plan_final(v, limits) for v in out.variants)
    for v in out.variants:
        assert v.captions == []  # captions are written after the editor picks a plan
        assert all(c.visual_kind for c in v.outline)


async def test_generate_plans_progress_reports(profile):
    seen = []

    async def progress(fraction, message):
        seen.append(fraction)

    await generate_plans(None, idea="x y z", profile=profile, mock=True, progress=progress)
    assert seen == [0.6]


# ------------------------------------------------------------------ researcher end to end


class FakeProvider:
    id = "tavily"

    def __init__(self):
        self.queries = []

    async def search(self, query):
        from marketing_planner.research.search import SearchHit, SearchResponse

        self.queries.append(query.q)
        return SearchResponse(
            [SearchHit("World model", "https://www.theverge.com/wm", "A world model predicts.", 0.9,
                       "2026-12-01")],
            credits=1,
        )  # fmt: skip


def researcher(tmp_path, llm, provider, **settings) -> Researcher:
    from marketing_planner.research.cache import ResearchCache
    from marketing_planner.research.usage import UsageStore

    s = PlannerSettings(**{"tavily_api_key": "k", **settings})
    root = tmp_path / "research"
    return Researcher(s, llm, provider, ResearchCache(root, s), UsageStore(root / "usage.json", s.tz))


DECISION = {
    "reason": "Cần số liệu mới.", "confidence": "high",
    "queries": [{"q": "world model", "lang": "vi", "topic": "general", "timeRange": "any"}],
    "mustVerify": ["ngày ra mắt"],
}  # fmt: skip
BRIEF = {
    "summary": "World model dự đoán trạng thái tiếp theo.",
    "facts": [{"claim": "World model dự đoán điều xảy ra tiếp theo", "sourceIds": ["s1", "s9"],
               "confidence": "high"}],
}  # fmt: skip


async def test_researcher_searches_summarises_caches_and_counts_credits(tmp_path):
    llm, script = llm_with(
        {"quyết định xem có cần tìm": [DECISION], "tạo một bản brief dữ kiện": [BRIEF]}
    )
    provider = FakeProvider()
    r = researcher(tmp_path, llm, provider)

    first = await r.collect("World model", "", "auto")
    assert first.meta.status == "done" and first.meta.credits == 1 and first.meta.source_count == 1
    bundle = first.record.bundle
    assert bundle.facts[0].source_ids == ["s1"]  # invented source id s9 removed
    assert bundle.sources[0].publisher == "The Verge"
    assert r.usage.read().days

    # second run is served from cache: no new search, no extra credit
    again = await r.collect("World model", "", "auto", force=False)
    assert again.meta.cached is True and again.meta.credits == 0
    assert provider.queries == ["world model"] and script.calls.count("quyết định xem có cần tìm") == 1


async def test_researcher_respects_daily_limit(tmp_path):
    llm, _ = llm_with({"quyết định xem có cần tìm": [DECISION]})
    provider = FakeProvider()
    r = researcher(tmp_path, llm, provider, research_daily_credit_limit=1)
    await r.usage.record(credits=1)
    out = await r.collect("World model", "", "always")
    assert out.meta.status == "skipped" and "hạn mức" in out.meta.reason and not provider.queries


async def test_researcher_off_and_unconfigured_skip_without_calls(tmp_path):
    r = researcher(tmp_path, None, None)
    off = await r.collect("x", "", "off")
    assert off.meta.status == "skipped" and "tắt" in off.meta.reason
    nokey = await researcher(tmp_path, None, None, tavily_api_key="").collect("x", "", "auto")
    assert nokey.meta.status == "skipped" and "Chưa cấu hình" in nokey.meta.reason


async def test_researcher_falls_back_to_plain_brief_when_summary_fails(tmp_path):
    llm, _ = llm_with({"quyết định xem có cần tìm": [DECISION], "tạo một bản brief dữ kiện": ["x"] * 4})
    out = await researcher(tmp_path, llm, FakeProvider()).collect("World model", "", "auto")
    assert out.meta.status == "done" and out.record.bundle.caveats


# ------------------------------------------------------------------ P1: never lose a plan to word counting


async def test_rewrite_chapter_accepts_an_answer_inside_the_soft_tolerance(profile):
    answer = words_text(50) + "."  # target is 45, soft maximum 52
    llm, script = llm_with({"viết lại ĐÚNG MỘT chương": [{"narration": answer}]})
    out = await rewrite_chapter(
        llm, chapter=valid_variant().outline[0], index=0, total=8, label="plan", profile=profile
    )
    assert out == answer and len(script.calls) == 1


async def test_rewrite_chapter_drops_a_sentence_by_code_when_the_model_only_repeats(profile):
    three = f"{words_text(30)}. {words_text(30)}. {words_text(30)}."  # 90 words, 3 sentences, over the hard cap
    chapter = with_chapter(valid_variant(), 0, narration=three).outline[0]
    llm, script = llm_with({"viết lại ĐÚNG MỘT chương": [{"narration": three}] * 3})
    out = await rewrite_chapter(llm, chapter=chapter, index=0, total=8, label="plan", profile=profile)
    assert out is not None and 28 <= len(out.split()) <= 64 and out.endswith(".")
    assert len(script.calls) == 1  # one call was enough: the echo was fixed without asking again


async def test_rewrite_chapter_tells_the_model_when_it_repeats_itself(profile):
    seen = []

    async def chat(messages, temperature, max_tokens):
        seen.append((temperature, messages[1]["content"]))
        return json.dumps({"narration": words_text(OVER_WORDS) + "."}), None  # one 60-word sentence

    chapter = with_chapter(valid_variant(), 0, narration=words_text(OVER_WORDS) + ".").outline[0]
    out = await rewrite_chapter(
        LLMClient(chat=chat), chapter=chapter, index=0, total=8, label="plan", profile=profile
    )
    assert out is None and len(seen) == 3
    assert "GIỐNG HỆT" in seen[1][1] and seen[2][0] > seen[0][0]  # different instruction, hotter


async def test_rewrite_prompt_does_not_carry_the_research_block(profile):
    seen = []

    async def chat(messages, temperature, max_tokens):
        seen.append(messages[0]["content"] + messages[1]["content"])
        return json.dumps({"narration": BASE_TEXT}), None

    chapter = with_chapter(valid_variant(), 0, narration=words_text(OVER_WORDS) + ".").outline[0]
    await rewrite_chapter(LLMClient(chat=chat), chapter=chapter, index=0, total=8, label="x", profile=profile)
    assert "THÔNG TIN THAM KHẢO" not in seen[0] and "Dữ kiện" not in seen[0]


async def test_prepare_variant_keeps_a_48_word_chapter_without_calling_the_model(profile, limits):
    v = with_chapter(valid_variant(), 2, narration=f"{BASE_TEXT} {words_text(18)}.")
    llm, script = llm_with({})  # any model call would raise "unscripted call"
    out, failures, _ = await prepare_variant(llm, v, profile)
    assert out is not None and not failures and script.calls == []
    assert not lint_plan_final(out, limits)


async def test_prepare_variant_fits_the_total_by_dropping_whole_sentences(profile, limits):
    three = f"{words_text(16)}. {words_text(16)}. {words_text(16)}."  # 48 words each → 384 total
    v = valid_variant(outline=[
        {"label": f"CHƯƠNG {i + 1}", "narration": three, "visualIdea": "Card minh hoạ."}
        for i in range(8)
    ])  # fmt: skip
    llm, script = llm_with({})
    out, failures, adjustments = await prepare_variant(llm, v, profile)
    assert out is not None and not failures and script.calls == []
    assert sum(len(c.narration.split()) for c in out.outline) <= limits.narration_words_total_max
    assert all(c.narration.endswith(".") for c in out.outline)
    assert any("bỏ một câu" in a for a in adjustments)


async def test_a_rejected_plan_is_written_once_more_so_the_editor_gets_three(profile):
    good = valid_variant().wire()
    too_long = valid_variant(
        outline=[
            {"label": f"CHƯƠNG {i + 1}", "narration": words_text(OVER_WORDS) + ".", "visualIdea": "Card."}
            for i in range(8)
        ]
    ).wire()
    replies = {
        "GÓC TIẾP CẬN BẮT BUỘC CHO PHƯƠNG ÁN A": [good],
        "GÓC TIẾP CẬN BẮT BUỘC CHO PHƯƠNG ÁN B": [good],
        "GÓC TIẾP CẬN BẮT BUỘC CHO PHƯƠNG ÁN C": [too_long, good],
        "viết lại ĐÚNG MỘT chương": [{"narration": words_text(OVER_WORDS) + "."}] * 3,
    }
    llm, script = llm_with(replies)
    out = await generate_plans(llm, idea="World model", profile=profile)
    assert len(out.variants) == 3 and not out.failures
    assert any("viết lại lần 2" in a for a in out.adjustments)
    assert script.calls.count("GÓC TIẾP CẬN BẮT BUỘC CHO PHƯƠNG ÁN C") == 2
