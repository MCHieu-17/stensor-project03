"""Rule cards: a FormatProfile compiled into the text each agent needs, and nothing else.

A card is deterministic (same profile → same text, stable order), so it can sit at the start of a
system prompt and be served from the provider's prompt cache. Rules live ONLY in the profile:
prompts no longer repeat them by hand, and the format editor changes behaviour by changing data.

Invariants (a cut sentence must never reach the TTS, no markup in spoken text) are written once
here and cannot be switched off by a profile.
"""

from __future__ import annotations

from .format import FormatProfile, soft_words_max

# Profile rules that merely restate an invariant are not printed a second time.
_INVARIANT_MARKERS = ("câu hoàn chỉnh", "ba chấm", "markdown", "emoji", "bullet", "bằng chữ")

INVARIANTS = """BẤT BIẾN (hệ thống, không thể tắt)
- Mỗi chương là câu hoàn chỉnh, kết thúc bằng dấu chấm, chấm hỏi hoặc chấm than.
  Tuyệt đối không dùng dấu ba chấm (...) hoặc (…), không bỏ lửng câu, không viết dở ý.
  Nếu một ý quá dài, chuyển phần còn lại sang chương sau thay vì cắt câu.
- Không markdown, không emoji, không ký hiệu bullet trong lời thoại."""


def _own_rules(profile: FormatProfile) -> list[str]:
    return [
        r for r in profile.language.rules if not any(m in r.lower() for m in _INVARIANT_MARKERS)
    ]


def planner_card(profile: FormatProfile) -> str:
    """Everything Agent 01 (the writer) must obey, in one block."""
    L = profile.limits
    beats = "\n".join(f"{i}. {b.label} — {b.goal}" for i, b in enumerate(profile.structure, 1))
    rules = "".join(f"\n- {r}" for r in _own_rules(profile))
    own_banned = [b for b in profile.language.banned if not any(m in b.lower() for m in _INVARIANT_MARKERS)]
    banned = f"\n- Không dùng: {', '.join(own_banned)}." if own_banned else ""
    numbers = (
        '\n- Viết số bằng chữ tiếng Việt khi nằm trong lời thoại (ví dụ: "năm mươi ba giờ", '
        '"năm hai nghìn không trăm mười tám"), vì lời thoại được đọc bằng TTS và hiển thị nguyên văn.'
        if profile.language.numbers_as_words
        else "\n- Số liệu có thể viết bằng chữ số; hệ thống sẽ tự chuẩn hoá khi đọc."
    )
    target = round((L.narration_words_min + L.narration_words_max) / 2 + 1e-9)
    return f"""KÊNH & ĐỊNH DẠNG
- Kênh công nghệ "{profile.brand.wordmark}", video dọc 9:16 (1080x1920, 30fps), ĐÚNG {L.chapters} chương, dưới {L.duration_sec_max} giây.
- Người xem là người Việt quan tâm AI/công nghệ nhưng không nhất thiết là dân kỹ thuật.
- Giọng đọc tiếng Việt, tốc độ ~{profile.timing.target_wpm} từ/phút. Mỗi chương là MỘT câu chuyện nhỏ.

NGÂN SÁCH NỘI DUNG (bắt buộc, đếm trước khi trả lời)
- Mỗi chương {L.narration_words_min}–{L.narration_words_max} từ, đích {target} từ. Chương cuối tối thiểu {L.last_chapter_words_min} từ.
  (Hệ thống chấp nhận tới {soft_words_max(L)} từ nếu vẫn vừa khung chữ, nhưng hãy nhắm đúng đích.)
- Đếm từ theo khoảng trắng: mỗi cụm cách nhau bởi dấu cách là 1 từ, kể cả thuật ngữ tiếng Anh.
- Mỗi chương tối đa {L.caption_chars_max} ký tự, đích 170–215 ký tự.
  {L.narration_words_max} từ tiếng Việt thường rơi vào khoảng {round(L.narration_words_max * 5.6)} ký tự, nên đừng viết quá 2–3 câu ngắn.
- Tổng {L.chapters} chương: {L.narration_words_total_min}–{L.narration_words_total_max} từ (giới hạn cứng, vì quyết định độ dài video).
  Nếu một chương bị ngắn, hãy thêm một mệnh đề giải thích ngắn; đừng kéo dài chương khác quá {L.narration_words_max} từ.
- Caption đăng bài: MỖI nền tảng một caption 25–40 từ (tối đa {L.post_caption_words_max}), 1–2 câu, không chứa hashtag trong caption.
- Hook: ≤{L.hook_chars_max} ký tự. Angle: ≤{L.angle_chars_max} ký tự. Title: ≤{L.title_chars_max} ký tự.
- Hashtags: mỗi nền tảng 3–6 cái, mỗi cái ≤30 ký tự, không dấu cách.
- whyItWorks: 1–2 câu, ≤{L.why_it_works_chars_max} ký tự.
- estDurationSec: đặt khoảng 100; hệ thống sẽ tính lại từ tổng số từ.

CẤU TRÚC {L.chapters} NHỊP (mỗi nhịp là một chương)
{beats}

NGÔN NGỮ
- {profile.language.tone}
- Giữ nguyên thuật ngữ tiếng Anh phổ biến (world model, robot, GPU, open source, prompt...). Không dịch máy móc, không phiên âm.{numbers}
- Không bịa số liệu. Nếu không chắc, dùng phát biểu định tính hoặc nêu nguồn ở trường "source".
- Nếu có nguồn, ghi tên ngắn gọn ≤{L.source_chars_max} ký tự (ví dụ "The Verge", "NVIDIA blog"), không dán URL dài.
  Tối đa {profile.source_policy.max_credited_chapters} chương ghi nguồn.{rules}{banned}

{INVARIANTS}

VÍ DỤ ĐỘ DÀI ĐÚNG (30 từ, ~145 ký tự)
"World model là bản đồ thu nhỏ của thế giới. Nó học từ video để đoán điều gì xảy ra tiếp theo, như bạn đoán quả bóng rơi ở đâu."

PHONG CÁCH HÌNH ẢNH (để bạn hình dung khi viết)
{profile.visual.brief}
"""


def director_card(profile: FormatProfile) -> str:
    """Everything Agent 02 (the motion designer) needs: visual rhythm, brief, beat goals."""
    policy = profile.visual.layout_policy
    adjacent = "- Không dùng cùng một layout hai chương liền nhau.\n" if policy.no_adjacent_repeat else ""
    beats = "\n".join(
        f"{i}. {b.label} — {b.goal} (layout hợp: {', '.join(b.preferred_layouts)})"
        for i, b in enumerate(profile.structure, 1)
    )
    palette = ", ".join(
        f"{k}={v}" for k, v in profile.palette.model_dump(by_alias=True).items() if v.startswith("#")
    )
    return f"""PHONG CÁCH HÌNH ẢNH CỦA FORMAT "{profile.brand.wordmark}"
{profile.visual.brief}
Bảng màu có sẵn (renderer tự áp, chỉ để bạn hình dung): {palette}.

NHỊP HÌNH ẢNH (luật cứng, hệ thống sẽ kiểm tra)
- Chương 1 phải dùng một trong: {", ".join(policy.first)}.
- Chương cuối phải dùng một trong: {", ".join(policy.last)}.
- Chỉ dùng các layout trong danh sách cho phép: {", ".join(policy.allowed)}.
{adjacent}- Mỗi layout tối đa {policy.max_repeat} lần trong video.
- Ít nhất {policy.min_distinct} layout khác nhau trong một video.

MỤC TIÊU TỪNG NHỊP (chương i ứng với nhịp i)
{beats}
"""
