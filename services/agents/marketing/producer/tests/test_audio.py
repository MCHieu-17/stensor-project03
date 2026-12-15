"""P4 audio: script, per-sentence segments, sentence subtitles, library and early refusal."""

import json

import pytest
from marketing_producer.audio.library import Library
from marketing_producer.pipeline import produce_video
from marketing_producer.video.build import FPS, build_explainer_props
from marketing_producer.video.srt import build_srt
from marketing_producer.voice.script import build_chapter_script, estimate_seconds, split_sentences
from stensor_agent_kit import AgentTaskError, Storage
from stensor_contracts.marketing import Alignment, ProduceInput, SceneAudio
from stensor_contracts.marketing.format import AudioRules
from stensor_contracts.marketing.video import VideoSpec

from .conftest import Ctx, make_variant
from .test_spec_pipeline import produce_input

# ------------------------------------------------------------------ script


def test_sentences_split_on_stops_but_not_inside_numbers():
    assert split_sentences("Giá 1.200 USD. Rẻ không? Rất rẻ!") == ["Giá 1.200 USD.", "Rẻ không?", "Rất rẻ!"]
    assert split_sentences("Một câu duy nhất.") == ["Một câu duy nhất."]
    assert split_sentences('Anh nói "được." Rồi đi.') == ['Anh nói "được."', "Rồi đi."]


def test_script_keeps_display_and_spoken_apart_with_pauses(profile):
    s = build_chapter_script("Năm 2018 có 30% người dùng GPU. Bạn thấy sao? Tuyệt!", profile).sentences
    assert s[0].display == "Năm 2018 có 30% người dùng GPU."
    assert s[0].spoken == "Năm hai nghìn không trăm mười tám có ba mươi phần trăm người dùng gi pi iu."
    text = "Năm 2018 có 30% người dùng GPU. Bạn thấy sao? Tuyệt!"
    assert [x.char_start for x in s] == [0, text.index("Bạn"), text.index("Tuyệt")]
    a = profile.audio
    assert [x.pause_after_sec for x in s] == [a.sentence_pause_ms / 1000, a.question_pause_ms / 1000, 0.0]


def test_numbers_as_words_false_leaves_digits_for_the_engine(profile):
    raw = profile.model_dump(mode="json", by_alias=True)
    raw["language"]["numbersAsWords"] = False
    s = build_chapter_script("Có 30% người dùng.", type(profile).model_validate(raw)).sentences
    assert s[0].spoken == "Có 30% người dùng."


def test_estimate_counts_words_pauses_lead_and_tail(profile):
    chapter = build_chapter_script("Một hai ba bốn năm. Sáu bảy tám chín mười.", profile)
    t = profile.timing
    expected = t.lead_sec + 10 / t.words_per_second + profile.audio.sentence_pause_ms / 1000 + t.tail_sec
    assert estimate_seconds([chapter], profile) == pytest.approx(expected)


# ------------------------------------------------------------------ props with segments


def _spec(*narrations):
    narrations = [*narrations, *[narrations[-1]] * max(0, 4 - len(narrations))]  # a spec needs 4+ chapters
    scene = {"layout": "heroCard", "title": "TIÊU ĐỀ", "subtitle": "phụ đề", "illustration": "cube"}
    return VideoSpec.model_validate({
        "title": "Thử",
        "chapters": [
            {"label": f"Ch {i}", "narration": n, "caption": n, "highlights": ["hai"], "scene": scene}
            for i, n in enumerate(narrations)
        ],
    })  # fmt: skip


def _clips(script, durations):
    clips = []
    for i, chapter in enumerate(script):
        for j, sentence in enumerate(chapter.sentences):
            n = len(sentence.display)
            alignment = Alignment(characters=list(sentence.display), starts=[k * 0.05 for k in range(n)],
                                  ends=[k * 0.05 + 0.04 for k in range(n)])  # fmt: skip
            clips.append(SceneAudio(index=i, sentence=j, cache_key="k", file=f"cache/tts/{i}-{j}.wav",
                                    duration_sec=durations.get((i, j), 1.0), alignment=alignment))  # fmt: skip
    return clips


def test_segments_are_timed_with_pauses_and_words_follow_them(profile):
    spec = _spec("Một hai ba bốn năm sáu. Bảy tám chín mười mười một mười hai?", "Chỉ một câu thôi nhưng đủ dài để hợp lệ nhé.")
    script = [build_chapter_script(c.caption, profile) for c in spec.chapters]
    props = build_explainer_props(spec, _clips(script, {(0, 0): 2.0, (0, 1): 3.0, (1, 0): 1.5}), profile, script=script)
    first, second = props.chapters[:2]
    s0, s1 = first.segments
    assert (s0.start_sec, s0.duration_sec) == (0, 2.0) and s0.char_start == 0
    assert s1.start_sec == pytest.approx(2.0 + profile.audio.sentence_pause_ms / 1000)
    assert s1.char_start == len("Một hai ba bốn năm sáu. ") and first.audio_src == ""
    t = profile.timing
    assert first.audio_duration_sec == pytest.approx(s1.start_sec + 3.0)
    assert first.duration_in_frames == round((t.lead_sec + first.audio_duration_sec + t.tail_sec) * FPS)
    assert second.start_frame == first.duration_in_frames
    # words of the second sentence are shifted into chapter time and point into the whole caption
    later = [w for w in first.words if w.char_start >= s1.char_start]
    assert later[0].start == pytest.approx(s1.start_sec) and later[0].text == "Bảy"
    assert [w.text for w in first.words if w.highlight] == ["hai"]


def test_srt_never_joins_two_sentences_in_one_cue(profile):
    spec = _spec("Câu thứ nhất khá ngắn. Câu thứ hai cũng ngắn. Câu thứ ba là cuối.")
    script = [build_chapter_script(c.caption, profile) for c in spec.chapters]
    props = build_explainer_props(spec, _clips(script, {(0, 0): 1.0, (0, 1): 1.0, (0, 2): 1.0}), profile, script=script)
    cues = [c for c in build_srt(props.chapters[:1]).split("\n\n") if c.strip()]
    assert len(cues) == 3 and "Câu thứ nhất khá ngắn." in cues[0] and "Câu thứ hai cũng ngắn." in cues[1]


def test_without_a_script_the_old_single_clip_path_still_works(profile):
    spec = _spec("Một hai ba bốn năm sáu bảy tám chín mười, đủ dài rồi.")
    clip = SceneAudio(index=0, cache_key="k", file="cache/tts/a.wav", duration_sec=2.0)
    props = build_explainer_props(spec, [clip], profile)
    assert props.chapters[0].audio_src == "cache/tts/a.wav" and props.chapters[0].segments == []


# ------------------------------------------------------------------ library


def _library(storage: Storage, bgm=(), sfx=()):
    root = storage.root / "audio"
    (root / "bgm").mkdir(parents=True, exist_ok=True)
    (root / "sfx").mkdir(parents=True, exist_ok=True)
    for entry in [*bgm, *sfx]:
        (storage.root / entry["file"]).write_bytes(b"x")
    (root / "manifest.json").write_text(json.dumps({"bgm": list(bgm), "sfx": list(sfx)}), "utf-8")


def test_only_licensed_existing_files_are_usable(storage):
    _library(storage, bgm=[
        {"id": "ok", "file": "audio/bgm/ok.mp3", "mood": "calm", "license": "CC0"},
        {"id": "unknown", "file": "audio/bgm/unknown.mp3", "mood": "calm", "license": "CẦN XÁC MINH"},
        {"id": "nolic", "file": "audio/bgm/nolic.mp3", "mood": "calm", "license": ""},
    ])  # fmt: skip
    (storage.root / "audio/bgm/ghost.mp3").unlink(missing_ok=True)
    lib = Library.load(storage)
    assert [t.id for t in lib.bgm] == ["ok"]
    assert Library.load(Storage(storage.root / "nowhere")).bgm == []  # no manifest → empty, no error


def test_bgm_pick_follows_the_formats_mood_order_and_is_stable(storage):
    _library(storage, bgm=[
        {"id": "t1", "file": "audio/bgm/t1.mp3", "mood": "tech", "license": "CC0"},
        {"id": "c1", "file": "audio/bgm/c1.mp3", "mood": "calm", "license": "CC0"},
        {"id": "c2", "file": "audio/bgm/c2.mp3", "mood": "calm", "license": "CC0"},
    ])  # fmt: skip
    lib, rules = Library.load(storage), AudioRules()
    pick = lib.pick_bgm(rules, "p/post-1")
    assert pick.tag == "calm" and lib.pick_bgm(rules, "p/post-1") == pick  # first mood wins; stable per video
    assert lib.pick_bgm(AudioRules(bgm={"enabled": False}), "x") is None
    assert lib.pick_bgm(AudioRules(bgm={"moods": ["epic"]}), "x") is None


def test_sfx_cues_go_on_chapter_changes_and_respect_the_cap(storage, profile):
    _library(storage, sfx=[{"id": "w", "file": "audio/sfx/w.wav", "kind": "whoosh", "license": "CC0"}])
    spec = _spec(*["Một câu ở đây nhưng đủ dài để hợp lệ nhé các bạn."] * 8)
    script = [build_chapter_script(c.caption, profile) for c in spec.chapters]
    clips = _clips(script, {(i, 0): 2.0 for i in range(8)})
    chapters = build_explainer_props(spec, clips, profile, script=script).chapters
    lib = Library.load(storage)
    cues = lib.plan_sfx(profile.audio, chapters)
    assert len(cues) == 6 and cues[0].start_frame == chapters[1].start_frame - 3
    assert len({c.start_frame for c in cues}) == 6 and all(c.src == "audio/sfx/w.wav" for c in cues)
    assert len(lib.plan_sfx(AudioRules(sfx={"max_per_video": 2}), chapters)) == 2
    assert lib.plan_sfx(AudioRules(sfx={"enabled": False}), chapters) == []
    assert Library([], []).plan_sfx(profile.audio, chapters) == []


# ------------------------------------------------------------------ pipeline


async def test_pipeline_mixes_the_library_bgm_with_the_formats_rules(make_deps, profile, voice, storage, tools):
    _library(storage, bgm=[{"id": "c1", "file": "audio/bgm/c1.mp3", "mood": "calm", "license": "CC0"}],
             sfx=[{"id": "w", "file": "audio/sfx/w.wav", "kind": "whoosh", "license": "CC0"}])  # fmt: skip
    await produce_video(Ctx(), produce_input(profile, voice), make_deps())
    props = tools.calls[0][1]["props"]
    assert props["bgmSrc"] == "audio/bgm/c1.mp3" and props["bgmVolume"] == profile.audio.bgm.volume
    assert props["bgmDuck"] == profile.audio.bgm.duck_to and len(props["sfx"]) == 6


async def test_pipeline_without_a_library_uses_the_legacy_bgm_file_or_none(make_deps, profile, voice, storage, tools):
    (storage.root / "bgm").mkdir()
    (storage.root / "bgm/old.mp3").write_bytes(b"x")
    await produce_video(Ctx(), produce_input(profile, voice), make_deps(bgm_file="bgm/old.mp3", bgm_volume=0.07))
    props = tools.calls[0][1]["props"]
    assert props["bgmSrc"] == "bgm/old.mp3" and props["bgmVolume"] == 0.07 and props.get("bgmDuck", 1.0) == 1.0 and props.get("sfx", []) == []


async def test_a_video_that_cannot_fit_is_refused_before_any_speech_is_made(make_deps, profile, voice, tools):
    long = " ".join(["từ"] * 70) + "."
    variant = make_variant(outline=[{"label": f"C{i}", "narration": long, "visualIdea": "Card."} for i in range(8)])
    deps = make_deps()
    with pytest.raises(AgentTaskError) as err:
        await produce_video(Ctx(), ProduceInput(project_id="p", post_id="q", variant=variant, format_profile=profile, voice=voice), deps)
    assert err.value.code == "too_long" and "chưa tốn lượt tạo giọng" in err.value.message
    assert not [c for c, _ in tools.calls if c.startswith("tools.tts")]
