"""The director's tools. Every one returns a short, actionable result: the model reads it next step."""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from stensor_agent_kit import Tool, ToolResult
from stensor_contracts.marketing.cards import motion_doc
from stensor_contracts.marketing.format import profile_chapter_chars_cap
from stensor_contracts.marketing.video import ChapterSpec, Scene, Shot, ShotMotion

from ..spec.catalog import ILLUSTRATION_DOC, LAYOUT_CATALOG, STAGING_DOC, STAGING_EXAMPLE
from ..spec.lint import lint_layout_policy, lint_spec
from ..spec.motion import scene_words, shot_times
from .fallback import default_highlights
from .session import Session

_SCENE = TypeAdapter(Scene)
PREVIEW_SCALE = 0.5  # half size: enough to judge a layout, a fraction of the tokens


class NoArgs(BaseModel):
    pass


class CatalogArgs(BaseModel):
    what: Literal["layouts", "motion"] = "layouts"


class LayoutArgs(BaseModel):
    layout: str


class SetSceneArgs(BaseModel):
    chapter: int = Field(description="số chương, từ 1")
    scene: dict[str, Any]
    highlights: list[str] | None = None
    shot: int = Field(default=1, description="1 = hình đầu của chương; 2 trở đi = các shot sau")


class SetShotsArgs(BaseModel):
    chapter: int
    shots: list[dict[str, Any]] = Field(description="các shot SAU shot đầu, theo thứ tự đọc; [] để bỏ hết")
    motion: dict[str, Any] | None = Field(default=None, description="chuyển động của shot đầu: enter, camera, cues")


class SetMotionArgs(BaseModel):
    chapter: int
    shot: int = Field(default=1, description="1 = hình đầu của chương")
    enter: str | None = None
    camera: str | None = None
    transition: str | None = None
    cues: list[dict[str, Any]] | None = Field(default=None, description="[{phrase, effect}]; [] để bỏ hết cue")


class TimelineArgs(BaseModel):
    chapter: int


class HighlightArgs(BaseModel):
    chapter: int
    phrases: list[str]


class AudioArgs(BaseModel):
    bgm_mood: str | None = None
    sfx_chapters: list[int] | None = None


class PreviewArgs(BaseModel):
    chapter: int
    shot: int = 1


def _issues(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, e['loc'][1:] or e['loc']))}: {e['msg']}" for e in exc.errors()[:6])


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _chapter_errors(session: Session, i: int, chapter: ChapterSpec) -> list[str]:
    """Problems that belong to chapter ``i`` alone (the layout rhythm is judged across chapters)."""
    chapters = list(session.spec().chapters)
    chapters[i - 1] = chapter
    spec = session.spec().model_copy(update={"chapters": chapters})
    mine = re.compile(rf"Chương {i}(?!\d)")
    return [e for e in lint_spec(spec, session.variant.outline, profile_chapter_chars_cap(session.profile)) if mine.match(e)]


def _rebuild(old: ChapterSpec, **changes: Any) -> ChapterSpec:
    """A chapter with some fields replaced, validated again (so shot order and sizes are checked)."""
    data = old.model_dump(by_alias=True, mode="json")
    data.update(changes)
    return ChapterSpec.model_validate(data)


def _dump(model: Any) -> Any:
    return model.model_dump(by_alias=True, mode="json", exclude_none=True) if model is not None else None


def build_tools(session: Session) -> list[Tool]:
    policy = session.profile.visual.layout_policy
    rules = session.profile.audio
    motion = session.profile.motion

    def refuse(i: int) -> ToolResult | None:
        if not 1 <= i <= session.n:
            return ToolResult(False, f"Không có chương {i}; video có {session.n} chương (đánh số từ 1).")
        if (locked := session.may_edit(i)) is not None:
            return ToolResult(False, locked)
        return None

    def in_range(i: int) -> ToolResult | None:
        if not 1 <= i <= session.n:
            return ToolResult(False, f"Không có chương {i}; video có {session.n} chương (đánh số từ 1).")
        return None

    def parse_scene(raw: dict[str, Any]) -> tuple[Scene | None, ToolResult | None]:
        try:
            scene = _SCENE.validate_python(raw)
        except ValidationError as exc:
            return None, ToolResult(False, f"Cảnh không hợp lệ: {_issues(exc)}. Gọi layout_doc để xem đúng trường.")
        except (TypeError, ValueError) as exc:
            return None, ToolResult(False, f"Cảnh không hợp lệ: {exc}. Cần trường 'layout'.")
        if scene.layout not in policy.allowed:
            return None, ToolResult(False, f"Layout {scene.layout} không được phép. Dùng một trong: {', '.join(policy.allowed)}.")
        if scene.layout == "canvas" and not motion.canvas:
            return None, ToolResult(False, "Luật format không cho dùng canvas.")
        if scene.layout == "kineticText" and not motion.kinetic_text:
            return None, ToolResult(False, "Luật format không cho dùng kineticText.")
        return scene, None

    def commit(i: int, candidate: ChapterSpec) -> ToolResult | None:
        """Apply a chapter that passes its own checks; None on success, else the refusal."""
        errors = _chapter_errors(session, i, candidate)
        if errors:
            return ToolResult(False, "Chưa áp dụng: " + " ".join(errors))
        session.replace(i, candidate)
        session.directed.add(i)
        return None

    def open_issues(i: int) -> str:
        """What is still wrong with the staging of chapter ``i``: reported, not blocking (it is built in steps)."""
        issues = session.motion_lint([i])
        return (" Còn: " + " ".join(issues)) if issues else f" Chuyển động ổn ({session.motion_summary(i)})."

    async def catalog(a: CatalogArgs) -> ToolResult:
        if a.what == "motion":
            session.notebook["motion"] = "hiệu ứng và cách dựng shot: xem BRIEF"
            return ToolResult(True, motion_doc(session.profile) + "\n\n" + STAGING_DOC + "\nví dụ: " + _json(STAGING_EXAMPLE))
        lines = [f"- {e.layout}: {e.when}" for e in LAYOUT_CATALOG if e.layout in policy.allowed]
        return ToolResult(True, "Layout được phép (gọi layout_doc để xem trường):\n" + "\n".join(lines))

    async def layout_doc(a: LayoutArgs) -> ToolResult:
        doc = next((e for e in LAYOUT_CATALOG if e.layout == a.layout), None)
        if doc is None:
            return ToolResult(False, f"Không có layout '{a.layout}'. Có: {', '.join(e.layout for e in LAYOUT_CATALOG)}.")
        session.notebook[doc.layout] = f"{doc.layout}: trường {doc.fields} | ví dụ {_json(doc.example)}"
        return ToolResult(True, f"{doc.layout}: {doc.when}\ntrường: {doc.fields}\nví dụ: {_json(doc.example)}\n(đã ghi vào SỔ TAY; từ giờ nó luôn nằm trong trạng thái)")

    async def assets(_: NoArgs) -> ToolResult:
        moods, kinds = session.library.moods(rules), session.library.sfx_kinds(rules)
        data = {
            "illustration": {k: v for k, v in ILLUSTRATION_DOC.items()},
            "bgm_mood_dùng_được": moods or "không có file nhạc nào có giấy phép rõ ràng",
            "sfx_dùng_được": kinds or "không có file hiệu ứng nào có giấy phép rõ ràng",
            "sfx_tối_đa": rules.sfx.max_per_video,
        }
        return ToolResult(True, data)

    async def timeline(a: TimelineArgs) -> ToolResult:
        if (bad := in_range(a.chapter)) is not None:
            return bad
        times, duration = session.timeline_of(a.chapter)
        shots = shot_times(session.chapter(a.chapter), times, duration)
        data = {
            "thời_lượng_giây": round(duration, 1),
            "câu": [{"số": i, "từ": round(t.start, 1), "đến": round(t.start + t.duration, 1), "chữ": t.text[:70]} for i, t in enumerate(times)],
            "shot": [
                {"số": t.index, "từ": round(t.start, 1), "đến": round(t.end, 1), "layout": t.scene.layout,
                 "chữ_trên_màn_hình": t.words, "lúc_có_chuyển_động": [round(e, 1) for e in t.events]}
                for t in shots
            ],  # fmt: skip
            "vấn_đề": session.motion_lint([a.chapter]) or "không",
        }
        return ToolResult(True, data)

    async def set_scene(a: SetSceneArgs) -> ToolResult:
        if (bad := refuse(a.chapter)) is not None:
            return bad
        old = session.chapter(a.chapter)
        if not 1 <= a.shot <= 1 + len(old.shots):
            return ToolResult(False, f"Chương {a.chapter} có {1 + len(old.shots)} shot; không có shot {a.shot}. Muốn thêm shot dùng set_shots.")
        scene, error = parse_scene(a.scene)
        if error is not None or scene is None:
            return error or ToolResult(False, "Cảnh không hợp lệ.")
        highlights = a.highlights if a.highlights is not None else old.highlights
        changes: dict[str, Any] = {"highlights": [h.strip() for h in highlights][:3]}
        if a.shot == 1:
            changes["scene"] = _dump(scene)
        else:
            later = [_dump(x) for x in old.shots]
            later[a.shot - 2]["scene"] = _dump(scene)
            changes["shots"] = later
        try:
            candidate = _rebuild(old, **changes)
        except ValidationError as exc:
            return ToolResult(False, f"Không áp dụng được: {_issues(exc)}")
        errors = _chapter_errors(session, a.chapter, candidate)
        if errors and a.highlights is None:  # the old highlights may not fit: pick fresh ones from the text
            candidate = candidate.model_copy(update={"highlights": default_highlights(old.caption)})
        if (refusal := commit(a.chapter, candidate)) is not None:
            return refusal
        layouts = [c.scene.layout for c in session.spec().chapters]
        notes = lint_layout_policy(layouts, policy)
        suffix = f" Lưu ý nhịp layout: {' '.join(notes)}" if notes and len(session.directed) == session.n else ""
        return ToolResult(
            True, f"Đã đặt chương {a.chapter} shot {a.shot}: {scene.layout} ({scene_words(scene)} chữ).{suffix}{open_issues(a.chapter)}",
            note=f"ch{a.chapter}s{a.shot}={scene.layout}",
        )  # fmt: skip

    async def set_shots(a: SetShotsArgs) -> ToolResult:
        if (bad := refuse(a.chapter)) is not None:
            return bad
        old = session.chapter(a.chapter)
        later: list[dict[str, Any]] = []
        for k, raw in enumerate(a.shots, 2):
            scene, error = parse_scene(raw.get("scene") or {}) if isinstance(raw, dict) else (None, ToolResult(False, "shot phải là object"))
            if error is not None or scene is None:
                return ToolResult(False, f"Shot {k}: {error.data if error else 'thiếu scene'}")
            later.append({**raw, "scene": _dump(scene)})
        changes: dict[str, Any] = {"shots": later}
        if a.motion is not None:
            changes["motion"] = a.motion
        try:
            candidate = _rebuild(old, **changes)
        except ValidationError as exc:
            return ToolResult(False, f"Shot không hợp lệ: {_issues(exc)}. Ví dụ đúng: {_json(STAGING_EXAMPLE)}")
        if (refusal := commit(a.chapter, candidate)) is not None:
            return refusal
        return ToolResult(True, f"Đã đặt chương {a.chapter}: {1 + len(later)} shot.{open_issues(a.chapter)}", note=f"ch{a.chapter}: {1 + len(later)} shot")

    async def set_motion(a: SetMotionArgs) -> ToolResult:
        if (bad := refuse(a.chapter)) is not None:
            return bad
        old = session.chapter(a.chapter)
        if not 1 <= a.shot <= 1 + len(old.shots):
            return ToolResult(False, f"Chương {a.chapter} có {1 + len(old.shots)} shot; không có shot {a.shot}.")
        patch = {k: v for k, v in (("enter", a.enter), ("camera", a.camera), ("transition", a.transition), ("cues", a.cues)) if v is not None}
        if not patch:
            return ToolResult(False, "Cần ít nhất một trong enter, camera, transition, cues.")
        try:
            if a.shot == 1:
                merged = {**(_dump(old.motion) or {}), **patch}
                candidate = _rebuild(old, motion=ShotMotion.model_validate(merged).model_dump(by_alias=True, mode="json", exclude_none=True))
            else:
                later = [_dump(x) for x in old.shots]
                later[a.shot - 2].update(patch)
                Shot.model_validate(later[a.shot - 2])
                candidate = _rebuild(old, shots=later)
        except ValidationError as exc:
            return ToolResult(False, f"Chuyển động không hợp lệ: {_issues(exc)}.")
        if (refusal := commit(a.chapter, candidate)) is not None:
            return refusal
        return ToolResult(True, f"Đã đặt chuyển động chương {a.chapter} shot {a.shot}.{open_issues(a.chapter)}", note=f"ch{a.chapter}s{a.shot} motion")

    async def set_highlights(a: HighlightArgs) -> ToolResult:
        if (bad := refuse(a.chapter)) is not None:
            return bad
        candidate = session.chapter(a.chapter).model_copy(update={"highlights": [p.strip() for p in a.phrases][:3]})
        errors = _chapter_errors(session, a.chapter, candidate)
        if errors:
            return ToolResult(False, "Chưa áp dụng: " + " ".join(errors))
        session.replace(a.chapter, candidate)
        return ToolResult(True, f"Đã đặt highlight chương {a.chapter}.")

    async def set_audio(a: AudioArgs) -> ToolResult:
        from stensor_contracts.marketing.video import AudioPlan

        moods, kinds = session.library.moods(rules), session.library.sfx_kinds(rules)
        if a.bgm_mood and a.bgm_mood.lower() not in [m.lower() for m in moods]:
            return ToolResult(False, f"Nhạc '{a.bgm_mood}' không dùng được. Có: {', '.join(moods) or 'không có file nào'}.")
        if a.sfx_chapters:
            if not kinds:
                return ToolResult(False, "Không có file hiệu ứng nào có giấy phép rõ ràng; bỏ sfx_chapters.")
            wrong = [c for c in a.sfx_chapters if not 2 <= c <= session.n]
            if wrong:
                return ToolResult(False, f"sfx đặt ở CHUYỂN VÀO chương 2…{session.n}; sai: {wrong}.")
            if len(set(a.sfx_chapters)) > rules.sfx.max_per_video:
                return ToolResult(False, f"Tối đa {rules.sfx.max_per_video} hiệu ứng mỗi video.")
        session.set_audio_plan(AudioPlan(bgm_mood=a.bgm_mood, sfx_chapters=sorted(set(a.sfx_chapters)) if a.sfx_chapters is not None else None))
        return ToolResult(True, "Đã lưu kế hoạch âm thanh.")

    async def preview(a: PreviewArgs) -> ToolResult:
        if (bad := in_range(a.chapter)) is not None:
            return bad
        chapter = session.chapter(a.chapter)
        if not 1 <= a.shot <= 1 + len(chapter.shots):
            return ToolResult(False, f"Chương {a.chapter} có {1 + len(chapter.shots)} shot; không có shot {a.shot}.")
        session.previews_used += 1
        frames = session._frames(session._props(), a.chapter)
        found, image = await session.still(a.chapter, frames[min(a.shot, len(frames)) - 1], scale=PREVIEW_SCALE)
        if found is None:
            return ToolResult(True, "Renderer chưa đo được chữ tràn; tiếp tục theo ước lượng.", image=image)
        where = f"Chương {a.chapter} shot {a.shot}"
        text = " ".join(o.sentence(a.chapter) for o in found) if found else f"{where}: mọi chữ nằm trong khung."
        return ToolResult(True, text + (" (ảnh khung hình đính kèm: hãy nhìn bố cục, chữ, khoảng trống.)" if image else ""), image=image)

    async def check(_: NoArgs) -> ToolResult:
        errors = await session.check()
        if errors:
            return ToolResult(False, {"errors": errors}, note=f"{len(errors)} lỗi")
        return ToolResult(True, "Không còn lỗi. Gọi finish().", note="sạch")

    async def finish(_: NoArgs) -> ToolResult:
        if session.last_check is None or session.last_check[0] != session.version:
            await session.check()
        errors = session.last_check[1] if session.last_check else ["chưa kiểm tra"]
        if errors:
            return ToolResult(False, {"chưa kết thúc được": errors})
        return ToolResult(True, "Đã nhận spec.", done=True)

    return [
        Tool("catalog", "danh sách layout được phép (what=layouts) hoặc hiệu ứng + cách dựng shot (what=motion)", CatalogArgs, catalog, read_only=True),
        Tool("layout_doc", "trường và ví dụ của MỘT layout", LayoutArgs, layout_doc, read_only=True),
        Tool("assets", "minh hoạ có sẵn, nhạc nền và hiệu ứng dùng được", NoArgs, assets, read_only=True),
        Tool("timeline", "thời điểm từng câu, từng shot, đoạn còn đứng yên của MỘT chương (dùng trước khi đặt shot)", TimelineArgs, timeline, read_only=True),
        Tool("set_scene", "đặt cảnh (layout + props) cho shot đầu hoặc shot thứ N của một chương; highlights tuỳ chọn", SetSceneArgs, set_scene),
        Tool("set_shots", "đặt các shot SAU shot đầu của một chương (mỗi shot: fromSentence|fromPhrase, scene, enter, camera, transition, cues) và motion của shot đầu", SetShotsArgs, set_shots),
        Tool("set_motion", "sửa enter/camera/transition/cues của MỘT shot mà không đụng tới cảnh", SetMotionArgs, set_motion),
        Tool("set_highlights", "đặt 1–3 cụm nhấn mạnh trong một câu của chương", HighlightArgs, set_highlights),
        Tool("set_audio", "chọn mood nhạc nền và các chương có hiệu ứng chuyển cảnh", AudioArgs, set_audio),
        Tool("preview", "xem khung hình thật của một shot (ảnh) và đo chữ tràn", PreviewArgs, preview, max_calls=session.max_previews),
        Tool("check", "kiểm cả video: luật layout, highlight, số liệu, chuyển động, chữ tràn, chương còn nháp", NoArgs, check),
        Tool("finish", "kết thúc; chỉ được nhận khi check() sạch lỗi", NoArgs, finish),
    ]
