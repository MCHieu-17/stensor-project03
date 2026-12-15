"""What the director is told. The system prompt and the brief never change between steps (so the provider
can cache them); only the small state block does."""

from __future__ import annotations

from stensor_contracts.marketing.cards import director_card
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.video import KIND_LAYOUTS, VISUAL_KIND_HELP, PlanVariant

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
    beat = profile.structure[i] if i < len(profile.structure) else None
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


def build_brief(
    variant: PlanVariant,
    profile: FormatProfile,
    script: list[ChapterScript],
    sentence_seconds: list[list[float]],
    feedback: str = "",
    max_previews: int = 4,
) -> str:
    chapters = "\n\n".join(
        _chapter_block(i, variant, profile, script[i], sentence_seconds[i]) for i in range(len(variant.outline))
    )
    total = sum(sum(s) for s in sentence_seconds)
    text = (
        f"BRIEF\nTên video: {variant.title}\nGóc tiếp cận: {variant.angle}\nHook: {variant.hook}\n"
        f"Tổng thời lượng lời đọc: {total:.0f}s ({len(variant.outline)} chương)\n\n{chapters}"
    )
    if feedback.strip():
        text += (
            "\n\nGÓP Ý CỦA NGƯỜI DUYỆT (chỉ sửa hình ảnh theo góp ý, giữ nguyên các chương không liên quan; "
            "trạng thái hiện tại là bản đã duyệt trước đó):\n" + feedback.strip()
        )
    text += f"\n\n(preview tối đa {max_previews} lần cho cả video.)"
    return text
