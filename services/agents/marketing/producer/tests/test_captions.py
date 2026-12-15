"""Captions are written after the plan is picked, by the producer, and never fail a video."""


from marketing_producer.captions import fallback_captions, problems, write_captions
from marketing_producer.pipeline import produce_video
from stensor_agent_kit import LLMClient
from stensor_contracts.marketing import ProduceInput

from .conftest import Ctx, make_variant
from .test_spec_pipeline import Script, produce_input


def caption(platform, text="Công nghệ này dễ hiểu hơn bạn nghĩ nhiều, xem để biết vì sao nhé.", tags=("ai", "congnghe", "stensor")):
    return {"platform": platform, "caption": f"{text} {platform}", "hashtags": list(tags)}


def reply(**override):
    return {"captions": [{**caption(p), **override.get(p, {})} for p in ("tiktok", "reels", "shorts")]}


def llm_of(*replies):
    script = Script(list(replies))
    return LLMClient(chat=script), script


async def test_valid_captions_are_kept_with_clean_hashtags(profile):
    llm, script = llm_of(reply(tiktok={"hashtags": ["#ai", "ai", "congnghe", "tiktok"]}))
    out = await write_captions(llm, make_variant(captions=[]), profile)
    assert [c.platform for c in out] == ["tiktok", "reels", "shorts"] and script.calls == 1
    assert out[0].hashtags == ["ai", "congnghe", "tiktok"]


async def test_bad_captions_get_one_retry_with_the_problems_named(profile):
    long = "từ " * 80
    llm, script = llm_of(reply(reels={"caption": long}), reply())
    out = await write_captions(llm, make_variant(captions=[]), profile)
    assert script.calls == 2 and all(len(c.caption.split()) <= profile.limits.post_caption_words_max for c in out)


async def test_after_two_bad_answers_or_an_error_the_fallback_is_used(profile):
    bad = reply(shorts={"hashtags": ["ai"]})
    llm, _ = llm_of(bad, bad)
    variant = make_variant(captions=[])
    out = await write_captions(llm, variant, profile)
    assert out == fallback_captions(variant, profile) and not problems(out, profile)
    broken, _ = llm_of("không phải json", "không phải json", "không phải json")
    assert await write_captions(broken, variant, profile) == fallback_captions(variant, profile)


def test_fallback_captions_are_valid_and_different_per_platform(profile):
    out = fallback_captions(make_variant(captions=[]), profile)
    assert not problems(out, profile) and len({c.caption for c in out}) == 3


async def test_pipeline_writes_captions_in_parallel_and_returns_them(make_deps, profile, voice, tools):
    ctx, variant = Ctx(), make_variant(captions=[])
    out = await produce_video(
        ctx, ProduceInput(project_id="p-1", post_id="post-1", variant=variant, format_profile=profile, voice=voice),
        make_deps(mock_agents=True),
    )  # fmt: skip
    assert [c.platform for c in out.captions] == ["tiktok", "reels", "shorts"]
    event = next(d for _, _, d in ctx.events if d and "captions" in d)
    assert len(event["captions"]) == 3 and event["captions"][0]["platform"] == "tiktok"


async def test_a_plan_that_already_has_captions_is_not_rewritten(make_deps, profile, voice, tools):
    out = await produce_video(Ctx(), produce_input(profile, voice), make_deps(mock_agents=True))
    assert out.captions == []  # nothing new to store; the post keeps the ones it has
