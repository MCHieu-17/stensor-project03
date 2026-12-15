"""What the director is told. The system prompt and the brief never change between steps (so the provider
can cache them); only the small state block does."""

from __future__ import annotations

import json

from stensor_contracts.marketing.cards import director_card, motion_doc
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.video import KIND_LAYOUTS, VISUAL_KIND_HELP, PlanVariant

from ..spec.catalog import LAYOUT_CATALOG, STAGING_DOC, STAGING_EXAMPLE
from ..voice.script import ChapterScript


def build_system(profile: FormatProfile) -> str:
    """Role + the few things no format can change + the format's own rules (compiled from the profile)."""
    return f"""Bạn là đạo diễn hình ảnh (Agent 02) của video "{profile.brand.wordmark}". Bạn nhận một dàn ý ĐÃ ĐƯỢC DUYỆT, giọng đọc ĐÃ THU XONG (có thời lượng thật từng câu) và dựng hình, chuyển động cho từng chương bằng công cụ.

BẤT BIẾN (hệ thống, không thể tắt)
- Không viết lại lời thoại. Bạn chỉ chọn layout, điền chữ trên card, dàn shot, chọn hiệu ứng, cụm nhấn mạnh, nhạc nền và hiệu ứng âm thanh.
- Số trên card phải là số có trong lời thoại của chương đó. Không bịa số.
- Cụm chép từ caption (highlight, cue, fromPhrase, atPhrase) phải giống hệt từng chữ; highlight phải nằm trọn trong MỘT câu.
- Chương hiện là "nháp" do máy dựng tạm: duyệt từng chương bằng công cụ ghi (đổi hoặc xác nhận lại) trước khi finish.
- Chưa chắc layout hay hiệu ứng cần trường nào thì tra (layout_doc, catalog) rồi ghi; đừng đoán.
- Cuối cùng gọi check(); sạch lỗi thì gọi finish().

{director_card(profile)}"""


def _chapter_block(i: int, variant: PlanVariant, profile: FormatProfile, script: ChapterScript, seconds: list[float]) -> str:
    outline = variant.outline[i]
    beat = next((b for b in profile.structure if b.key == outline.beat), None)
    lines = [f"### Chương {i + 1}: {outline.label}"]
    if beat:
        lines.append(f"Nhịp: {beat.label} — {beat.goal}")
    if outline.visual_kind:
        layouts = ", ".join(KIND_LAYOUTS[outline.visual_kind])
        lines.append(f"Kiểu hình planner chọn: {outline.visual_kind} ({VISUAL_KIND_HELP[outline.visual_kind]}) → layout hợp: {layouts}")
    lines.append(f"Ý hình ảnh từ planner: {outline.visual_idea}")
    if outline.source:
        lines.append(f"Nguồn: {outline.source}")
    for j, (sentence, sec) in enumerate(zip(script.sentences, seconds, strict=False), 1):
        lines.append(f"  câu {j} ({sec:.1f}s): {sentence.display}")
    return "\n".join(lines)


def suggested_layouts(variant: PlanVariant, profile: FormatProfile, extra: list[str] | None = None) -> list[str]:
    """Layouts worth documenting up front: the ones the planner's visual kinds point at, plus the draft's."""
    allowed = profile.visual.layout_policy.allowed
    wanted: list[str] = list(extra or [])
    for chapter in variant.outline:
        wanted += KIND_LAYOUTS.get(chapter.visual_kind or "", ())
    return [name for name in dict.fromkeys(wanted) if name in allowed]


def layout_docs_block(names: list[str]) -> str:
    """Fields of the likely layouts, in the static brief: the model does not have to look them up (and forget them)."""
    docs = {d.layout: d for d in LAYOUT_CATALOG}
    lines = [f"- {docs[n].layout}: {docs[n].when} | trường: {docs[n].fields}" for n in names if n in docs]
    if not lines:
        return ""
    return "TÀI LIỆU CÁC LAYOUT GỢI Ý (đã đủ để dùng, chỉ gọi layout_doc cho layout KHÁC danh sách này)\n" + "\n".join(lines)


def build_brief(
    variant: PlanVariant,
    profile: FormatProfile,
    script: list[ChapterScript],
    sentence_seconds: list[list[float]],
    feedback: str = "",
    max_previews: int = 4,
    layouts: list[str] | None = None,
    locked_to: set[int] | None = None,
) -> str:
    chapters = "\n\n".join(
        _chapter_block(i, variant, profile, script[i], sentence_seconds[i]) for i in range(len(variant.outline))
    )
    total = sum(sum(s) for s in sentence_seconds)
    text = (
        f"BRIEF\nTên video: {variant.title}\nGóc tiếp cận: {variant.angle}\nHook: {variant.hook}\n"
        f"Tổng thời lượng lời đọc: {total:.0f}s ({len(variant.outline)} chương)\n\n{chapters}"
    )
    if layouts:
        text += "\n\n" + layout_docs_block(layouts)
    text += "\n\n" + motion_doc(profile) + "\n\n" + STAGING_DOC + "\nví dụ set_shots: " + json.dumps(STAGING_EXAMPLE, ensure_ascii=False, separators=(",", ":"))
    if feedback.strip():
        scope = (
            f" Chỉ chương {', '.join(map(str, sorted(locked_to)))} được sửa; các chương khác bị khoá."
            if locked_to
            else " Giữ nguyên những chương góp ý không nhắc tới."
        )
        text += "\n\nGÓP Ý CỦA NGƯỜI DUYỆT (chỉ sửa hình ảnh theo góp ý; trạng thái hiện tại là bản đã duyệt trước đó)." + scope + "\n" + feedback.strip()
    text += f"\n\n(preview tối đa {max_previews} lần cho cả video.)"
    return text
