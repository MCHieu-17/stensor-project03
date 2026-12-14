import json

import pytest
from marketing_producer.formats.analyze import analyze_sample, speech_stats
from marketing_producer.formats.editor import draft_format, merge_profile, mock_proposal
from stensor_agent_kit import AgentTaskError, LLMClient
from stensor_contracts.marketing import FormatDraftInput, SampleAnalyzeInput
from stensor_contracts.marketing.format import FormatProposal

from .conftest import Ctx


def test_speech_stats():
    words = [{"start": i * 0.4, "end": i * 0.4 + 0.3} for i in range(10)]
    words += [{"start": 9 * 0.4 + 2.0, "end": 9 * 0.4 + 2.3}]  # a 1.7 s pause
    stats = speech_stats(words)
    assert stats["word_count"] == 11 and stats["pause_count"] == 1 and stats["estimated_chapters"] == 2
    assert speech_stats([]) == {"word_count": 0, "pause_count": 0}


async def test_analyze_sample_combines_probe_transcript_and_notes(make_deps, storage, tools):
    tools.transcript = {
        "text": "xin chào các bạn " * 3,
        "words": [{"text": "xin", "start": 0.0, "end": 0.3}, {"text": "chào", "start": 0.4, "end": 0.7}],
    }
    deps = make_deps()
    ctx = Ctx()
    out = await analyze_sample(
        ctx,
        SampleAnalyzeInput(sample_id="sample-12345678", file="samples/s/video.mp4", frames_dir="samples/s/frames"),
        deps,
    )
    (cap, inp), (cap2, inp2) = tools.calls[:2]
    assert cap == "tools.media.inspect" and inp["audio_file"] == "samples/s/audio.wav"
    assert cap2 == "tools.tts.transcribe" and inp2["audio_file"] == "samples/s/audio.wav"  # path, not bytes
    a = out.analysis
    assert (a.width, a.height, a.video_codec, a.word_count) == (1080, 1920, "h264", 2)
    assert a.palette == ["#10203a", "#f55b2d"] and a.visual_notes and "1080×1920" in a.visual_notes
    assert out.frame_files == ["samples/s/frames/1.jpg", "samples/s/frames/2.jpg"]
    assert not storage.path("samples/s/audio.wav").exists()  # temp audio removed
    assert tools.tokens == {"Bearer renderer-token", "Bearer tts-token"}


async def test_analyze_sample_keeps_going_when_transcription_fails(make_deps, tools):
    tools.fail["tools.tts.transcribe"] = {"code": "boom", "message": "down"}
    out = await analyze_sample(
        Ctx(),
        SampleAnalyzeInput(sample_id="sample-12345678", file="samples/s/video.mp4", frames_dir="samples/s/frames"),
        make_deps(),
    )
    assert any("Không trích được transcript" in w for w in out.analysis.warnings)
    assert out.analysis.word_count is None


async def test_cancelling_during_transcription_cancels_the_analysis(make_deps, tools):
    from stensor_agent_kit import TaskCancelled

    ctx = Ctx()
    original = tools._run

    def run(cap, inp):
        if cap == "tools.tts.transcribe":
            ctx.cancelled = True  # the user cancels while the tool is working
        return original(cap, inp)

    tools._run = run
    with pytest.raises(TaskCancelled):
        await analyze_sample(
            ctx,
            SampleAnalyzeInput(sample_id="sample-12345678", file="samples/s/video.mp4", frames_dir="samples/s/frames"),
            make_deps(),
        )


async def test_analyze_sample_with_vision_off_adds_a_warning(make_deps):
    out = await analyze_sample(
        Ctx(),
        SampleAnalyzeInput(sample_id="sample-12345678", file="samples/s/video.mp4", frames_dir="samples/s/frames"),
        make_deps(format_vision="off"),
    )
    assert out.analysis.visual_notes is None and any("FORMAT_VISION=off" in w for w in out.analysis.warnings)


# ------------------------------------------------------------------ format editor


def draft_input(profile, **over) -> FormatDraftInput:
    return FormatDraftInput(
        instruction="Rút ngắn mỗi chương một chút", base_profile=profile, next_version="v2",
        sample_hashes=["a" * 64], **over,
    )  # fmt: skip


async def test_mock_draft_keeps_rules_and_bumps_the_version(profile):
    out = await draft_format(None, draft_input(profile), mock=True)
    p = out.proposed
    assert p.id == "v2" and p.status == "draft" and p.based_on == profile.id
    assert p.limits == profile.limits and p.sample_hashes == ["a" * 64]
    assert out.warnings and "MOCK_AGENTS" in out.warnings[0]


class Script:
    def __init__(self, replies):
        self.replies, self.prompts = list(replies), []

    async def __call__(self, messages, temperature, max_tokens):
        self.prompts.append(messages[-1]["content"])
        reply = self.replies.pop(0)
        return json.dumps(reply), None


async def test_editor_retries_when_cross_field_rules_fail(profile):
    good = mock_proposal(profile).model_dump(mode="json", by_alias=True)
    bad = json.loads(json.dumps(good))
    bad["profile"]["limits"]["chapters"] = 5  # structure still has 8 beats → cross-field error
    chat = Script([bad, good])
    out = await draft_format(LLMClient(chat=chat), draft_input(profile), mock=False)
    assert out.proposed.limits.chapters == profile.limits.chapters
    assert len(chat.prompts) == 2 and "LẦN TRƯỚC SAI RÀNG BUỘC" in chat.prompts[1]


async def test_editor_fails_after_two_inconsistent_answers(profile):
    bad = mock_proposal(profile).model_dump(mode="json", by_alias=True)
    bad["profile"]["limits"]["chapters"] = 5
    with pytest.raises(AgentTaskError) as err:
        await draft_format(LLMClient(chat=Script([bad, bad])), draft_input(profile), mock=False)
    assert err.value.code == "format_invalid"


def test_merge_takes_server_owned_fields_from_the_request(profile):
    proposal = FormatProposal.model_validate(mock_proposal(profile).model_dump(mode="json", by_alias=True))
    merged = merge_profile(profile, draft_input(profile), proposal)
    assert merged.instruction == "Rút ngắn mỗi chương một chút" and merged.published_at is None
