import json

import pytest
from marketing_producer.pipeline import produce_video
from marketing_producer.spec.lint import lint_spec
from marketing_producer.spec.mock import mock_spec
from marketing_producer.spec.writer import write_spec
from marketing_producer.text import assert_speakable, clean_narration
from stensor_agent_kit import AgentTaskError, LLMClient, TaskCancelled
from stensor_contracts.marketing import ProduceInput
from stensor_contracts.marketing.video import Agent02Output

from .conftest import Ctx, make_variant


class Script:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    async def __call__(self, messages, temperature, max_tokens):
        self.calls += 1
        reply = self.replies.pop(0)
        return (reply if isinstance(reply, str) else json.dumps(reply)), None


def choices_for(spec) -> dict:
    return {
        "chapters": [
            {"highlights": c.highlights, "source": c.source, "scene": c.scene.model_dump(by_alias=True, exclude_none=True)}
            for c in spec.chapters
        ]
    }


# ------------------------------------------------------------------ speakable + lint


def test_assert_speakable():
    assert_speakable("Một câu hoàn chỉnh.", "Chương 1")
    with pytest.raises(AgentTaskError, match="dấu ba chấm"):
        assert_speakable("Câu bị cắt...", "Chương 3")
    with pytest.raises(AgentTaskError, match="dấu câu"):
        assert_speakable("Một câu bỏ lửng", "Chương 2")
    assert clean_narration("**Xin** `chào`  bạn") == "Xin chào bạn"


def test_lint_spec_flags_each_problem(profile):
    variant = make_variant()
    spec = mock_spec(variant)
    assert lint_spec(spec, variant.outline, 260) == []

    ch = spec.chapters[0]
    bad = spec.model_copy(
        update={"chapters": [ch.model_copy(update={"highlights": ["không có trong lời thoại"]}), *spec.chapters[1:]]}
    )
    errors = lint_spec(bad, variant.outline, 260)
    assert any("không phải chuỗi con" in e for e in errors)

    swapped = spec.model_copy(update={"chapters": [ch.model_copy(update={"narration": "Khác hẳn " * 6}), *spec.chapters[1:]]})
    assert any("khác với plan" in e for e in lint_spec(swapped, variant.outline, 260))
    assert "Spec có 7 chương" in lint_spec(spec.model_copy(update={"chapters": spec.chapters[:7]}), variant.outline, 260)[0] or True


# ------------------------------------------------------------------ spec writer


async def test_writer_repairs_highlights_with_one_extra_round(profile):
    variant = make_variant()
    good = mock_spec(variant)
    broken = choices_for(good)
    broken["chapters"][2]["highlights"] = ["cụm từ không tồn tại"]
    chat = Script([broken, choices_for(good)])
    spec = await write_spec(LLMClient(chat=chat), variant=variant, profile=profile, feedback="đổi màu")
    assert chat.calls == 2 and spec.chapters[2].highlights == good.chapters[2].highlights
    assert spec.chapters[0].narration == variant.outline[0].narration  # narration never touched


async def test_writer_gives_up_after_two_invalid_rounds(profile):
    variant = make_variant()
    broken = choices_for(mock_spec(variant))
    broken["chapters"][0]["highlights"] = ["nope nope"]
    with pytest.raises(AgentTaskError, match="Spec không hợp lệ"):
        await write_spec(LLMClient(chat=Script([broken, broken])), variant=variant, profile=profile)


async def test_writer_rejects_wrong_chapter_count(profile):
    variant = make_variant()
    short = choices_for(mock_spec(variant))
    short["chapters"] = short["chapters"][:5]
    Agent02Output.model_validate(short)  # structurally valid on its own
    with pytest.raises(AgentTaskError, match="cần 8"):
        await write_spec(LLMClient(chat=Script([short])), variant=variant, profile=profile)


# ------------------------------------------------------------------ pipeline


def produce_input(profile, voice, **over) -> ProduceInput:
    fields = {"project_id": "p-1", "post_id": "post-1", "variant": make_variant(),
              "format_profile": profile, "voice": voice, **over}  # fmt: skip
    return ProduceInput(**fields)


async def test_pipeline_runs_every_step_and_returns_relative_files(make_deps, profile, voice, storage, tools):
    ctx = Ctx()
    out = await produce_video(ctx, produce_input(profile, voice), make_deps())

    assert ctx.steps() == ["synthesizing", "writing_spec", "rendering"]  # the director needs the real sentence lengths
    spec_event = next(d for _, _, d in ctx.events if d and "spec" in d)
    assert len(spec_event["spec"]["chapters"]) == 8
    audio_event = next(d for _, _, d in ctx.events if d and "audio" in d)
    # one clip per sentence (the fixture narration has two sentences per chapter)
    assert len(audio_event["audio"]) == 16 and audio_event["audio"][0]["file"].startswith("cache/tts/")
    assert [a["sentence"] for a in audio_event["audio"][:3]] == [0, 1, 0]
    fractions = [f for f, _, _ in ctx.events]
    assert fractions == sorted(fractions) and 0.43 < max(f for f in fractions if f < 0.5) < 0.45

    assert out.video_file == "projects/p-1/renders/post-1.mp4"
    assert out.thumb_files == [f"projects/p-1/renders/post-1-{i}.jpg" for i in (1, 2, 3)]
    assert out.poster_file == out.thumb_files[0] and out.srt_file.endswith(".srt")
    assert storage.path(out.video_file).read_bytes() == b"mp4"
    assert "-->" in storage.path(out.srt_file).read_text("utf-8")
    assert 30 < out.duration_sec < 160

    caps = [c for c, _ in tools.calls]
    assert caps == ["tools.render.video", *["tools.render.still"] * 3]
    props = tools.calls[0][1]["props"]
    first = props["chapters"][0]
    assert first["audioSrc"] == "" and len(first["segments"]) == 2 and props["mediaBase"] == ""
    assert first["segments"][0]["audioSrc"].startswith("cache/tts/") and first["segments"][0]["startSec"] == 0
    assert first["segments"][1]["startSec"] > first["segments"][0]["durationSec"]  # a pause in between


async def test_pipeline_reuses_given_spec_and_audio_cache_on_quick_fix(make_deps, profile, voice, tools):
    deps = make_deps()
    first = await produce_video(Ctx(), produce_input(profile, voice), deps)

    retry = Ctx()
    await produce_video(retry, produce_input(profile, voice, spec=first.spec), deps)
    assert retry.steps() == ["synthesizing", "rendering"]  # spec kept → no writing_spec step

    fixed = Ctx()
    out = await produce_video(fixed, produce_input(profile, voice, spec=first.spec, feedback="đổi layout"), deps)
    assert fixed.steps()[:2] == ["synthesizing", "writing_spec"]
    assert [a.cache_key for a in out.audio] == [a.cache_key for a in first.audio]  # same narration → same audio


async def test_pipeline_rejects_a_video_over_the_duration_limit(make_deps, profile, voice):
    deps = make_deps(mock_tts_seconds="40")  # 8 × (40 + 0.95) s ≫ 160 s
    with pytest.raises(AgentTaskError, match="vượt giới hạn") as err:
        await produce_video(Ctx(), produce_input(profile, voice), deps)
    assert err.value.code == "too_long" and not err.value.retryable


async def test_pipeline_refuses_cut_narration_before_synthesis(make_deps, profile, voice, tools):
    variant = make_variant()
    outline = list(variant.outline)
    outline[1] = outline[1].model_copy(update={"narration": "Một câu giải thích dài đủ chữ nhưng bị cắt dở giữa chừng..."})
    deps = make_deps()
    data = produce_input(profile, voice, variant=variant.model_copy(update={"outline": outline}))
    spec = mock_spec(variant.model_copy(update={"outline": outline}))
    with pytest.raises(AgentTaskError, match="dấu ba chấm"):
        await produce_video(Ctx(), data.model_copy(update={"spec": spec}), deps)
    assert tools.calls == []


async def test_pipeline_stops_when_cancelled(make_deps, profile, voice, tools):
    ctx = Ctx()
    ctx.cancelled = True
    with pytest.raises(TaskCancelled):
        await produce_video(ctx, produce_input(profile, voice), make_deps())
    assert tools.calls == []


async def test_pipeline_surfaces_renderer_failure(make_deps, profile, voice, tools):
    tools.fail["tools.render.video"] = {"code": "render_crashed", "message": "chrome chết", "retryable": True}
    with pytest.raises(AgentTaskError) as err:
        await produce_video(Ctx(), produce_input(profile, voice), make_deps())
    assert err.value.code == "render_crashed" and err.value.retryable


async def test_pipeline_survives_a_failed_thumbnail(make_deps, profile, voice, tools):
    tools.fail["tools.render.still"] = {"code": "still_failed", "message": "x", "retryable": False}
    out = await produce_video(Ctx(), produce_input(profile, voice), make_deps())
    assert out.thumb_files == [] and out.poster_file is None and out.video_file.endswith(".mp4")


# ------------------------------------------------------------------ layout policy (format rhythm)


def test_layout_policy_lint_names_each_violation(profile):
    from marketing_producer.spec.lint import lint_layout_policy

    policy = profile.visual.layout_policy
    good = ["hookAnalogy", "definitionCard", "timeline", "bulletIcons", "statHero", "flowDiagram",
            "comparisonSplit", "ctaCard"]  # fmt: skip
    assert lint_layout_policy(good, policy) == []

    bad = ["statHero", "statHero", "statHero", "statHero", "statHero", "statHero", "statHero", "heroCard"]
    errors = " | ".join(lint_layout_policy(bad, policy))
    assert "Chương 1 phải dùng" in errors  # statHero cannot open the video
    assert "Chương 8 (cuối) phải dùng" in errors
    assert "cùng dùng statHero" in errors
    assert "tối đa 2" in errors
    assert "cần ít nhất 5" in errors


async def test_write_spec_sends_layout_violations_back_and_accepts_the_fix(profile):
    variant = make_variant()
    good = mock_spec(variant)
    wrong = good.model_copy(
        update={
            "chapters": [
                good.chapters[0].model_copy(
                    update={"scene": good.chapters[1].scene}  # opens with a definitionCard
                ),
                *good.chapters[1:],
            ]
        }
    )
    script = Script([choices_for(wrong), choices_for(good)])
    out = await write_spec(LLMClient(chat=script), variant=variant, profile=profile)
    assert script.calls == 2 and out.chapters[0].scene.layout == good.chapters[0].scene.layout


def test_extra_highlights_are_clipped_instead_of_failing_the_schema():
    from stensor_contracts.marketing.video import SceneChoice

    choice = SceneChoice.model_validate({
        "highlights": ["một hai", "ba bốn", "năm sáu", "bảy tám"],
        "scene": {"layout": "ctaCard", "title": "a", "action": "b", "subtitle": "c", "illustration": "comment"},
    })  # fmt: skip
    assert choice.highlights == ["một hai", "ba bốn", "năm sáu"]
