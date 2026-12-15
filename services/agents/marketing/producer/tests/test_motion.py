import pytest
from marketing_producer.spec.motion import (
    SentenceTime,
    beat_offsets,
    canvas_issues,
    lint_motion,
    longest_static,
    phrase_sec,
    scene_words,
    sentence_times,
    shot_times,
)
from marketing_producer.video.build import build_explainer_props
from marketing_producer.voice.script import build_chapter_script
from stensor_contracts.marketing import SceneAudio
from stensor_contracts.marketing.format import default_format_profile
from stensor_contracts.marketing.video import ChapterSpec

CAPTION = "Mô hình thế giới học cách dự đoán. Nó chỉ cần 867 tham số. Vì vậy chạy được trên laptop. Hãy thử xem."
SENTENCES = [
    SentenceTime(0.0, 2.5, "Mô hình thế giới học cách dự đoán.", 0),
    SentenceTime(3.0, 2.5, "Nó chỉ cần 867 tham số.", 35),
    SentenceTime(6.0, 2.5, "Vì vậy chạy được trên laptop.", 59),
    SentenceTime(9.0, 1.5, "Hãy thử xem.", 89),
]
DURATION = 11.0


def spec(scene, **extra) -> ChapterSpec:
    return ChapterSpec.model_validate({
        "label": "BẰNG CHỨNG", "narration": CAPTION, "caption": CAPTION, "highlights": ["867 tham số"],
        "scene": scene, **extra,
    })  # fmt: skip


HERO = {"layout": "heroCard", "title": "Chạy trên laptop", "subtitle": "Nhỏ gọn", "illustration": "chip"}
STAT = {"layout": "statHero", "value": "867", "unit": "tham số", "label": "bộ điều khiển rất nhỏ"}


@pytest.fixture(scope="module")
def rules():
    return default_format_profile().motion


def test_phrase_sec_lands_inside_the_sentence_that_holds_it():
    at = phrase_sec(CAPTION, SENTENCES, "867 tham số")
    assert at is not None and 3.0 < at < 5.5
    assert phrase_sec(CAPTION, SENTENCES, "MÔ HÌNH") == 0.0
    assert phrase_sec(CAPTION, SENTENCES, "không có") is None


def test_scene_words_count_what_the_viewer_reads_not_the_layout_keys():
    assert scene_words(spec(HERO).scene) == 5  # title + subtitle
    canvas = spec({"layout": "canvas", "elements": [
        {"kind": "text", "x": 0, "y": 0, "w": 6, "h": 2, "text": "ba chữ thôi", "tone": "coral"},
        {"kind": "icon", "x": 7, "y": 0, "w": 3, "h": 3, "icon": "chip"}]}).scene  # fmt: skip
    assert scene_words(canvas) == 3


def test_canvas_issues_catch_bounds_overlap_and_misused_effects():
    bad = spec({"layout": "canvas", "elements": [
        {"kind": "text", "x": 10, "y": 0, "w": 4, "h": 2, "text": "tràn"},
        {"kind": "text", "x": 0, "y": 0, "w": 5, "h": 3, "text": "một", "enter": "countUp"},
        {"kind": "shape", "x": 2, "y": 1, "w": 4, "h": 3, "shape": "rect"},
        {"kind": "number", "x": 0, "y": 6, "w": 4, "h": 2, "text": "không số"},
        {"kind": "icon", "x": 6, "y": 6, "w": 2, "h": 2, "enter": "typewriter"},
        {"kind": "arrow", "x": 0, "y": 9, "w": 6, "h": 1}]}).scene  # fmt: skip
    text = "\n".join(canvas_issues(bad))
    for needle in ("vượt lưới", "countUp chỉ dùng", "chồng lên nhau", "phải chứa chữ số", "thiếu icon", "typewriter chỉ dùng", "thiếu direction"):
        assert needle in text, needle
    good = spec({"layout": "canvas", "elements": [
        {"kind": "number", "x": 0, "y": 0, "w": 6, "h": 3, "text": "867", "enter": "countUp"},
        {"kind": "arrow", "x": 1, "y": 1, "w": 6, "h": 1, "direction": "right", "enter": "draw"}]}).scene  # fmt: skip
    assert canvas_issues(good) == []  # an arrow may cross other things


def test_beat_offsets_mirror_the_renderer_spacing():
    offsets = beat_offsets(4, 8.0)
    assert len(offsets) == 4 and offsets[0] == pytest.approx(0.2) and offsets[1] - offsets[0] == pytest.approx(26 / 30)
    assert beat_offsets(4, 1.0)[1] - beat_offsets(4, 1.0)[0] == pytest.approx(9 / 30)  # never faster than the minimum


def test_one_still_scene_for_eleven_seconds_is_too_static_and_too_long_for_one_shot(rules):
    issues = lint_motion(spec(STAT), 1, rules, SENTENCES, DURATION)
    text = "\n".join(issues)
    assert "đoạn đứng yên" in text and "chỉ có 1 shot" in text


def test_shots_and_cues_fix_both_problems(rules):
    staged = spec(STAT, motion={"camera": "push", "cues": [{"phrase": "867 tham số", "effect": "punch"}]}, shots=[
        {"fromSentence": 1, "scene": {"layout": "kineticText", "lines": ["chỉ 867", "tham số"], "accent": 0}, "transition": "slide"},
        {"fromSentence": 2, "scene": {"layout": "checklist", "items": [{"text": "chạy trên laptop"}, {"text": "không cần GPU"}]}, "transition": "wipe"},
        {"fromSentence": 3, "scene": HERO, "transition": "fade"}])  # fmt: skip
    assert lint_motion(staged, 1, rules, SENTENCES, DURATION) == []
    times = shot_times(staged, SENTENCES, DURATION)
    assert [round(t.start, 1) for t in times] == [0.0, 3.0, 6.0, 9.0]
    assert longest_static(times, DURATION)[0] <= rules.max_static_sec


def test_a_looping_element_keeps_the_picture_alive(rules):
    scene = {"layout": "canvas", "elements": [
        {"kind": "icon", "x": 1, "y": 1, "w": 4, "h": 4, "icon": "chip", "enter": "pop", "loop": "float"},
        {"kind": "text", "x": 6, "y": 1, "w": 5, "h": 2, "text": "nhỏ gọn", "atPhrase": "867 tham số"}]}  # fmt: skip
    two = spec(scene, shots=[{"fromSentence": 2, "scene": scene}])
    times = shot_times(two, SENTENCES, DURATION)
    assert times[0].loops_from is not None and longest_static(times, DURATION)[0] == 0


def test_names_outside_the_formats_lists_and_bad_sentences_are_refused(rules):
    narrow = rules.model_copy(update={"camera": ["none"], "transitions": ["cut", "fade"], "kinetic_text": False})
    chapter = spec(HERO, motion={"camera": "push", "cues": [{"phrase": "câu không có", "effect": "flash"}]}, shots=[
        {"fromSentence": 2, "scene": {"layout": "kineticText", "lines": ["một"]}, "transition": "clock"},
        {"fromSentence": 7, "scene": HERO}])  # fmt: skip
    text = "\n".join(lint_motion(chapter, 3, narrow, SENTENCES, DURATION))
    for needle in ("camera push không được phép", "chuyển cảnh clock không được phép", "không nằm trong caption", "chữ động (kineticText)", "chỉ có 4 câu"):
        assert needle in text, needle


def test_too_many_words_on_screen_is_a_hard_issue(rules):
    wordy = spec({"layout": "bulletIcons", "title": "Một hai ba bốn năm sáu bảy tám chín mười", "items": [
        {"icon": "chip", "title": "mười một mười hai mười ba", "text": "mười bốn mười lăm mười sáu"},
        {"icon": "cloud", "title": "mười bảy mười tám"}]})  # fmt: skip
    assert any("chữ trên màn hình" in i for i in lint_motion(wordy, 1, rules, SENTENCES, 3.0))


def test_sentence_times_follow_the_clips_and_pauses():
    profile = default_format_profile()
    script = build_chapter_script(CAPTION, profile)
    clips = [SceneAudio(index=0, sentence=i, cache_key=f"k{i}", file=f"a{i}.wav", duration_sec=2.0) for i in range(4)]
    times = sentence_times(script, clips, 2.45)
    assert [t.text for t in times] == [s.display for s in script.sentences]
    assert times[1].start == pytest.approx(2.0 + script.sentences[0].pause_after_sec)
    estimated = sentence_times(script, None, 2.45)
    assert estimated[0].duration == pytest.approx(len(script.sentences[0].display.split()) / 2.45)


def test_render_props_resolve_shots_and_cues_to_frames_of_the_real_voice():
    profile = default_format_profile()
    script = [build_chapter_script(CAPTION, profile)] * 4
    from stensor_contracts.marketing.video import VideoSpec

    staged = spec(STAT, motion={"enter": "pop", "cues": [{"phrase": "867 tham số", "effect": "punch"}]}, shots=[
        {"fromSentence": 1, "scene": HERO, "transition": "slide", "camera": "drift"},
        {"fromSentence": 40, "scene": HERO}])  # fmt: skip
    plain = spec(STAT)
    video = VideoSpec(title="Thử", chapters=[staged, plain, plain, plain])
    audio = [SceneAudio(index=c, sentence=i, cache_key=f"{c}{i}", file=f"a{c}{i}.wav", duration_sec=2.0) for c in range(4) for i in range(4)]
    props = build_explainer_props(video, audio, profile, script=script)
    first, second = props.chapters[0], props.chapters[1]
    assert second.shots == []  # an unstaged chapter keeps the old single-scene path
    assert [s.start_frame for s in first.shots] == [0, first.lead_frames + round(first.segments[1].start_sec * 30)]  # the shot at sentence 40 is dropped
    assert first.shots[0].enter == "pop" and first.shots[1].transition == "slide" and first.shots[1].camera == "drift"
    cue = first.shots[0].cues[0]
    assert cue.effect == "punch" and first.shots[0].start_frame < cue.frame < first.duration_in_frames
