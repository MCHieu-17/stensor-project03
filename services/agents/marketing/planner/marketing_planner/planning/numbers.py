"""Every figure in the narration must come from the research (or the idea) — no invented numbers.

Digits are compared by value, so "1.200", "1,200" and "1200" match while "12" does not match "120".
Numbers written as words are not checked (the planner is told to write digits); small counts
("3 bước", "2 cách") and 100 are common speech and always allowed.
"""

from __future__ import annotations

import re

from ..research.refs import Ref

_TOKEN = re.compile(r"(?<![\w])\d[\d.,]*\d|\d")
_THOUSANDS = re.compile(r"^[1-9]\d{0,2}([.,]\d{3})+$")
_DECIMAL = re.compile(r"^\d+[.,]\d+$")
ALWAYS_OK = {str(n) for n in range(0, 11)} | {"100"}


def canonical(token: str) -> str:
    if _THOUSANDS.match(token):
        return re.sub(r"[.,]", "", token)
    if _DECIMAL.match(token):
        whole, frac = re.split(r"[.,]", token, maxsplit=1)
        frac = frac.rstrip("0")
        return f"{whole}.{frac}" if frac else whole
    return token.lstrip("0") or "0"


def numbers_in(text: str) -> list[str]:
    """Canonical forms of every figure in ``text``, in order, without duplicates."""
    seen: dict[str, None] = {}
    for token in _TOKEN.findall(text):
        seen[canonical(token)] = None
    return list(seen)


def allowed_numbers(refs: list[Ref], idea: str) -> set[str]:
    allowed = set(ALWAYS_OK) | set(numbers_in(idea))
    for ref in refs:
        allowed.update(numbers_in(ref.text))
    return allowed


def unsupported(narration: str, allowed: set[str]) -> list[str]:
    return [n for n in numbers_in(narration) if n not in allowed]


def refs_containing(number: str, refs: list[Ref]) -> list[Ref]:
    return [r for r in refs if number in numbers_in(r.text)]
