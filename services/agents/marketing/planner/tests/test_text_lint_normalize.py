from marketing_planner.planning.lint import lint_plan, lint_plan_final
from marketing_planner.planning.normalize import (
    estimate_duration_sec,
    normalize_plan_variant,
    trim_caption,
    trim_chapter,
)
from marketing_planner.text import (
    count_words,
    ends_complete_sentence,
    has_ellipsis,
    truncate_at_word_boundary,
    truncate_for_display,
)
from stensor_contracts.marketing.video import ChapterOutline, PlanVariant

from .conftest import BASE_TEXT, OVER_WORDS, three_captions, valid_variant, with_chapter, words_text

EXTRA = "Phần này giải thích thêm về cách hệ thống xử lý dữ liệu đầu vào."


def chapter(narration: str, label: str = "BẰNG CHỨNG") -> ChapterOutline:
    return ChapterOutline(label=label, narration=narration, visual_idea="Card minh hoạ.")


# ------------------------------------------------------------------ text


def test_detects_ascii_and_unicode_ellipsis():
    assert has_ellipsis("Những việc như mở file, gửi tin nhắn, sao chép dữ...")
    assert has_ellipsis("Câu này bị cắt…")
    assert not has_ellipsis("Câu này đã hoàn chỉnh.")


def test_only_punctuated_sentences_are_complete():
    assert ends_complete_sentence("Một câu hoàn chỉnh.")
    assert ends_complete_sentence('Cô ấy hỏi: "Thật sao?"')
    assert not ends_complete_sentence("Một câu bị bỏ lửng")
    assert not ends_complete_sentence("Một câu bị cắt...")


def test_truncate_never_splits_a_word():
    text = "Những việc như mở file, gửi tin nhắn, sao chép dữ liệu"
    cut = truncate_at_word_boundary(text, 40)
    assert len(cut) <= 40 and text.startswith(cut) and not cut.endswith("dữ liệ")


def test_truncate_for_display_keeps_ellipsis_in_budget():
    cut = truncate_for_display("a" * 10 + " " + "b" * 50, 30)
    assert len(cut) <= 30 and cut.endswith("…")


# ------------------------------------------------------------------ lint


def test_fixture_is_within_budget(variant, limits):
    assert count_words(BASE_TEXT) == 30
    assert lint_plan(variant, limits) == []


def test_only_a_chapter_past_the_hard_cap_is_rejected(variant, limits):
    # models cannot count words: a chapter over the target is fine; it breaks only when the voice cannot finish it in time
    ok = with_chapter(variant, 2, narration=f"{BASE_TEXT} {EXTRA} {EXTRA}.")
    assert not any("Chương 3" in e and "quá dài" in e for e in lint_plan(ok, limits))
    bad = with_chapter(variant, 2, narration=f"{BASE_TEXT} {EXTRA} {EXTRA} {EXTRA} {EXTRA}.")
    assert any("Chương 3" in e and "quá dài" in e for e in lint_plan(bad, limits))


def test_230_chars_rejected_even_with_30_words(variant, limits):
    v = with_chapter(variant, 3, narration=words_text(30, "nghiêncứu"))
    assert any("Chương 4" in e and "ký tự" in e for e in lint_plan(v, limits))  # one sentence too wide for the subtitle


def test_ellipsis_rejected(variant, limits):
    v = with_chapter(variant, 1, narration="Những việc như mở file, gửi tin nhắn, sao chép dữ...")
    assert any("Chương 2" in e and "ba chấm" in e for e in lint_plan(v, limits))


def test_missing_terminal_punctuation_rejected(variant, limits):
    v = with_chapter(variant, 2, narration="Đây là một câu giải thích ngắn gọn nhưng bị bỏ lửng")
    assert any("Chương 3" in e and "dấu câu" in e for e in lint_plan(v, limits))


def test_post_caption_of_46_words_rejected(limits):
    v = valid_variant(captions=three_captions(words_text(46)))
    errors = lint_plan(v, limits)
    assert sum("46 từ" in e for e in errors) == 3  # one per platform
    assert any("Caption TikTok 46 từ" in e for e in errors)


def test_every_platform_needs_a_caption_with_three_hashtags(limits):
    # a fresh plan has no captions yet; that is fine, they are written after the pick
    assert not any("caption" in e.lower() for e in lint_plan(valid_variant(captions=[]), limits))
    few_tags = valid_variant(captions=three_captions(hashtags=("ai",)))
    assert sum("ít nhất 3 hashtag" in e for e in lint_plan(few_tags, limits)) == 3


def test_duration_only_checked_by_final_lint(limits):
    v = valid_variant(estDurationSec=60)
    assert not any("Thời lượng" in e for e in lint_plan(v, limits))
    assert any("Thời lượng" in e for e in lint_plan_final(v, limits))


# ------------------------------------------------------------------ normalize


def test_trim_chapter_drops_trailing_sentence(limits):
    cap = limits.chapter_words_hard_max
    ok = chapter(f"{BASE_TEXT} {EXTRA} {EXTRA}")  # 60 words: over the TARGET (45) but under the hard cap
    assert count_words(ok.narration) == 60 <= cap
    assert trim_chapter(ok, False, limits).chapter == ok  # a long chapter is not a defect
    over = chapter(" ".join([BASE_TEXT] + [EXTRA] * 4))  # 90 words: more than the voice can say in time
    assert count_words(over.narration) > cap
    out = trim_chapter(over, False, limits)
    assert out and not out.overflow
    assert limits.chapter_words_hard_min <= count_words(out.chapter.narration) <= cap
    assert len(out.chapter.narration) <= limits.chapter_chars_hard_max and "…" not in out.chapter.narration


def test_normalize_trims_a_chapter_over_the_hard_cap_and_recomputes_duration(variant, limits):
    v = with_chapter(variant, 4, narration=" ".join([BASE_TEXT] + [EXTRA] * 4))
    result = normalize_plan_variant(v, limits)
    ch = result.variant.outline[4]
    assert count_words(ch.narration) <= limits.chapter_words_hard_max
    assert limits.duration_sec_min <= result.variant.est_duration_sec <= limits.duration_sec_max
    assert any("Rút chương 5" in n for n in result.notes)


def test_normalize_merges_surplus_chapters_down_to_the_maximum(limits):
    text28 = (
        "Đây là một câu giải thích ngắn gọn về công nghệ. "
        "Nó cho thấy cách hệ thống học từ dữ liệu và đưa ra dự đoán thực tế."
    )
    assert count_words(text28) == 28
    n = limits.chapters_max + 1
    v = valid_variant(
        outline=[
            {"label": f"CHƯƠNG {i + 1}", "narration": text28, "visualIdea": "Card minh hoạ."}
            for i in range(n)
        ]
    )
    out = normalize_plan_variant(v, limits).variant
    assert len(out.outline) == limits.chapters_max
    assert limits.narration_words_total_min <= sum(count_words(c.narration) for c in out.outline)


def test_the_number_of_chapters_is_a_range_not_a_fixed_count(limits):
    def plan(n):
        return valid_variant(outline=[{"label": f"CHƯƠNG {i}", "narration": BASE_TEXT, "visualIdea": "Card."} for i in range(n)])

    for n in (limits.chapters_min, 6, limits.chapters_max):
        assert not any("Số chương" in e for e in lint_plan(plan(n), limits)), n
    assert any("Số chương phải từ" in e for e in lint_plan(plan(limits.chapters_max + 1), limits))


def test_missing_the_word_targets_is_a_warning_not_an_error(variant, limits):
    from marketing_planner.planning.lint import plan_warnings

    short = with_chapter(variant, 2, narration="Một chương rất ngắn gọn nhưng trọn ý, đủ để người xem hiểu ngay điều cần nói.")
    assert lint_plan(short, limits) == [] and any("Chương 3" in w and "thấp hơn đích" in w for w in plan_warnings(short, limits))
    longer = with_chapter(variant, 2, narration=f"{BASE_TEXT} {EXTRA} {EXTRA}")
    assert lint_plan(longer, limits) == [] and any("cao hơn đích" in w for w in plan_warnings(longer, limits))


def test_trim_chapter_never_cuts_inside_a_sentence(limits):
    text = f"{words_text(OVER_WORDS)}, {words_text(10)}."
    out = trim_chapter(chapter(text), False, limits)
    assert out and out.overflow and out.chapter.narration == text and "…" not in text


def test_trim_chapter_drops_a_whole_middle_sentence_when_trailing_does_not_help(limits):
    first, middle, last = words_text(30) + ".", words_text(28) + ".", words_text(30) + "."
    text = f"{first} {middle} {last}"
    out = trim_chapter(chapter(text), False, limits)
    assert out and not out.overflow and count_words(out.chapter.narration) <= limits.chapter_words_hard_max
    assert out.chapter.narration.endswith(".") and "…" not in out.chapter.narration


def test_fit_total_drops_sentences_from_the_longest_chapters_but_never_the_last(variant, limits):
    from marketing_planner.planning.normalize import fit_total

    long = f"{words_text(16)}. {words_text(16)}. {words_text(16)}."
    outline = [c.model_copy(update={"narration": long}) for c in variant.outline]
    outline[-1] = outline[-1].model_copy(update={"narration": f"{words_text(16)}. {words_text(16)}. {words_text(16)}."})
    out, notes = fit_total(outline, limits)
    assert sum(count_words(c.narration) for c in out) <= limits.narration_words_total_max
    assert out[-1].narration == outline[-1].narration and notes


def test_trim_caption_keeps_under_45_words(limits):
    caption = trim_caption(words_text(50), limits)
    assert count_words(caption) <= 45 and len(caption) <= 320


def test_estimate_duration_matches_legacy_rounding(limits):
    assert estimate_duration_sec(224, limits) == 91
    assert estimate_duration_sec(256, limits) == 104


def test_schema_accepts_overlong_angle_so_it_can_be_normalized():
    PlanVariant.model_validate(valid_variant(angle="a" * 106).model_dump(by_alias=True))


def test_normalize_cuts_display_fields_and_pads_hashtags(limits):
    v = valid_variant(
        angle="a" * 160, title="t" * 160, hook="h" * 180, whyItWorks="w" * 600,
        captions=three_captions(hashtags=("ai",)),
    )  # fmt: skip
    v = with_chapter(v, 0, label="L" * 40, source="s" * 200, visual_idea="v" * 400)
    out = normalize_plan_variant(v, limits)
    n = out.variant
    assert len(n.angle) <= 100 and len(n.title) <= 100 and len(n.hook) <= 110
    assert len(n.why_it_works) <= 280
    assert all(len(c.hashtags) >= 3 for c in n.captions)
    assert len(n.outline[0].label) <= 24 and len(n.outline[0].visual_idea) <= 180
    assert n.outline[0].source == "s" * 200  # sources are canonicalised later, never cut here
    assert out.notes and lint_plan(n, limits) == []


def test_a_sentence_past_the_subtitle_cap_is_a_lint_error_with_a_tolerance(limits):
    ok = f"{words_text(26)}. {words_text(14)}."  # 26 words: past the target 24 but inside the 15 % tolerance
    assert not any("câu" in e for e in lint_plan(with_chapter(valid_variant(), 1, narration=ok), limits))
    long = f"{words_text(30)}. {words_text(10)}."
    errors = lint_plan(with_chapter(valid_variant(), 1, narration=long), limits)
    assert any("Chương 2: có câu 30 từ" in e and "tách thành hai câu" in e for e in errors)
