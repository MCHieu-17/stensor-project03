"""Format rules are changed by PATCH, not by rewriting the whole profile.

The format editor used to return ~200 lines of JSON for every request, which cost tokens and let the
model change fields nobody asked about. Now it returns a short list of operations; the server
applies them to the current rules, validates the result (``FormatProfile``) and shows the diff.
"""

from __future__ import annotations

import copy
from typing import Any, Literal

from pydantic import Field
from pydantic.alias_generators import to_camel

from ..base import CamelModel, bounded
from .format import FormatLimits, MotionRules, _EditableSections

EDITABLE_SECTIONS: tuple[str, ...] = tuple(to_camel(name) for name in _EditableSections.model_fields)
MAX_OPS = 40


class PatchOp(CamelModel):
    op: Literal["set", "add", "remove"]
    # dotted path into the editable rules, e.g. "limits.narrationWordsMax", "structure.2.goal",
    # "language.rules" (list), "structure.3" (list index)
    path: bounded(120, 2)
    value: Any = None
    reason: bounded(240, 3)


class FormatPatch(CamelModel):
    summary: bounded(800, 3)
    rationale: bounded(3000, 10)
    warnings: list[bounded(240)] = Field(default_factory=list, max_length=12)
    ops: list[PatchOp] = Field(default_factory=list, max_length=MAX_OPS)


def _token(raw: str) -> str | int:
    return int(raw) if raw.isdigit() else raw


def _walk(root: Any, tokens: list[str | int], path: str) -> tuple[Any, str | None]:
    node = root
    for tok in tokens:
        if isinstance(node, dict) and isinstance(tok, str) and tok in node or isinstance(node, list) and isinstance(tok, int) and 0 <= tok < len(node):
            node = node[tok]
        else:
            return None, f"{path}: không có '{tok}' trong luật hiện tại."
    return node, None


def apply_patch(editable: dict[str, Any], ops: list[PatchOp]) -> tuple[dict[str, Any], list[str]]:
    """Pure: returns (new rules, errors). A bad op is reported and skipped, never guessed."""
    out = copy.deepcopy(editable)
    errors: list[str] = []
    for op in ops:
        tokens = [_token(t) for t in op.path.split(".") if t]
        if not tokens or tokens[0] not in EDITABLE_SECTIONS:
            errors.append(f"{op.path}: phần '{tokens[0] if tokens else ''}' không sửa được.")
            continue
        parent, error = _walk(out, tokens[:-1], op.path)
        if error:
            errors.append(error)
            continue
        last = tokens[-1]
        value = copy.deepcopy(op.value)

        if op.op == "set":
            if isinstance(parent, dict) and isinstance(last, str) and last in parent or isinstance(parent, list) and isinstance(last, int) and 0 <= last < len(parent):
                parent[last] = value
            else:
                errors.append(f"{op.path}: trường không tồn tại (không được bịa trường mới).")
        elif op.op == "add":
            if value is None:
                errors.append(f"{op.path}: thiếu value để thêm.")
            elif isinstance(parent, list) and isinstance(last, int) and 0 <= last <= len(parent):
                parent.insert(last, value)
            elif isinstance(parent, dict) and isinstance(parent.get(last), list):
                parent[last].append(value)
            else:
                errors.append(f"{op.path}: chỉ thêm được vào danh sách (mảng) hoặc chèn theo chỉ số.")
        else:  # remove
            if isinstance(parent, list) and isinstance(last, int) and 0 <= last < len(parent):
                parent.pop(last)
            elif isinstance(parent, dict) and isinstance(parent.get(last), list) and value in parent[last]:
                parent[last].remove(value)
            else:
                errors.append(f"{op.path}: chỉ xoá được phần tử của danh sách (chỉ số hoặc đúng giá trị).")
    return out, errors


def limits_help() -> str:
    """One line per numeric limit with its allowed range, so the model stays inside the schema."""
    lines = []
    for name, info in FormatLimits.model_fields.items():
        bounds = {type(m).__name__: getattr(m, type(m).__name__.lower(), None) for m in info.metadata}
        lo, hi = bounds.get("Ge"), bounds.get("Le")
        if lo is not None or hi is not None:
            lines.append(f"{to_camel(name)}: {lo}–{hi}")
    return "; ".join(lines)


def motion_help() -> str:
    lines = []
    for name, info in MotionRules.model_fields.items():
        bounds = {type(m).__name__: getattr(m, type(m).__name__.lower(), None) for m in info.metadata}
        lo, hi = bounds.get("Ge"), bounds.get("Le")
        if lo is not None or hi is not None:
            lines.append(f"{to_camel(name)}: {lo}–{hi}")
    return "; ".join(lines)
