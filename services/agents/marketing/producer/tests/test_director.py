import json

from marketing_producer.audio.library import Library
from marketing_producer.director import direct
from marketing_producer.director.fallback import clip, default_highlights, fallback_spec
from marketing_producer.pipeline import produce_video
from marketing_producer.spec.lint import lint_figures, lint_spec
from marketing_producer.voice.script import build_script
from stensor_agent_kit import LLMClient
from stensor_contracts.marketing import ProduceInput, SceneAudio
from stensor_contracts.marketing.format import profile_chapter_chars_cap
from stensor_contracts.marketing.video import StatHero

from .conftest import Ctx, make_variant

CHAPTERS = 8


def act(tool, **args):
    return {"tool": tool, "args": args}


class Chat:
    """Scripted model. An item may be a callable(messages) -> action, to react to what the model was told."""

    def __init__(self, *items):
        self.items, self.seen = list(items), []

    async def __call__(self, messages, temperature, max_tokens):
        self.seen.append(messages[-1]["content"])
        item = self.items.pop(0)
        item = item(messages) if callable(item) else item
        return (item if isinstance(item, str) else json.dumps(item)), None


def audio_for(script) -> list[SceneAudio]:
    return [
        SceneAudio(index=i, sentence=j, cache_key=f"k{i}{j}", file=f"cache/tts/{i}-{j}.wav", duration_sec=2.0)
        for i, c in enumerate(script)
        for j in range(len(c.sentences))
    ]


def scene_calls(spec):
    return [act("set_scene", chapter=i, scene=c.scene.wire(), highlights=c.highlights) for i, c in enumerate(spec.chapters, 1)]


def setup(profile, **variant_over):
    variant = make_variant(**variant_over)
    script = build_script([c.narration for c in variant.outline], profile)
    return variant, script, audio_for(script)


async def run_director(make_deps, profile, chat, **kw):
    variant, script, audio = setup(profile)
    deps = make_deps(mock_agents=False, llm=LLMClient(chat=chat))
    spec = await direct(
        Ctx(), deps, variant=variant, profile=profile, script=script, audio=audio,
        library=kw.pop("library", Library([], [])), project_id="p", post_id="x", **kw,
    )  # fmt: skip
    return spec, variant


# ------------------------------------------------------------------ the code-built draft


def test_clip_cuts_at_a_word_and_never_adds_an_ellipsis():
    text = "Một câu khá dài để thử việc cắt chữ theo ranh giới từ chứ không cắt giữa từ."
    out = clip(text, 30)
    assert len(out) <= 30 and text.startswith(out) and not out.endswith(("...", "…", " "))
    assert clip("Ngắn thôi.", 30) == "Ngắn thôi"


def test_default_highlights_stay_inside_one_sentence():
    narration = "Năm 2018 có 867 tham số điều khiển. Câu thứ hai nói về chuyện hoàn toàn khác biệt."
    (phrase,) = default_highlights(narration)
    assert phrase in narration and ". " not in phrase and "2018" in phrase


def test_fallback_spec_always_satisfies_the_format_rules(profile):
    variant = make_variant()
    spec = fallback_spec(variant, profile)
    assert lint_spec(spec, variant.outline, profile_chapter_chars_cap(profile), profile.visual.layout_policy) == []
    assert spec.chapters[0].scene.layout in profile.visual.layout_policy.first
    assert spec.chapters[-1].scene.layout in profile.visual.layout_policy.last
    assert all(c.narration == o.narration.strip() for c, o in zip(spec.chapters, variant.outline, strict=True))


def test_fallback_follows_the_planners_visual_kind_and_uses_only_figures_the_text_says(profile):
    kinds = ["analogy", "define", "stat", "list", "hero", "define", "list", "cta"]
    outline = [
        {"label": f"CHƯƠNG {i}", "narration": ("Mức tăng là 867 phần trăm so với năm trước. " if k == "stat" else "") + "Đây là một câu giải thích ngắn gọn về công nghệ. Nó cho thấy cách hệ thống học từ dữ liệu.",
         "visualIdea": "Card minh hoạ.", "visualKind": k}
        for i, k in enumerate(kinds, 1)
    ]  # fmt: skip
    variant = make_variant(outline=outline)
    spec = fallback_spec(variant, profile)
    layouts = [c.scene.layout for c in spec.chapters]
    assert layouts[2] == "statHero" and spec.chapters[2].scene.value == "867"
    assert lint_figures(spec.chapters) == []
    assert len(set(layouts)) >= profile.visual.layout_policy.min_distinct


def test_a_card_cannot_invent_a_number(profile):
    spec = fallback_spec(make_variant(), profile)
    bad = spec.chapters[1].model_copy(update={"scene": StatHero(layout="statHero", value="867", unit="x", label="y")})
    errors = lint_figures([bad], first_number=2)
    assert errors and "Chương 2: số 867" in errors[0]


def test_a_highlight_across_two_sentences_is_rejected(profile):
    variant = make_variant()
    spec = fallback_spec(variant, profile)
    caption = spec.chapters[0].caption
    first_end = caption.index(". ") + 1
    across = caption[first_end - 8 : first_end + 10]
    bad = spec.chapters[0].model_copy(update={"highlights": [across]})
    spec = spec.model_copy(update={"chapters": [bad, *spec.chapters[1:]]})
    assert any("nằm ở hai câu" in e for e in lint_spec(spec, variant.outline, 260))


# ------------------------------------------------------------------ the tool loop


async def test_director_walks_every_chapter_then_checks_and_finishes(make_deps, profile):
    variant = make_variant()
    wanted = fallback_spec(variant, profile)
    chat = Chat(act("catalog"), act("layout_doc", layout="heroCard"), *scene_calls(wanted), act("check"), act("finish"))
    spec, _ = await run_director(make_deps, profile, chat)
    assert [c.scene.layout for c in spec.chapters] == [c.scene.layout for c in wanted.chapters]
    assert len(chat.seen) == 2 + CHAPTERS + 2
    assert "nháp" in chat.seen[2] and "Chương 1" in chat.seen[0]  # the brief shows real sentence lengths
    assert "(2.0s)" in chat.seen[0]
    assert "[✓]" in chat.seen[-1] and "nháp" not in chat.seen[-1].split("TRẠNG THÁI HIỆN TẠI")[1].split("CÁC BƯỚC")[0]


async def test_finish_is_refused_while_chapters_are_still_drafts(make_deps, profile):
    wanted = fallback_spec(make_variant(), profile)
    chat = Chat(act("finish"), *scene_calls(wanted), act("finish"))
    spec, _ = await run_director(make_deps, profile, chat)
    assert "bản nháp" in chat.seen[1]  # told right after the first, refused finish
    assert len(spec.chapters) == CHAPTERS


async def test_a_card_with_an_invented_number_is_refused_and_the_model_can_fix_it(make_deps, profile):
    wanted = fallback_spec(make_variant(), profile)
    invented = act("set_scene", chapter=2, scene={"layout": "statHero", "value": "4242", "unit": "x", "label": "con số lạ"})
    chat = Chat(invented, *scene_calls(wanted), act("finish"))
    spec, _ = await run_director(make_deps, profile, chat)
    assert "số 4242 trên card không có trong lời thoại" in chat.seen[1]
    assert spec.chapters[1].scene.layout == wanted.chapters[1].scene.layout


async def test_schema_errors_name_the_field_and_do_not_change_the_state(make_deps, profile):
    wanted = fallback_spec(make_variant(), profile)
    broken = act("set_scene", chapter=1, scene={"layout": "heroCard", "title": "x" * 80, "subtitle": "ok", "illustration": "spark"})
    chat = Chat(broken, *scene_calls(wanted), act("finish"))
    await run_director(make_deps, profile, chat)
    assert "Cảnh không hợp lệ" in chat.seen[1] and "title" in chat.seen[1]


async def test_text_that_overflows_blocks_finish_until_the_scene_changes(make_deps, profile, tools):
    wanted = fallback_spec(make_variant(), profile)
    tools.overflow = {2: [{"text": "TỪ QUÁ DÀI", "kind": "clipped-x", "detail": "900px in 800px"}]}

    def fix(messages):
        tools.overflow = {}  # the renderer now sees a scene that fits
        scene = wanted.chapters[1].scene.wire()
        key = next(k for k in ("subtitle", "title", "term", "label", "payoff") if k in scene)
        scene[key] = scene[key][:-1]  # a different (shorter) text → the scene is measured again
        return act("set_scene", chapter=2, scene=scene)

    chat = Chat(*scene_calls(wanted), act("check"), fix, act("finish"))
    spec, _ = await run_director(make_deps, profile, chat)
    assert "TỪ QUÁ DÀI" in chat.seen[CHAPTERS + 1] and "rộng hơn khung" in chat.seen[CHAPTERS + 1]
    assert len(chat.seen) == CHAPTERS + 3 and spec.chapters[1].scene


async def test_without_a_working_model_the_video_still_gets_a_valid_spec(make_deps, profile):
    chat = Chat(*["không phải JSON"] * 6)
    spec, variant = await run_director(make_deps, profile, chat)
    assert lint_spec(spec, variant.outline, profile_chapter_chars_cap(profile), profile.visual.layout_policy) == []


async def test_previews_are_capped(make_deps, profile):
    wanted = fallback_spec(make_variant(), profile)
    chat = Chat(*[act("preview", chapter=1)] * 5, *scene_calls(wanted), act("finish"))
    await run_director(make_deps, profile, chat)
    assert "Đã hết lượt dùng preview" in chat.seen[5]


async def test_audio_tool_only_offers_what_the_library_really_has(make_deps, profile, storage):
    (storage.root / "audio/bgm").mkdir(parents=True)
    (storage.root / "audio/sfx").mkdir(parents=True)
    (storage.root / "audio/bgm/c.mp3").write_bytes(b"x")
    (storage.root / "audio/sfx/w.wav").write_bytes(b"x")
    (storage.root / "audio/manifest.json").write_text(json.dumps({
        "bgm": [{"id": "c", "file": "audio/bgm/c.mp3", "mood": "calm", "license": "CC0"}],
        "sfx": [{"id": "w", "file": "audio/sfx/w.wav", "kind": "whoosh", "license": "CẦN XÁC MINH"}],
    }))  # fmt: skip
    library = Library.load(storage)
    wanted = fallback_spec(make_variant(), profile)
    chat = Chat(
        act("assets"), act("set_audio", bgm_mood="epic"), act("set_audio", sfx_chapters=[3]),
        act("set_audio", bgm_mood="calm"), *scene_calls(wanted), act("finish"),
    )  # fmt: skip
    spec, _ = await run_director(make_deps, profile, chat, library=library)
    assert "calm" in chat.seen[1] and "không có file hiệu ứng nào" in chat.seen[1]
    assert "Nhạc 'epic' không dùng được" in chat.seen[2] and "Không có file hiệu ứng" in chat.seen[3]
    assert spec.audio and spec.audio.bgm_mood == "calm"


async def test_quick_fix_starts_from_the_approved_spec_and_keeps_untouched_chapters(make_deps, profile):
    variant = make_variant()
    approved = fallback_spec(variant, profile)
    new_scene = {"layout": "promptWorld", "prompt": "Tiêu đề mới", "illustration": "cube"}
    chat = Chat(act("set_scene", chapter=1, scene=new_scene), act("finish"))
    spec, _ = await run_director(make_deps, profile, chat, feedback="đổi cảnh đầu", previous=approved)
    assert spec.chapters[0].scene.prompt == "Tiêu đề mới"
    assert [c.scene for c in spec.chapters[1:]] == [c.scene for c in approved.chapters[1:]]
    assert "GÓP Ý CỦA NGƯỜI DUYỆT" in chat.seen[0] and "đổi cảnh đầu" in chat.seen[0]


# ------------------------------------------------------------------ in the pipeline


async def test_pipeline_runs_the_director_after_the_voice_and_ships_its_audio_plan(make_deps, profile, voice, storage, tools):
    variant = make_variant()
    wanted = fallback_spec(variant, profile)
    chat = Chat(*scene_calls(wanted), act("finish"))
    ctx = Ctx()
    deps = make_deps(mock_agents=False, llm=LLMClient(chat=chat))
    out = await produce_video(ctx, ProduceInput(project_id="p", post_id="x", variant=variant, format_profile=profile, voice=voice), deps)
    assert ctx.steps() == ["synthesizing", "writing_spec", "rendering"]
    assert [c.scene.layout for c in out.spec.chapters] == [c.scene.layout for c in wanted.chapters]
    spec_event = next(d for _, _, d in ctx.events if d and "spec" in d)
    assert spec_event["step"] == "rendering"  # the spec is published once it is final


async def test_when_the_director_runs_out_of_steps_its_work_is_kept_if_only_the_rhythm_is_off(make_deps, profile):
    variant = make_variant()
    approved = fallback_spec(variant, profile)
    # 1 and 2 would both be heroCard: a rhythm error, but the chapters themselves are fine
    twin = {"layout": "heroCard", "title": "Tiêu đề mới", "subtitle": "Phụ đề mới", "illustration": "cube"}
    chat = Chat(act("set_scene", chapter=1, scene=twin), *["không phải JSON"] * 6)
    spec, _ = await run_director(make_deps, profile, chat, feedback="đổi cảnh đầu", previous=approved)
    assert spec.chapters[0].scene.title == "Tiêu đề mới"  # not thrown away for a rhythm issue


# ------------------------------------------------------------------ M0: no circling, no cut text, credit always shown


async def test_a_model_that_only_reads_documents_is_stopped_early_and_the_video_still_comes_out(make_deps, profile):
    chat = Chat(*([act("catalog")] + [act("layout_doc", layout=n) for n in ("heroCard", "statHero", "timeline", "ctaCard", "quizCards", "bulletIcons")] * 3))
    spec, variant = await run_director(make_deps, profile, chat)
    assert len(chat.seen) <= 8  # cut off by the loop, not after every step
    assert len(spec.chapters) == len(variant.outline)


async def test_the_brief_already_holds_the_docs_of_the_suggested_layouts_and_the_notebook_keeps_what_was_read(make_deps, profile):
    variant, script, audio = setup(profile)
    chat = Chat(act("layout_doc", layout="timeline"), act("catalog"))
    deps = make_deps(mock_agents=False, llm=LLMClient(chat=chat))
    await direct(Ctx(), deps, variant=variant, profile=profile, script=script, audio=audio,
                 library=Library([], []), project_id="p", post_id="x")  # fmt: skip
    assert "TÀI LIỆU CÁC LAYOUT GỢI Ý" in chat.seen[0] and "trường:" in chat.seen[0]
    assert "SỔ TAY" in chat.seen[1] and "timeline" in chat.seen[1].split("SỔ TAY")[1]


def test_fallback_never_cuts_a_sentence_in_the_middle(profile):
    variant = make_variant()
    spec = fallback_spec(variant, profile)
    said = " ".join(o.narration for o in variant.outline)
    for chapter in spec.chapters:
        wire = chapter.scene.wire()
        for key in ("subtitle", "supportingText", "note", "label", "prompt"):
            text = wire.get(key)
            if text:
                assert text in said, f"{key}={text!r} is not a whole piece of what is said"


def test_credit_line_prefers_the_plan_sources_then_the_format_default(profile):
    from marketing_producer.spec.credit import credit_line

    variant = make_variant()
    assert credit_line(variant, profile) == profile.source_policy.default_text
    named = variant.model_copy(update={"sources": ["The Verge", "NVIDIA", "WIRED"]})
    assert credit_line(named, profile) == "The Verge, NVIDIA"  # general_sources_max = 2


def test_fallback_is_staged_in_several_shots_and_obeys_the_motion_rules(profile):
    from marketing_producer.spec.motion import (
        lint_motion,
        longest_static,
        sentence_times,
        shot_times,
    )
    from marketing_producer.voice.script import build_chapter_script

    variant = make_variant()
    spec = fallback_spec(variant, profile)
    assert sum(len(c.shots) for c in spec.chapters) >= CHAPTERS  # at least one change of picture per chapter on average
    rules = profile.motion
    for i, chapter in enumerate(spec.chapters, 1):
        script = build_chapter_script(chapter.narration, profile)
        times = sentence_times(script, None, profile.timing.words_per_second)
        duration = times[-1].start + times[-1].duration + profile.timing.tail_sec
        assert lint_motion(chapter, i, rules, times, duration) == [], i
        assert longest_static(shot_times(chapter, times, duration), duration)[0] <= rules.max_static_sec
        assert chapter.motion and chapter.motion.cues  # every opening shot has a beat of emphasis at its key phrase
        used = [chapter.motion.enter, chapter.motion.camera, *[s.transition for s in chapter.shots]]
        assert all(n is None or n in (*rules.enter, *rules.camera, *rules.transitions) for n in used)


def test_fallback_uses_only_what_the_formats_motion_rules_allow(profile):
    narrow = profile.model_copy(update={"motion": profile.motion.model_copy(update={
        "enter": ["fade"], "camera": ["none", "push"], "transitions": ["fade"], "emphasis": ["pulse"], "kinetic_text": False,
    })})
    spec = fallback_spec(make_variant(), narrow)
    for chapter in spec.chapters:
        assert chapter.motion.enter == "fade" and chapter.motion.camera == "push"
        assert all(s.transition == "fade" and s.scene.layout != "kineticText" for s in chapter.shots)
        assert {c.effect for c in chapter.motion.cues} <= {"pulse"}


def test_a_shot_cut_at_a_clause_never_leaves_a_dangling_comma_on_the_card(profile):
    spec = fallback_spec(make_variant(), profile)
    for chapter in spec.chapters:
        for scene in (chapter.scene, *[s.scene for s in chapter.shots]):
            texts = [v for v in scene.wire().values() if isinstance(v, str)]
            assert not any(t.rstrip().endswith((",", ";", ":", "—")) for t in texts), scene.wire()
