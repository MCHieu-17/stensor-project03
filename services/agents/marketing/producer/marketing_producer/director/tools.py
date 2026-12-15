"""The director's tools. Every one returns a short, actionable result: the model reads it next step."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from stensor_agent_kit import Tool, ToolResult
from stensor_contracts.marketing.format import profile_chapter_chars_cap
from stensor_contracts.marketing.video import ChapterSpec, Scene

from ..spec.catalog import ILLUSTRATION_DOC, LAYOUT_CATALOG
from ..spec.lint import lint_layout_policy, lint_spec
from .fallback import default_highlights
from .session import Session

_SCENE = TypeAdapter(Scene)


class NoArgs(BaseModel):
    pass


class LayoutArgs(BaseModel):
    layout: str


class SetSceneArgs(BaseModel):
    chapter: int = Field(description="số chương, từ 1")
    scene: dict[str, Any]
    highlights: list[str] | None = None


class HighlightArgs(BaseModel):
    chapter: int
    phrases: list[str]


class AudioArgs(BaseModel):
    bgm_mood: str | None = None
    sfx_chapters: list[int] | None = None


class PreviewArgs(BaseModel):
    chapter: int


def _issues(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, e['loc'][1:] or e['loc']))}: {e['msg']}" for e in exc.errors()[:6])


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _chapter_errors(session: Session, i: int, chapter: ChapterSpec) -> list[str]:
    """Problems that belong to chapter ``i`` alone (the layout rhythm is judged across chapters)."""
    chapters = list(session.spec().chapters)
    chapters[i - 1] = chapter
    spec = session.spec().model_copy(update={"chapters": chapters})
    prefix = f"Chương {i}"
    return [e for e in lint_spec(spec, session.variant.outline, profile_chapter_chars_cap(session.profile)) if e.startswith(prefix)]


def build_tools(session: Session) -> list[Tool]:
    policy = session.profile.visual.layout_policy
    rules = session.profile.audio

    def in_range(i: int) -> ToolResult | None:
        if not 1 <= i <= session.n:
            return ToolResult(False, f"Không có chương {i}; video có {session.n} chương (đánh số từ 1).")
        return None

    async def catalog(_: NoArgs) -> ToolResult:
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

    async def set_scene(a: SetSceneArgs) -> ToolResult:
        if (bad := in_range(a.chapter)) is not None:
            return bad
        try:
            scene = _SCENE.validate_python(a.scene)
        except ValidationError as exc:
            return ToolResult(False, f"Cảnh không hợp lệ: {_issues(exc)}. Gọi layout_doc để xem đúng trường.")
        except (TypeError, ValueError) as exc:
            return ToolResult(False, f"Cảnh không hợp lệ: {exc}. Cần trường 'layout'.")
        if scene.layout not in policy.allowed:
            return ToolResult(False, f"Layout {scene.layout} không được phép. Dùng một trong: {', '.join(policy.allowed)}.")
        old = session.chapter(a.chapter)
        highlights = a.highlights if a.highlights is not None else old.highlights
        candidate = old.model_copy(update={"scene": scene, "highlights": [h.strip() for h in highlights][:3]})
        errors = _chapter_errors(session, a.chapter, candidate)
        if errors and a.highlights is None:  # the old highlights may not fit: pick fresh ones from the text
            candidate = candidate.model_copy(update={"highlights": default_highlights(old.caption)})
            errors = _chapter_errors(session, a.chapter, candidate)
        if errors:
            return ToolResult(False, "Chưa áp dụng: " + " ".join(errors))
        session.replace(a.chapter, candidate)
        session.directed.add(a.chapter)
        layouts = [c.scene.layout for c in session.spec().chapters]
        notes = lint_layout_policy(layouts, policy)
        suffix = f" Lưu ý nhịp layout: {' '.join(notes)}" if notes and len(session.directed) == session.n else ""
        return ToolResult(True, f"Đã đặt chương {a.chapter}: {scene.layout}.{suffix}", note=f"ch{a.chapter}={scene.layout}")

    async def set_highlights(a: HighlightArgs) -> ToolResult:
        if (bad := in_range(a.chapter)) is not None:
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
        session.previews_used += 1
        found = await session.measure(a.chapter, force=True)
        if found is None:
            return ToolResult(True, "Renderer chưa đo được chữ tràn; tiếp tục theo ước lượng.")
        if not found:
            return ToolResult(True, f"Chương {a.chapter}: mọi chữ nằm trong khung.")
        return ToolResult(True, " ".join(o.sentence(a.chapter) for o in found))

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
        Tool("catalog", "danh sách layout được phép, mỗi layout một dòng", NoArgs, catalog, read_only=True),
        Tool("layout_doc", "trường và ví dụ của MỘT layout", LayoutArgs, layout_doc, read_only=True),
        Tool("assets", "minh hoạ có sẵn, nhạc nền và hiệu ứng dùng được", NoArgs, assets, read_only=True),
        Tool("set_scene", "đặt cảnh (layout + props) cho một chương; highlights tuỳ chọn", SetSceneArgs, set_scene),
        Tool("set_highlights", "đặt 1–3 cụm nhấn mạnh trong một câu của chương", HighlightArgs, set_highlights),
        Tool("set_audio", "chọn mood nhạc nền và các chương có hiệu ứng chuyển cảnh", AudioArgs, set_audio),
        Tool("preview", "đo chữ có tràn khung ở một chương bằng renderer thật", PreviewArgs, preview, max_calls=session.max_previews),
        Tool("check", "kiểm cả video: luật layout, highlight, số liệu, chữ tràn, chương còn nháp", NoArgs, check),
        Tool("finish", "kết thúc; chỉ được nhận khi check() sạch lỗi", NoArgs, finish),
    ]
