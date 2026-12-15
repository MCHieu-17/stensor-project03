"""What the director is told. The system prompt and the brief never change between steps (so the provider
can cache them); only the small state block does."""

from __future__ import annotations

from stensor_contracts.marketing.cards import director_card
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.video import KIND_LAYOUTS, VISUAL_KIND_HELP, PlanVariant

from ..spec.catalog import LAYOUT_CATALOG
from ..voice.script import ChapterScript


def build_system(profile: FormatProfile) -> str:
    return f"""Bạn là đạo diễn hình ảnh (Agent 02) của video "{profile.brand.wordmark}". Bạn nhận một dàn ý ĐÃ ĐƯỢC DUYỆT, giọng đọc ĐÃ THU XONG (có thời lượng thật từng câu) và dựng hình cho từng chương bằng công cụ.

NGUYÊN TẮC
- Không viết lại lời thoại. Chỉ chọn layout, điền chữ trên card, chọn cụm nhấn mạnh, nhạc nền và hiệu ứng.
- Mỗi chương một cảnh. Chương hiện là "nháp" do máy dựng tạm: bạn phải duyệt từng chương bằng set_scene (đổi hoặc xác nhận lại cùng cảnh) trước khi finish.
- Chữ trên card ngắn, đọc được trong 1–2 giây, KHÔNG chép nguyên câu thoại. Mỗi card một ý.
- Số trên card (statHero, countGrid, capabilityMeter, timeline) phải là số có trong lời thoại của chương đó. Không bịa số.
- Chọn layout theo "kiểu hình" planner đã gợi ý (xem BRIEF); chỉ đổi khi layout khác diễn đạt ý rõ hơn.
- Chưa chắc layout cần trường nào thì gọi layout_doc(layout) trước khi set_scene; đừng đoán trường.
- Highlight: 1–3 cụm 2–8 từ, chép đúng từng chữ, nằm trọn trong MỘT câu (phụ đề hiện từng câu).
- Nhạc nền: nhẹ, không lấn lời. SFX: chỉ ở những chỗ chuyển chương thật sự cần nhấn.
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
    if feedback.strip():
        text += (
            "\n\nGÓP Ý CỦA NGƯỜI DUYỆT (chỉ sửa hình ảnh theo góp ý, giữ nguyên các chương không liên quan; "
            "trạng thái hiện tại là bản đã duyệt trước đó):\n" + feedback.strip()
        )
    text += f"\n\n(preview tối đa {max_previews} lần cho cả video.)"
    return text
