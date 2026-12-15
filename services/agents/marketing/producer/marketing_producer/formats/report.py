"""Several samples → ONE compact report, computed by code.

The editor used to receive every sample's prose and had to compare them by itself. Medians, ranges
and recurring motifs are arithmetic, so they are done here; the model only sees the result and where
the samples disagree.
"""

from __future__ import annotations

from collections import Counter
from statistics import median

from stensor_contracts.marketing.format import SampleAnalysis


def _span(values: list[float], unit: str = "", digits: int = 0) -> str | None:
    if not values:
        return None
    fmt = f"{{:.{digits}f}}"
    med = fmt.format(median(values))
    if len(values) == 1:
        return f"{med}{unit}"
    return f"trung vị {med}{unit} (từ {fmt.format(min(values))} đến {fmt.format(max(values))})"


def _top(items: list[str], n: int = 5) -> list[str]:
    return [f"{name} (×{count})" if count > 1 else name for name, count in Counter(items).most_common(n)]


def _spread(values: list[float]) -> float:
    return (max(values) - min(values)) / max(median(values), 1e-9) if len(values) > 1 else 0.0


def build_report(samples: list[SampleAnalysis]) -> str:
    if not samples:
        return "(chưa có mẫu nào)"
    n = len(samples)
    lines = [f"Số video mẫu: {n}."]

    durations = [s.duration_sec for s in samples]
    wpm = [s.speech_rate_wpm for s in samples if s.speech_rate_wpm]
    chapters = [float(s.estimated_chapters) for s in samples if s.estimated_chapters]
    words = [float(s.word_count) for s in samples if s.word_count]
    cut_rate = [len(s.scene_cuts) / s.duration_sec * 60 for s in samples if s.scene_cuts and s.duration_sec]
    for label, values, unit, digits in (
        ("Thời lượng", durations, " giây", 0),
        ("Tốc độ nói", wpm, " từ/phút", 0),
        ("Số nhịp/chương (đo từ cắt cảnh hoặc khoảng lặng)", chapters, "", 0),
        ("Tổng số từ lời thoại", words, " từ", 0),
        ("Nhịp cắt cảnh", cut_rate, " lần/phút", 1),
    ):
        if text := _span(values, unit, digits):
            lines.append(f"- {label}: {text}.")

    visuals = [s.visual for s in samples if s.visual]
    if visuals:
        positions = [v.caption_position for v in visuals if v.caption_position != "unknown"]
        if positions:
            lines.append(f"- Vị trí phụ đề: {', '.join(_top(positions, 3))}.")
        line_counts = [float(v.caption_lines) for v in visuals if v.caption_lines]
        if text := _span(line_counts, " dòng"):
            lines.append(f"- Số dòng phụ đề: {text}.")
        if styles := [v.caption_style for v in visuals if v.caption_style]:
            lines.append(f"- Kiểu phụ đề: {'; '.join(styles[:2])}.")
        if hooks := [v.hook_kind for v in visuals if v.hook_kind]:
            lines.append(f"- Cách mở đầu: {', '.join(_top(hooks, 3))}.")
        if motifs := [m for v in visuals for m in v.motifs]:
            lines.append(f"- Yếu tố hình ảnh lặp lại: {', '.join(_top(motifs, 6))}.")
        if brands := [v.brand_note for v in visuals if v.brand_note]:
            lines.append(f"- Thương hiệu: {brands[0]}")
        for i, s in enumerate(samples, 1):
            if s.visual and s.visual.beats:
                lines.append(f"- Nhịp mẫu {i}: {' → '.join(s.visual.beats)}.")
    if palette := [c for s in samples for c in s.palette]:
        lines.append(f"- Màu hay gặp: {', '.join(_top(palette, 6))}.")

    # where the samples disagree is exactly where the editor must not guess
    conflicts = []
    if _spread(durations) > 0.3:
        conflicts.append(f"thời lượng lệch nhiều ({min(durations):.0f}–{max(durations):.0f} giây)")
    if _spread(wpm) > 0.25:
        conflicts.append(f"tốc độ nói lệch nhiều ({min(wpm):.0f}–{max(wpm):.0f} từ/phút)")
    if chapters and len(set(chapters)) > 1:
        conflicts.append(f"số nhịp khác nhau ({', '.join(str(int(c)) for c in sorted(set(chapters)))})")
    if conflicts:
        lines.append(
            "- CÁC MẪU KHÁC NHAU: " + "; ".join(conflicts)
            + ". Chọn giá trị trung vị và ghi vào warnings thay vì đoán."
        )

    notes = []
    for i, s in enumerate(samples, 1):
        bits = [s.visual_notes[:360]] if s.visual_notes else []
        if s.transcript_excerpt:
            bits.append(f'lời thoại: "{s.transcript_excerpt[:200]}"')
        if s.warnings:
            bits.append(f"cảnh báo: {'; '.join(s.warnings[:2])}")
        if bits:
            notes.append(f"  Mẫu {i}: " + " | ".join(bits))
    if notes:
        lines.append("- Ghi chú từng mẫu (rút gọn):\n" + "\n".join(notes))
    return "\n".join(lines)
