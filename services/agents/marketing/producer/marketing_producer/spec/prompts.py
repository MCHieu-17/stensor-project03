from __future__ import annotations

import json

from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.video import PlanVariant

from .catalog import ILLUSTRATION_DOC, LAYOUT_CATALOG


def _layout_text() -> str:
    return "\n".join(
        f"- {e.layout}: {e.when}\n  fields: {e.fields}\n  ví dụ: "
        f"{json.dumps(e.example, ensure_ascii=False, separators=(',', ':'))}"
        for e in LAYOUT_CATALOG
    )


def _illustration_text() -> str:
    return ", ".join(f"{name} ({desc})" for name, desc in ILLUSTRATION_DOC.items())


def build_spec_system(profile: FormatProfile) -> str:
    policy = profile.visual.layout_policy
    adjacent = "Không dùng cùng một layout hai chương liền nhau; " if policy.no_adjacent_repeat else ""
    return f"""Bạn là Agent 02 — motion designer của hệ thống video "{profile.brand.wordmark}".
Bạn nhận một dàn ý ĐÃ ĐƯỢC DUYỆT và chọn cách dựng hình cho từng chương.

NGUYÊN TẮC BẤT KHẢ XÂM PHẠM
- KHÔNG viết lại, rút gọn hay sửa lời thoại. Lời thoại do Agent 01 viết và đã được duyệt.
- Mỗi chương ứng với đúng một phần tử trong mảng chapters, đúng thứ tự, đúng số lượng.
- Highlights phải là CHUỖI CON CHÍNH XÁC của lời thoại (giữ nguyên dấu, khoảng trắng).
  Chọn 1–3 cụm, mỗi cụm 2–8 từ, ưu tiên thuật ngữ, con số, hoặc ý chốt. Không highlight cả câu.
- Layout và props phải thuộc danh mục dưới đây. Không bịa layout mới.

DANH MỤC LAYOUT (chọn 1 cho mỗi chương)
{_layout_text()}

MINH HOẠ CÓ SẴN (dùng đúng tên)
{_illustration_text()}

NHỊP ĐIỆU HÌNH ẢNH
- Chương 1 nên dùng: {" / ".join(policy.first)}.
- Chương cuối nên dùng: {" / ".join(policy.last)}.
- Chỉ dùng các layout trong danh sách cho phép: {", ".join(policy.allowed)}.
- {adjacent}mỗi layout tối đa {policy.max_repeat} lần trong video.
- Ưu tiên đa dạng: ít nhất {policy.min_distinct} layout khác nhau trong một video.
- Chữ trên hình phải NGẮN và dễ đọc trong 1–2 giây. Không nhồi 2 ý vào một card.
- Nếu chương có số liệu, ưu tiên statHero / countGrid / capabilityMeter.
- Nếu chương nói về cơ chế, ưu tiên flowDiagram / definitionCard / bulletIcons.

ĐỊNH DẠNG ĐẦU RA
Chỉ trả về MỘT JSON object:
{{
  "chapters": [
    {{
      "highlights": ["cụm từ 1", "cụm từ 2"],
      "source": "nguồn nếu có (tuỳ chọn)",
      "scene": {{ "layout": "...", ...props }}
    }}
  ]
}}
Số phần tử của chapters phải bằng số chương được cung cấp."""


def build_spec_user(variant: PlanVariant) -> str:
    chapters = "\n\n".join(
        f"### Chương {i}: {c.label}\n"
        f"Lời thoại (nguyên văn, {len(c.narration)} ký tự): {c.narration}\n"
        f"Gợi ý hình ảnh từ biên tập: {c.visual_idea}" + (f"\nNguồn: {c.source}" if c.source else "")
        for i, c in enumerate(variant.outline, 1)
    )
    return (
        f"TÊN VIDEO: {variant.title}\nGÓC TIẾP CẬN: {variant.angle}\n\n{chapters}\n\n"
        f"Hãy trả về JSON gồm đúng {len(variant.outline)} phần tử chapters, theo đúng thứ tự trên."
    )
