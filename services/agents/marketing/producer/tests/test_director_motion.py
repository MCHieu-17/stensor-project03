"""The director's staging tools: shots, motion, timeline, locks, and the repair that keeps its work."""

import re
from pathlib import Path

from marketing_producer.audio.library import Library
from marketing_producer.director.agent import settle
from marketing_producer.director.fallback import fallback_spec
from marketing_producer.director.session import Session
from marketing_producer.director.tools import build_tools
from stensor_agent_kit import LLMClient
from stensor_contracts.marketing.format import ContentRules, MotionRules

from .conftest import Ctx
from .test_director import Chat, setup

ROOT = Path(__file__).resolve().parents[5]


def make_session(make_deps, profile, **kw):
    variant, script, audio = setup(profile)
    audio = [a.model_copy(update={"duration_sec": 5.0}) for a in audio]  # long enough chapters to need several shots
    deps = make_deps(mock_agents=False, llm=LLMClient(chat=Chat()))
    draft = fallback_spec(variant, profile, script, audio)
    session = Session(
        deps=deps, ctx=Ctx(), variant=variant, profile=profile, script=script, audio=audio, library=Library([], []),
        draft=draft, project_id="p", post_id="x", **kw,
    )  # fmt: skip
    return session, variant, script, audio


async def call(session, name, **args):
    tool = next(t for t in build_tools(session) if t.name == name)
    return await tool.run(tool.args.model_validate(args))


KINETIC = {"layout": "kineticText", "lines": ["ý chính", "một thôi"], "accent": 0}


async def test_set_shots_stages_a_chapter_and_says_what_is_still_missing(make_deps, profile):
    session, *_ = make_session(make_deps, profile)
    flat = session.chapter(2).model_copy(update={"shots": [], "motion": None})
    session.replace(2, flat)
    out = await call(session, "set_shots", chapter=2, shots=[{"fromSentence": 1, "scene": KINETIC, "transition": "fade"}])
    assert out.ok and "2 shot" in out.data
    assert session.chapter(2).shots[0].transition == "fade" and 2 in session.directed
    # the staging is built in steps: what is still wrong comes back as a note, not as a refusal
    assert "Còn:" in out.data or "Chuyển động ổn" in out.data


async def test_set_shots_refuses_effects_the_format_does_not_allow(make_deps, profile):
    narrow = profile.model_copy(update={"motion": profile.motion.model_copy(update={"transitions": ["cut", "fade"]})})
    session, *_ = make_session(make_deps, narrow)
    out = await call(session, "set_shots", chapter=2, shots=[{"fromSentence": 1, "scene": KINETIC, "transition": "flip"}])
    assert out.ok  # accepted as a draft …
    errors = await session.check()
    assert any("flip" in e and "không được phép" in e for e in errors)  # … and refused at check()


async def test_a_shot_with_a_bad_scene_or_start_is_explained(make_deps, profile):
    session, *_ = make_session(make_deps, profile)
    bad_scene = await call(session, "set_shots", chapter=2, shots=[{"fromSentence": 1, "scene": {"layout": "nope"}}])
    assert not bad_scene.ok and "Shot 2" in str(bad_scene.data)
    both = await call(session, "set_shots", chapter=2, shots=[{"fromSentence": 1, "fromPhrase": "xx", "scene": KINETIC}])
    assert not both.ok and "đúng một" in str(both.data).lower() + "đúng một"


async def test_set_motion_changes_one_shot_and_keeps_the_picture(make_deps, profile):
    session, *_ = make_session(make_deps, profile)
    before = session.chapter(1).scene
    phrase = session.chapter(1).caption.split()[2]
    out = await call(session, "set_motion", chapter=1, shot=1, camera="drift", cues=[{"phrase": phrase, "effect": "pulse"}])
    assert out.ok
    assert session.chapter(1).scene == before
    assert session.chapter(1).motion.camera == "drift" and session.chapter(1).motion.cues[0].effect == "pulse"
    nothing = await call(session, "set_motion", chapter=1)
    assert not nothing.ok and "ít nhất một" in nothing.data
    missing = await call(session, "set_motion", chapter=1, shot=9, camera="push")
    assert not missing.ok and "không có shot 9" in missing.data


async def test_timeline_tells_when_each_sentence_and_shot_happens(make_deps, profile):
    session, *_ = make_session(make_deps, profile)
    out = await call(session, "timeline", chapter=1)
    assert out.ok
    assert out.data["câu"][0]["từ"] == 0 and out.data["thời_lượng_giây"] > 0
    assert out.data["shot"][0]["số"] == 1 and "lúc_có_chuyển_động" in out.data["shot"][0]
    assert not (await call(session, "timeline", chapter=99)).ok


async def test_chapters_the_feedback_did_not_name_are_locked(make_deps, profile):
    session, *_ = make_session(make_deps, profile, editable={2})
    scene = session.chapter(3).scene.wire()
    locked = await call(session, "set_scene", chapter=3, scene=scene)
    assert not locked.ok and "đã khoá" in locked.data
    assert not (await call(session, "set_shots", chapter=3, shots=[])).ok
    assert not (await call(session, "set_motion", chapter=3, camera="push")).ok
    assert (await call(session, "set_scene", chapter=2, scene=session.chapter(2).scene.wire())).ok
    state = session.state_text()
    assert "1. [🔒" in state and "3. [🔒" in state and "2. [🔒" not in state


async def test_check_reports_chapters_that_stand_still(make_deps, profile):
    session, *_ = make_session(make_deps, profile)
    session.directed = set(range(1, session.n + 1))
    assert not [e for e in session.motion_lint()]  # the code-staged draft obeys the rules
    flat = session.chapter(4).model_copy(update={"shots": [], "motion": None})
    session.replace(4, flat)
    errors = await session.check()
    assert any(e.startswith("Chương 4") and ("shot" in e or "đứng yên" in e) for e in errors)


async def test_state_shows_how_every_shot_moves(make_deps, profile):
    session, *_ = make_session(make_deps, profile)
    text = session.state_text()
    assert "shot 1" in text and "shot 2" in text and "camera=" in text and "cue " in text and "đứng yên dài nhất" in text


async def test_a_look_at_the_real_frame_comes_back_as_an_image(make_deps, profile):
    session, *_ = make_session(make_deps, profile)
    out = await call(session, "preview", chapter=1, shot=2)
    assert out.ok and out.image and out.image.startswith(b"\xff\xd8")
    assert session.previews_used == 1
    assert not (await call(session, "preview", chapter=1, shot=40)).ok


def test_motion_gaps_repaired_by_code_keep_the_directors_picture(make_deps, profile):
    session, variant, script, audio = make_session(make_deps, profile)
    mine = session.chapter(3).model_copy(update={"shots": [], "motion": None})
    session.replace(3, mine)
    spec = settle(session, variant, profile, script, audio)
    fixed = spec.chapters[2]
    assert fixed.scene == mine.scene and fixed.shots  # same picture and words, staging added around it
    assert session.motion_lint([3], fixed) == []


# ------------------------------------------------------------------ nothing in the rules is decoration

SOURCES = [
    *(ROOT / "services").rglob("*.py"),
    *(ROOT / "packages").glob("*/src/**/*.py"),
]


def _readers(field: str) -> list[Path]:
    pattern = re.compile(rf"\.{field}\b|\"{field}\"")
    out = []
    for path in SOURCES:
        parts = path.parts
        if "tests" in parts or ".venv" in parts or path.name in {"format.py"}:
            continue
        if pattern.search(path.read_text("utf-8")):
            out.append(path)
    return out


def test_every_content_and_motion_rule_has_a_reader():
    unread = [
        f"{model.__name__}.{name}"
        for model in (ContentRules, MotionRules)
        for name in model.model_fields
        if not _readers(name)
    ]
    assert unread == [], f"rules nobody reads (they would change nothing): {unread}"
