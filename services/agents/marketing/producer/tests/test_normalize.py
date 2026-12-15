"""Vietnamese speech normalizer: numbers, dates, units and the pronunciation lexicon."""

import pytest
from marketing_producer.voice.normalize import apply_lexicon, integer_words, number_words, speak
from stensor_contracts.marketing.format import DEFAULT_LEXICON


@pytest.mark.parametrize(
    ("number", "words"),
    [
        ("0", "không"), ("5", "năm"), ("10", "mười"), ("11", "mười một"), ("14", "mười bốn"),
        ("15", "mười lăm"), ("21", "hai mươi mốt"), ("24", "hai mươi tư"), ("25", "hai mươi lăm"),
        ("100", "một trăm"), ("105", "một trăm linh năm"), ("110", "một trăm mười"),
        ("867", "tám trăm sáu mươi bảy"), ("1000", "một nghìn"), ("1005", "một nghìn không trăm linh năm"),
        ("2018", "hai nghìn không trăm mười tám"), ("2026", "hai nghìn không trăm hai mươi sáu"),
        ("1.200", "một nghìn hai trăm"), ("1,200", "một nghìn hai trăm"),
        ("1000000", "một triệu"), ("2500000", "hai triệu năm trăm nghìn"),
        ("1000000000", "một tỷ"), ("12345678", "mười hai triệu ba trăm bốn mươi lăm nghìn sáu trăm bảy mươi tám"),
        ("12,5", "mười hai phẩy năm"), ("3,14", "ba phẩy mười bốn"), ("0,05", "không phẩy không năm"),
        ("3.5", "ba phẩy năm"), ("0,125", "không phẩy một hai năm"),
    ],
)  # fmt: skip
def test_numbers_are_read_the_vietnamese_way(number, words):
    assert number_words(number) == words


def test_very_large_numbers_read_the_billions_first():
    assert integer_words(1_000_000_000_000) == "một nghìn tỷ"
    assert integer_words(2_500_000_000_000) == "hai nghìn năm trăm tỷ"


def test_percent_units_currency_dates_ranges_and_multipliers():
    assert speak("tăng 30% và 12,5%") == "tăng ba mươi phần trăm và mười hai phẩy năm phần trăm"
    assert speak("16 GB, 5km, 120 fps") == "mười sáu gi ga bai, năm ki lô mét, một trăm hai mươi ép pi ét"
    assert speak("giá $5 hoặc 20 USD") == "giá năm đô la hoặc hai mươi đô la Mỹ"
    assert speak("vào 11/2026") == "vào tháng mười một năm hai nghìn không trăm hai mươi sáu"
    assert speak("ngày 4/4/2026") == "ngày bốn tháng tư năm hai nghìn không trăm hai mươi sáu"
    assert speak("khoảng 2–3 lần, nhanh gấp 3x") == "khoảng hai đến ba lần, nhanh gấp ba lần"
    assert speak("Năm 2018.") == "Năm hai nghìn không trăm mười tám."  # trailing full stop is kept


def test_digits_stuck_to_letters_are_left_alone():
    assert speak("GPT-4o, H100 và 4K") == "GPT-4o, H100 và 4K"
    # an impossible date (month 13) is not made up into one: each number is simply read
    assert speak("12/13/2026") == "mười hai/mười ba/hai nghìn không trăm hai mươi sáu"


def test_lexicon_is_whole_word_and_case_sensitive_for_capitals():
    lexicon = {"AI": "ây ai", "GPU": "gi pi iu", "robot": "rô bốt"}
    assert apply_lexicon("Ai biết AI là gì? OpenAI dùng GPU.", lexicon) == "Ai biết ây ai là gì? OpenAI dùng gi pi iu."
    assert apply_lexicon("Robot và ROBOT", lexicon) == "rô bốt và rô bốt"  # all-lowercase terms ignore case
    assert apply_lexicon("(GPU)", lexicon) == "(gi pi iu)"


def test_the_default_lexicon_reads_acronyms_and_brands():
    out = speak("NVIDIA bán GPU cho OpenAI, còn AI thì ai cũng biết.", DEFAULT_LEXICON)
    assert out == "en vi đi a bán gi pi iu cho âu pần ây ai, còn ây ai thì ai cũng biết."


def test_numbers_can_be_left_to_the_engine():
    assert speak("Năm 2018 có 30%", {"AI": "ây ai"}, numbers=False) == "Năm 2018 có 30%"


def test_lexicon_runs_before_numbers_so_names_with_digits_work():
    assert speak("Dùng GPT-4 nhé", {"GPT-4": "gi pi ti bốn"}) == "Dùng gi pi ti bốn nhé"
