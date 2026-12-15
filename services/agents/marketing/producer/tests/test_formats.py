import json

import pytest
from marketing_producer.formats.analyze import analyze_sample, speech_stats
from marketing_producer.formats.editor import build_editor_system, draft_format
from stensor_agent_kit import AgentTaskError, LLMClient
from stensor_contracts.marketing import FormatDraftInput, SampleAnalyzeInput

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
    assert a.motion and a.motion.moving_share == 0.42 and a.motion.shot_changes == 6 and a.motion.peaks == [12.5, 40.0]
    assert not storage.path("samples/s/audio.wav").exists()  # temp audio removed
    assert tools.tokens == {"Bearer renderer-token", "Bearer tts-token"}


async def test_vision_names_motion_in_the_renderer_vocabulary_and_drops_other_names(storage):
    from marketing_producer.formats.vision import Tech, analyze_frames
    from stensor_contracts.marketing.motion import effect_ids

    for name in ("f.jpg", "m.jpg"):
        storage.path(f"v/{name}", create_parent=True).write_bytes(b"jpg")
    seen = []

    async def chat(messages, temperature, max_tokens):
        seen.append(messages[1]["content"])
        return json.dumps({
            "notes": "Video động, chữ bật lên theo nhịp đọc, nền xanh đậm, có zoom nhẹ vào số liệu.",
            "effects": ["enter:pop", "camera:push", "enter:bounceInFromMars", "camera: push"],
            "unknownEffects": ["chữ rơi như mưa"], "onScreenWords": 9,
        }), None  # fmt: skip

    notes, _ = await analyze_frames(
        LLMClient(chat=chat), storage, frames=[(1.0, "v/f.jpg")], tech=Tech(30, 1080, 1920, 30, 1_000_000),
        transcript_excerpt="", mode="on", mock=False, cuts=[], strips=[(5.0, "v/m.jpg")], motion_line="- Chuyển động ĐÃ ĐO: x",
    )  # fmt: skip
    visual = notes.visual()
    assert visual.effects == ["enter:pop", "camera:push"] and set(visual.effects) <= set(effect_ids())
    assert visual.unknown_effects == ["chữ rơi như mưa"] and visual.on_screen_words == 9
    parts = seen[0]
    assert sum(p["type"] == "image_url" for p in parts) == 2  # one still, one motion strip
    text = parts[0]["text"]
    assert "enter — " in text and "camera — " in text and "pop = " in text  # the vocabulary is compiled in
    assert "Chuyển động ĐÃ ĐO" in text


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


async def test_editor_applies_ops_and_only_those_fields_change(profile):
    chat = Script([{
        "summary": "Siết nhẹ.", "rationale": "Mẫu nói đều hơn luật hiện tại, nên nâng mức tối thiểu.",
        "warnings": [],
        "ops": [
            {"op": "set", "path": "limits.narrationWordsMin", "value": 30, "reason": "Mẫu nói đều hơn."},
            {"op": "add", "path": "language.rules", "value": "Ưu tiên ví dụ đời thường.", "reason": "Mẫu hay dùng."},
        ],
    }])  # fmt: skip
    out = await draft_format(LLMClient(chat=chat), draft_input(profile), mock=False)
    p = out.proposed
    assert p.limits.narration_words_min == 30 and p.language.rules[-1] == "Ưu tiên ví dụ đời thường."
    # everything else is untouched
    assert p.structure == profile.structure and p.palette == profile.palette and p.timing == profile.timing
    assert p.limits.chapters_max == profile.limits.chapters_max
    assert out.change_notes == ["Mẫu nói đều hơn.", "Mẫu hay dùng."]
    assert p.metadata.change_notes == out.change_notes and p.schema_version == 3


async def test_editor_prompt_is_static_and_small_but_complete(profile):
    chat = Script([{"summary": "Không đổi.", "rationale": "Luật hiện tại đã đúng với mẫu.", "ops": []}])
    out = await draft_format(LLMClient(chat=chat), draft_input(profile), mock=False)
    assert out.change_notes == ["Không đổi luật."] and out.proposed.limits == profile.limits
    system = build_editor_system()
    assert profile.id not in system and "narrationWordsMax: 16–70" in system  # ranges, no profile data
    assert system == build_editor_system()  # deterministic → cacheable


async def test_editor_reports_bad_ops_and_retries(profile):
    bad = {"summary": "Sai.", "rationale": "Thử sửa trường không có trong luật.", "ops": [
        {"op": "set", "path": "limits.noSuchField", "value": 1, "reason": "Thử."},
        {"op": "set", "path": "canvas.width", "value": 1, "reason": "Không được sửa."},
    ]}  # fmt: skip
    good = {"summary": "Giữ.", "rationale": "Không cần thay đổi vì mẫu khớp luật.", "ops": []}
    chat = Script([bad, good])
    out = await draft_format(LLMClient(chat=chat), draft_input(profile), mock=False)
    assert out.proposed.limits == profile.limits and len(chat.prompts) == 2
    assert "LẦN TRƯỚC SAI" in chat.prompts[1] and "noSuchField" in chat.prompts[1]


async def test_editor_retries_when_cross_field_rules_fail(profile):
    # a minimum above the maximum → the server rejects it and says why
    bad = {"summary": "Sai.", "rationale": "Nâng số chương tối thiểu quá cao.", "ops": [
        {"op": "set", "path": "limits.chaptersMin", "value": 11, "reason": "Nâng số chương tối thiểu."}
    ]}  # fmt: skip
    good = {"summary": "Giữ.", "rationale": "Không cần thay đổi vì mẫu khớp luật.", "ops": []}
    chat = Script([bad, good])
    out = await draft_format(LLMClient(chat=chat), draft_input(profile), mock=False)
    assert out.proposed.limits.chapters_min == profile.limits.chapters_min
    assert len(chat.prompts) == 2 and "LẦN TRƯỚC SAI" in chat.prompts[1] and "tối thiểu" in chat.prompts[1]


async def test_editor_fails_after_two_inconsistent_answers(profile):
    bad = {"summary": "Sai.", "rationale": "Nâng số chương tối thiểu quá cao.", "ops": [
        {"op": "set", "path": "limits.chaptersMin", "value": 11, "reason": "Nâng số chương tối thiểu."}
    ]}  # fmt: skip
    with pytest.raises(AgentTaskError) as err:
        await draft_format(LLMClient(chat=Script([bad, bad])), draft_input(profile), mock=False)
    assert err.value.code == "format_invalid"


async def test_editor_can_change_the_chapter_range_and_the_motion_rules_with_a_consistent_patch(profile):
    ops = [{"op": "set", "path": "limits.chaptersMin", "value": 5, "reason": "Mẫu không bao giờ dưới 5 nhịp."},
           {"op": "set", "path": "limits.chaptersMax", "value": 7, "reason": "Mẫu không quá 7 nhịp."},
           {"op": "set", "path": "motion.maxStaticSec", "value": 3, "reason": "Mẫu đổi hình mỗi 3 giây."},
           {"op": "remove", "path": "motion.camera", "value": "pull", "reason": "Mẫu không zoom ra."}]  # fmt: skip
    chat = Script([{"summary": "5–7 chương, động hơn.", "rationale": "Mẫu có 5 đến 7 nhịp và đổi hình nhanh.", "ops": ops}])
    out = await draft_format(LLMClient(chat=chat), draft_input(profile), mock=False)
    p = out.proposed
    assert (p.limits.chapters_min, p.limits.chapters_max) == (5, 7) and p.motion.max_static_sec == 3
    assert "pull" not in p.motion.camera and "push" in p.motion.camera


def test_apply_patch_never_invents_fields_or_touches_server_owned_ones(profile):
    from marketing_producer.formats.editor import _editable
    from stensor_contracts.marketing.format_patch import PatchOp, apply_patch

    editable = _editable(profile)
    ops = [PatchOp(op="set", path="id", value="v9", reason="không được"),
           PatchOp(op="add", path="limits.chaptersMin", value=1, reason="không phải danh sách"),
           PatchOp(op="remove", path="structure.99", reason="ngoài phạm vi")]  # fmt: skip
    out, errors = apply_patch(editable, ops)
    assert out == editable and len(errors) == 3 and "id" not in out


def test_report_aggregates_several_samples_and_flags_disagreement():
    from marketing_producer.formats.report import build_report
    from stensor_contracts.marketing.format import SampleAnalysis

    def sample(duration, wpm, cuts, hook):
        return SampleAnalysis.model_validate({
            "durationSec": duration, "width": 1080, "height": 1920, "fps": 30, "videoCodec": "h264",
            "bitrate": 1, "speechRateWpm": wpm, "estimatedChapters": len(cuts) + 1, "sceneCuts": cuts,
            "palette": ["#10203a", "#f55b2d"],
            "visual": {"captionPosition": "bottom", "captionLines": 2, "hookKind": hook,
                       "beats": ["giới thiệu", "định nghĩa"], "motifs": ["card trắng", "số lớn"]},
        })  # fmt: skip

    report = build_report([sample(90, 150, [10, 20, 30, 40], "câu hỏi"), sample(140, 150, [20, 40, 60, 80, 100], "con số")])
    assert "Số video mẫu: 2" in report and "trung vị 115 giây" in report
    assert "CÁC MẪU KHÁC NHAU" in report and "thời lượng lệch nhiều" in report and "số nhịp khác nhau" in report
    assert "bottom" in report and "card trắng (×2)" in report and "#10203a (×2)" in report
    assert build_report([]) == "(chưa có mẫu nào)"


def test_report_turns_measured_motion_into_numbers_for_the_motion_rules():
    from marketing_producer.formats.report import build_report
    from stensor_contracts.marketing.format import SampleAnalysis

    def sample(moving, longest, shots, effects):
        return SampleAnalysis.model_validate({
            "durationSec": 60, "width": 1080, "height": 1920, "fps": 30, "videoCodec": "h264", "bitrate": 1,
            "motion": {"movingShare": moving, "longestStaticSec": longest, "staticLongSec": 0, "shotChanges": shots,
                       "eventsRate": 4, "energy": [], "peaks": []},
            "visual": {"effects": effects, "unknownEffects": ["chữ rơi như mưa"], "onScreenWords": 8},
        })  # fmt: skip

    report = build_report([sample(0.5, 3.0, 19, ["enter:pop", "camera:push"]), sample(0.6, 2.0, 14, ["enter:pop"])])
    assert "Thời gian có chuyển động: trung vị 55%" in report
    assert "maxStaticSec ≈ 2.5" in report and "shotEverySec ≈" in report
    assert "enter:pop (×2)" in report and "CHƯA có tên" in report and "chữ rơi như mưa" in report
    assert "Số chữ hiện cùng lúc" in report
    assert "Thời gian có chuyển động" not in build_report([SampleAnalysis.model_validate({
        "durationSec": 60, "width": 1080, "height": 1920, "fps": 30, "videoCodec": "h264", "bitrate": 1})])
