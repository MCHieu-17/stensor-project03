"""Rule cards: a FormatProfile compiled into the text each agent needs, and nothing else.

A card is deterministic (same profile → same text, stable order), so it can sit at the start of a
system prompt and be served from the provider's prompt cache. Rules live ONLY in the profile:
prompts no longer repeat them by hand, and the format editor changes behaviour by changing data.

Invariants (a cut sentence must never reach the TTS, no markup in spoken text) are written once
here and cannot be switched off by a profile.
"""

from __future__ import annotations

from .format import FormatProfile
from .motion import (
    CAMERA_HELP,
    ELEMENT_ENTERS,
    EMPHASIS_HELP,
    ENTER_HELP,
    SCENE_CUES,
    SCENE_ENTERS,
    TRANSITION_HELP,
)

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


def _beat_tag(b) -> str:
    where = {"open": "hay ở đầu", "middle": "hay ở giữa", "close": "hay ở cuối"}.get(b.position, "")
    return ", ".join(x for x in (where, "BẮT BUỘC có" if b.required else "") if x)


def planner_card(profile: FormatProfile) -> str:
    """Everything Agent 01 (the writer) must obey, in one block. Built only from the profile."""
    L = profile.limits
    content = profile.content
    beats = "\n".join(
        f"- {b.key}: {b.label} — {b.goal}" + (f" ({_beat_tag(b)})" if _beat_tag(b) else "")
        for b in profile.structure
    )
    rules = "".join(f"\n- {r}" for r in _own_rules(profile))
    own_banned = [b for b in profile.language.banned if not any(m in b.lower() for m in _INVARIANT_MARKERS)]
    banned = f"\n- Không dùng: {', '.join(own_banned)}." if own_banned else ""
    numbers = (
        "\n- Viết số bằng chữ số (2018, 867, 30%), không viết bằng chữ: màn hình hiện đúng như bạn viết, "
        "còn giọng đọc được hệ thống chuẩn hoá thành lời."
        if profile.language.numbers_as_words
        else "\n- Số liệu viết bằng chữ số; giọng đọc đọc đúng chữ số."
    )
    figures = (
        f"\n- Cả video nêu tối đa {content.max_figures} con số, mỗi số phải có trong dữ liệu tham khảo."
        if content.max_figures is not None
        else ""
    )
    target = round((L.narration_words_min + L.narration_words_max) / 2 + 1e-9)
    example = (
        f'\n\nVÍ DỤ MỘT CHƯƠNG ĐÚNG ĐỘ DÀI\n"{content.example_narration}"' if content.example_narration else ""
    )
    return f"""KÊNH & ĐỊNH DẠNG
- Kênh "{profile.brand.wordmark}" về {content.channel_topic}; video dọc 9:16, dài {L.duration_sec_min}–{L.duration_sec_max} giây.
- Người xem: {content.audience}.
- Giọng đọc tiếng Việt, tốc độ ~{profile.timing.target_wpm} từ/phút ({profile.voice_style.pace}). Mỗi chương là MỘT câu chuyện nhỏ.
- Cách đọc: {profile.voice_style.delivery} Thuật ngữ tiếng Anh: {profile.voice_style.english_terms}

GIỚI HẠN CỨNG (hệ thống kiểm tra; vi phạm thì phương án bị trả về)
- Số chương do BẠN chọn theo ý tưởng, từ {L.chapters_min} đến {L.chapters_max}. Ý ít thì ít chương; đừng kéo dài cho đủ.
- Tổng toàn video {L.narration_words_total_min}–{L.narration_words_total_max} từ (quyết định độ dài video).
- Mỗi câu tối đa {L.sentence_words_max} từ và {L.sentence_chars_max} ký tự: phụ đề hiện từng câu (tối đa 2 dòng), câu dài hãy tách đôi.
- Một chương đọc không quá ~{L.chapter_sec_max} giây (~{round(L.chapter_sec_max * profile.timing.words_per_second)} từ).
- Hook ≤{L.hook_chars_max} ký tự, angle ≤{L.angle_chars_max}, title ≤{L.title_chars_max}, whyItWorks ≤{L.why_it_works_chars_max} (1–2 câu).
- estDurationSec: đặt khoảng giữa {L.duration_sec_min} và {L.duration_sec_max}; hệ thống tính lại từ tổng số từ.

GỢI Ý ĐỘ DÀI CHƯƠNG (mềm, lệch vẫn được)
- Mỗi chương thường {L.narration_words_min}–{L.narration_words_max} từ (đích {target}, khoảng {round(target * 5.6)} ký tự); chương cuối ≥{L.last_chapter_words_min} từ.
- Đếm từ theo khoảng trắng: mỗi cụm cách nhau bởi dấu cách là 1 từ, kể cả thuật ngữ tiếng Anh.
- Chương ngắn mà ý đã trọn thì để ngắn; đừng độn chữ.

CẤU TRÚC: THƯ VIỆN NHỊP (gợi ý, không phải khuôn)
Bạn được chọn nhịp nào hợp, sắp xếp lại, bỏ qua hoặc thêm nhịp riêng. Ghi khoá nhịp vào "beat" của chương (nhịp riêng thì đặt khoá ngắn).
{beats}

NGÔN NGỮ
- {profile.language.tone}
- Giữ nguyên thuật ngữ tiếng Anh phổ biến, không dịch máy móc, không phiên âm.{numbers}
- Không bịa số liệu. Nếu không chắc, dùng phát biểu định tính.{figures}
- Dòng nguồn nhỏ ở góc dưới luôn hiện; hệ thống tự suy ra từ dữ kiện đã dẫn (facts), bạn không viết nguồn.{rules}{banned}

{INVARIANTS}{example}

PHONG CÁCH HÌNH ẢNH (để bạn hình dung khi viết)
{profile.visual.brief}
"""


def motion_card(profile: FormatProfile) -> str:
    """The motion rules as text for the director (and the format editor)."""
    m = profile.motion
    return f"""CHUYỂN ĐỘNG (luật cứng, hệ thống sẽ kiểm tra)
- Không để quá {m.max_static_sec:g} giây liền không có gì xảy ra (cảnh mới, phần tử xuất hiện, nhấn mạnh). Camera trôi không tính.
- Đổi cảnh (shot) ít nhất mỗi {m.shot_every_sec:g} giây.
- Chữ trên màn hình mỗi cảnh tối đa {m.on_screen_words_max} từ (phụ đề không tính). Ưu tiên hình, số lớn, chữ động hơn câu dài.
- Hiệu ứng xuất hiện được dùng: {", ".join(m.enter)}.
- Nhấn mạnh được dùng: {", ".join(m.emphasis)}.
- Camera được dùng: {", ".join(m.camera)}.
- Chuyển cảnh được dùng: {", ".join(m.transitions)}.
- Chữ động (kineticText): {"được dùng" if m.kinetic_text else "KHÔNG dùng"}. Canvas tự do: {"được dùng" if m.canvas else "KHÔNG dùng"}.
"""


def audio_card(profile: FormatProfile) -> str:
    """What the director may do with sound, from the format's own audio rules."""
    a = profile.audio
    bgm = (
        f"nhạc nền mood {', '.join(a.bgm.moods)} (hệ thống tự hạ âm lượng khi có lời)" if a.bgm.enabled else "KHÔNG dùng nhạc nền"
    )
    sfx = (
        f"hiệu ứng chuyển cảnh loại {', '.join(a.sfx.kinds)}, tối đa {a.sfx.max_per_video} lần mỗi video, chỉ ở chỗ chuyển chương cần nhấn"
        if a.sfx.enabled and a.sfx.max_per_video
        else "KHÔNG dùng hiệu ứng âm thanh"
    )
    return f"ÂM THANH\n- {bgm}.\n- {sfx}.\n"


def motion_doc(profile: FormatProfile) -> str:
    """The effects THIS format allows, each with what it does, and where each kind may be used."""
    m = profile.motion

    def lines(names: list[str], helps: dict[str, str]) -> str:
        return "\n".join(f"  - {n}: {helps[n]}" for n in names)

    scene_enter = [n for n in m.enter if n in SCENE_ENTERS]
    element_enter = [n for n in m.enter if n in ELEMENT_ENTERS]
    cues = [n for n in m.emphasis if n in SCENE_CUES]
    on_element = [n for n in m.emphasis if n not in SCENE_CUES]
    parts = [
        "HIỆU ỨNG ĐƯỢC DÙNG (chỉ những tên này; tên khác bị từ chối)",
        "enter của một shot (cả cảnh hiện ra):\n" + lines(scene_enter, ENTER_HELP),
        "camera của một shot (trôi nền suốt shot):\n" + lines(m.camera, CAMERA_HELP),
        "transition của một shot (cách shot này thay shot trước):\n" + lines(m.transitions, TRANSITION_HELP),
        'cues của một shot, mỗi cue = {"phrase": cụm từ trong caption, "effect": ...}; nổ đúng lúc giọng đọc tới cụm đó:\n'
        + lines(cues, EMPHASIS_HELP),
    ]
    if element_enter:
        parts.append("enter riêng của từng phần tử trong canvas/kineticText:\n" + lines(element_enter, ENTER_HELP))
    if on_element:
        parts.append("emphasis riêng của phần tử canvas (không dùng cho cue):\n" + lines(on_element, EMPHASIS_HELP))
    return "\n".join(parts)


def director_card(profile: FormatProfile) -> str:
    """Everything Agent 02 (the motion designer) needs: visual rhythm, brief, motion rules, beat goals."""
    policy = profile.visual.layout_policy
    adjacent = "- Không dùng cùng một layout hai chương liền nhau.\n" if policy.no_adjacent_repeat else ""
    beats = "\n".join(
        f"- {b.key}: {b.label} — {b.goal} (layout hợp: {', '.join(b.preferred_layouts)})" for b in profile.structure
    )
    palette = ", ".join(
        f"{k}={v}" for k, v in profile.palette.model_dump(by_alias=True).items() if v.startswith("#")
    )
    return f"""PHONG CÁCH HÌNH ẢNH CỦA FORMAT "{profile.brand.wordmark}"
{profile.visual.brief}
Bảng màu có sẵn (renderer tự áp, chỉ để bạn hình dung): {palette}.

NHỊP LAYOUT (luật cứng, hệ thống sẽ kiểm tra)
- Chương 1 phải dùng một trong: {", ".join(policy.first)}.
- Chương cuối phải dùng một trong: {", ".join(policy.last)}.
- Chỉ dùng các layout trong danh sách cho phép: {", ".join(policy.allowed)}.
{adjacent}- Mỗi layout tối đa {policy.max_repeat} lần trong video.
- Ít nhất {min(policy.min_distinct, 99)} layout khác nhau (hoặc bằng số chương nếu video ngắn hơn).
Với cảnh nhiều shot, luật này áp dụng cho shot ĐẦU của mỗi chương.

{motion_card(profile)}
{audio_card(profile)}
THƯ VIỆN NHỊP (mỗi chương có thể ghi nhịp nó dùng; chỉ để hiểu ý đồ)
{beats}
"""
