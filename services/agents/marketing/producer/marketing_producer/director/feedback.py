"""Which chapters a reviewer's feedback is about. "Sửa chương 3" must not touch chapter 5."""

from __future__ import annotations

import re

_REF = re.compile(
    r"(?:chương|chuong|ch\.|phần)\s*"
    r"(?P<list>\d+(?:\s*(?:,|;|và|va|&|-|–|đến|tới|toi|den)\s*\d+)*)"
    r"|(?:chương|chuong)\s*(?P<word>cuối|đầu|mở đầu|kết)",
    re.IGNORECASE,
)
_ALL = re.compile(r"toàn bộ|cả video|tất cả|mọi chương|toàn video|xuyên suốt|toàn thể", re.IGNORECASE)
_RANGE = re.compile(r"\s*(?:-|–|đến|tới|toi|den)\s*")


def chapters_in(feedback: str, count: int) -> set[int] | None:
    """The chapters (from 1) the feedback names; None when it names none or speaks about the whole video."""
    if not feedback.strip() or _ALL.search(feedback):
        return None
    found: set[int] = set()
    for m in _REF.finditer(feedback):
        if m.group("word"):
            found.add(count if m.group("word").lower() in ("cuối", "kết") else 1)
            continue
        text = m.group("list")
        for part in re.split(r"\s*(?:,|;|và|va|&)\s*", text):
            bounds = [int(x) for x in re.findall(r"\d+", part)]
            if len(bounds) == 2 and _RANGE.search(part):
                found.update(range(min(bounds), max(bounds) + 1))
            else:
                found.update(bounds)
    found = {i for i in found if 1 <= i <= count}
    return found or None
