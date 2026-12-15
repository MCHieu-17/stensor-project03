"""Vietnamese text → what the TTS should actually read.

The screen shows the sentence as written ("2018", "30%", "GPU"); the voice reads the same sentence
spelled out. Keeping the two apart removes the need to write numbers as words in the narration (which
also made the figures impossible to check) and lets the format own a pronunciation lexicon.

Rules are plain code, not a model call: they are cheap, deterministic and testable.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

DIGITS = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")
GROUPS = ("", "nghìn", "triệu", "tỷ")

UNITS = {
    "%": "phần trăm", "km": "ki lô mét", "cm": "xen ti mét", "mm": "mi li mét", "kg": "ki lô gam",
    "gb": "gi ga bai", "mb": "mê ga bai", "tb": "tê ra bai", "kb": "ki lô bai", "ghz": "gi ga héc",
    "mhz": "mê ga héc", "ms": "mi li giây", "fps": "ép pi ét", "usd": "đô la Mỹ", "vnd": "đồng",
    "đ": "đồng", "°c": "độ xê",
}  # fmt: skip
_UNIT_ALT = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))

_NUMBER = r"\d[\d.,]*\d|\d"
_THOUSANDS = re.compile(r"^[1-9]\d{0,2}([.,]\d{3})+$")
_DECIMAL = re.compile(r"^\d+[.,]\d+$")

_DATE_FULL = re.compile(r"(?<![\w/])(\d{1,2})/(\d{1,2})/(\d{4})(?![\w/])")
_DATE_MONTH = re.compile(r"(?<![\w/])(\d{1,2})/(\d{4})(?![\w/])")
_RANGE = re.compile(rf"(?<![\w])({_NUMBER})\s?[–-]\s?({_NUMBER})(?![\w])")
_TIMES = re.compile(r"(?<![\w.,])(\d+)[xX](?![\w])")
_DOLLAR = re.compile(rf"\$\s?({_NUMBER})(?![\w])")
# a number is read only when it stands alone or carries a known unit ("4o", "H100", "4K" are left to the lexicon)
_NUM_UNIT = re.compile(rf"(?<![\w])({_NUMBER})(?:(\s?)({_UNIT_ALT})(?![\w])|(?![\w]))", re.IGNORECASE)


def _below_1000(n: int, full: bool) -> str:
    """``full`` keeps the hundreds ("không trăm linh năm") inside a bigger number."""
    hundreds, rest = divmod(n, 100)
    tens, unit = divmod(rest, 10)
    words: list[str] = []
    if hundreds or full:
        words += [DIGITS[hundreds], "trăm"]
    if tens == 0:
        if unit:
            words += (["linh"] if (hundreds or full) else []) + [DIGITS[unit]]
    elif tens == 1:
        words.append("mười")
        if unit:
            words.append("lăm" if unit == 5 else DIGITS[unit])
    else:
        words += [DIGITS[tens], "mươi"]
        if unit == 1:
            words.append("mốt")
        elif unit == 4:
            words.append("tư")
        elif unit == 5:
            words.append("lăm")
        elif unit:
            words.append(DIGITS[unit])
    return " ".join(words)


def integer_words(n: int) -> str:
    if n == 0:
        return DIGITS[0]
    if n >= 10**12:  # "nghìn tỷ" and beyond: read the billions as a number of their own
        high, low = divmod(n, 10**9)
        return f"{integer_words(high)} tỷ" + (f" {integer_words(low)}" if low else "")
    groups: list[int] = []
    while n:
        n, g = divmod(n, 1000)
        groups.append(g)
    parts: list[str] = []
    for position in range(len(groups) - 1, -1, -1):
        g = groups[position]
        if not g:
            continue
        top = position == len(groups) - 1
        parts.append(_below_1000(g, full=not top))
        if GROUPS[position]:
            parts.append(GROUPS[position])
    return " ".join(p for p in parts if p)


def number_words(token: str) -> str:
    """"2018", "1.200", "12,5" → Vietnamese words."""
    if _THOUSANDS.match(token):
        return integer_words(int(re.sub(r"[.,]", "", token)))
    if _DECIMAL.match(token):
        whole, frac = re.split(r"[.,]", token, maxsplit=1)
        if len(frac) <= 2 and not frac.startswith("0"):
            tail = integer_words(int(frac))
        else:
            tail = " ".join(DIGITS[int(c)] for c in frac)
        return f"{integer_words(int(whole))} phẩy {tail}"
    return integer_words(int(token))


def _month(m: int) -> str:
    return "tư" if m == 4 else integer_words(m)


def _after(m: re.Match[str], word: str) -> bool:
    """The text already says "ngày"/"tháng" right before the date."""
    return m.string[: m.start()].rstrip().lower().endswith(word)


def _full_date(m: re.Match[str]) -> str:
    day, month, year = int(m[1]), int(m[2]), int(m[3])
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return m[0]
    lead = "" if _after(m, "ngày") else "ngày "
    return f"{lead}{integer_words(day)} tháng {_month(month)} năm {integer_words(year)}"


def _month_year(m: re.Match[str]) -> str:
    month, year = int(m[1]), int(m[2])
    if not 1 <= month <= 12:
        return m[0]
    lead = "" if _after(m, "tháng") else "tháng "
    return f"{lead}{_month(month)} năm {integer_words(year)}"


def _number(m: re.Match[str]) -> str:
    words = number_words(m[1])
    unit = m[3]
    return f"{words} {UNITS[unit.lower()]}" if unit else words


def numbers_to_words(text: str) -> str:
    out = _DATE_FULL.sub(_full_date, text)
    out = _DATE_MONTH.sub(_month_year, out)
    out = _RANGE.sub(lambda m: f"{number_words(m[1])} đến {number_words(m[2])}", out)
    out = _TIMES.sub(lambda m: f"{integer_words(int(m[1]))} lần", out)
    out = _DOLLAR.sub(lambda m: f"{number_words(m[1])} đô la", out)
    return _NUM_UNIT.sub(_number, out)


def apply_lexicon(text: str, lexicon: Mapping[str, str]) -> str:
    """Whole-word replacement, longest term first. Case matters for anything that has a capital:
    "AI" must not turn the Vietnamese word "ai" (who) into "ây ai"."""
    out = text
    for term in sorted(lexicon, key=len, reverse=True):
        flags = 0 if term != term.lower() else re.IGNORECASE
        pattern = rf"(?<![\w]){re.escape(term)}(?![\w])"
        out = re.sub(pattern, lambda _m, r=lexicon[term]: r, out, flags=flags)
    return out


def speak(text: str, lexicon: Mapping[str, str] | None = None, *, numbers: bool = True) -> str:
    """The reading of ``text``. ``numbers=False`` leaves digits for the TTS engine to read."""
    out = apply_lexicon(text, lexicon or {})
    if numbers:
        out = numbers_to_words(out)
    out = out.replace("&", " và ")
    return re.sub(r"\s+", " ", out).strip()
