"""A small tool-use loop for agents that must act step by step (the video director).

Protocol: every step the model answers ONE JSON action ``{"tool": "...", "args": {...}}``. It works with
the JSON-mode models the services already use (no native function calling needed), and each step is its
own call carrying a COMPACT state instead of the whole chat history, so the cost per step stays flat:

    system  (static: role + rules + tool list)          ← cacheable across steps and videos
    user    (static brief + current state + last result + short log)

Guards: a step cap, per-tool call caps, a streak limit for unusable answers, and tool exceptions turned
into results the model can react to. Cancellation and ``AgentTaskError`` pass straight through.
"""

from __future__ import annotations

import base64
import json
import logging
import re
import types
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel, Field, ValidationError

from .llm import LLMClient, LLMError
from .runner import AgentTaskError, TaskCancelled

log = logging.getLogger("agent_kit.loop")

MAX_RESULT_CHARS = 2400
MAX_INVALID_STREAK = 3
MAX_READS_IN_A_ROW = 3  # lookups without a single write in between
MAX_REFUSED_READS = 3  # refused lookups in a row: the model will not act
LOG_LINES = 6
VISION_REJECTION = re.compile(r"image|vision|multimodal|content part|unsupported|invalid content", re.I)


class Action(BaseModel):
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)


@dataclass
class ToolResult:
    ok: bool
    data: Any = None
    done: bool = False  # the loop ends after this result
    note: str = ""  # one line for the step log
    image: bytes | None = None  # a JPEG the model should LOOK at next step (dropped for models that cannot see)


@dataclass
class Tool:
    name: str
    doc: str
    args: type[BaseModel]
    run: Callable[[Any], Awaitable[ToolResult]]
    max_calls: int | None = None
    read_only: bool = False  # only looks things up: the loop stops the model from reading in circles


@dataclass
class LoopOutcome:
    finished: bool  # a tool ended the loop (e.g. ``finish`` was accepted)
    steps: int
    reason: str
    trace: list[dict[str, Any]] = field(default_factory=list)


def _type_name(annotation: Any) -> str:
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        parts = [a for a in get_args(annotation) if a is not type(None)]
        return "|".join(_type_name(a) for a in parts)  # optional-ness is shown on the field name
    if origin is list:
        inner = get_args(annotation)
        return f"[{_type_name(inner[0]) if inner else 'any'}]"
    if origin is dict:
        return "object"
    return {str: "string", int: "int", float: "number", bool: "bool"}.get(annotation, getattr(annotation, "__name__", "any"))


def describe_tools(tools: list[Tool]) -> str:
    """One line per tool: ``name(arg: type, optional?: type) — what it does``."""
    lines = []
    for t in tools:
        fields = ", ".join(
            f"{name}{'?' if not f.is_required() else ''}: {_type_name(f.annotation)}" for name, f in t.args.model_fields.items()
        )
        cap = f" (tối đa {t.max_calls} lần)" if t.max_calls else ""
        lines.append(f"- {t.name}({fields}) — {t.doc}{cap}")
    return "\n".join(lines)


PROTOCOL = """CÁCH LÀM VIỆC
Mỗi lượt bạn chỉ làm MỘT việc: trả về đúng một JSON object {"tool": "<tên công cụ>", "args": {...}}, không giải thích, không markdown.
Bạn sẽ nhận lại kết quả của công cụ ở lượt sau, kèm trạng thái hiện tại. Công cụ báo lỗi thì sửa đúng lỗi đó, đừng lặp lại y hệt.
Khi xong, gọi công cụ kết thúc."""


def _short(value: Any, limit: int = MAX_RESULT_CHARS) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[: limit - 1] + "…"


class ToolLoop:
    def __init__(
        self,
        llm: LLMClient,
        *,
        label: str,
        system: str,
        tools: list[Tool],
        brief: str,
        state: Callable[[], str],
        max_steps: int = 24,
        temperature: float = 0.4,
        max_tokens: int = 2500,
        max_reads_in_a_row: int = MAX_READS_IN_A_ROW,
        check_cancelled: Callable[[], None] | None = None,
        on_step: Callable[[int, Action, ToolResult], Awaitable[None]] | None = None,
    ) -> None:
        self.llm, self.label, self.tools = llm, label, {t.name: t for t in tools}
        self.system = f"{system}\n\n{PROTOCOL}\n\nCÔNG CỤ\n{describe_tools(tools)}"
        self.brief, self.state = brief, state
        self.max_steps, self.temperature, self.max_tokens = max_steps, temperature, max_tokens
        self.max_reads = max_reads_in_a_row
        self.check_cancelled, self.on_step = check_cancelled, on_step
        self.vision = True  # turned off for good the first time the provider refuses an image

    @staticmethod
    def _read_key(action: Action) -> str:
        return f"{action.tool}:{json.dumps(action.args, sort_keys=True, ensure_ascii=False, default=str)}"

    def _refuse_read(
        self, tool: Tool, action: Action, step: int, seen: dict[str, int], reads_in_row: int
    ) -> ToolResult | None:
        """Lookups are free of side effects, so a model that keeps asking is stuck: tell it to act instead."""
        if not tool.read_only:
            return None
        earlier = seen.get(self._read_key(action))
        if earlier is not None:
            return ToolResult(False, f"Bạn đã gọi y hệt ở bước {earlier}; nội dung nằm trong SỔ TAY hoặc trạng thái ở trên. Hãy ghi kết quả bằng công cụ ghi (set_*), đừng tra cứu lại.")
        if reads_in_row >= self.max_reads:
            names = ", ".join(t.name for t in self.tools.values() if not t.read_only and t.name != "finish") or "công cụ ghi"
            return ToolResult(False, f"Đã {reads_in_row} lượt tra cứu liên tiếp mà chưa ghi gì. Dùng ngay một công cụ ghi ({names}).")
        return None

    def _user(self, last: tuple[str, ToolResult] | None, log_lines: list[str]) -> str | list[dict[str, Any]]:
        parts = [self.brief, f"TRẠNG THÁI HIỆN TẠI\n{self.state()}"]
        if log_lines:
            parts.append("CÁC BƯỚC GẦN ĐÂY\n" + "\n".join(log_lines[-LOG_LINES:]))
        if last:
            tool, result = last
            parts.append(f"KẾT QUẢ CỦA {tool} ({'ổn' if result.ok else 'LỖI'}):\n{_short(result.data)}")
        parts.append('Hãy chọn công cụ cho bước tiếp theo. Trả về JSON {"tool": ..., "args": {...}}.')
        text = "\n\n".join(parts)
        if last and last[1].image and self.vision:
            url = "data:image/jpeg;base64," + base64.b64encode(last[1].image).decode()
            return [{"type": "text", "text": text}, {"type": "image_url", "image_url": {"url": url}}]
        return text

    async def _ask(self, step: int, user: str | list[dict[str, Any]]) -> Action:
        """One model call. An image the provider refuses is dropped for good and the step is asked again as text."""
        try:
            return await self._complete(step, user)
        except (TaskCancelled, AgentTaskError):
            raise
        except Exception as exc:  # the provider's own error types are not ours to import here
            if not isinstance(user, list) or not VISION_REJECTION.search(str(exc)):
                raise
            log.warning("model không nhận ảnh, bỏ ảnh từ đây: %s", str(exc)[:160])
            self.vision = False
            return await self._complete(step, user[0]["text"])

    async def _complete(self, step: int, user: str | list[dict[str, Any]]) -> Action:
        return await self.llm.complete_json(
            label=f"{self.label}-s{step:02d}",
            system=self.system,
            user=user,
            schema=Action,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )

    async def run(self) -> LoopOutcome:
        trace: list[dict[str, Any]] = []
        log_lines: list[str] = []
        calls: dict[str, int] = {}
        last: tuple[str, ToolResult] | None = None
        invalid = 0
        reads_in_row = refused_reads = 0
        seen_reads: dict[str, int] = {}

        for step in range(1, self.max_steps + 1):
            if self.check_cancelled:
                self.check_cancelled()
            try:
                action = await self._ask(step, self._user(last, log_lines))
            except LLMError as exc:
                invalid += 1
                log.warning("bước %d: model không trả action hợp lệ: %s", step, str(exc)[:200])
                last = ("(không có)", ToolResult(False, "Lượt trước không phải JSON action hợp lệ."))
                log_lines.append(f"{step}. (trả lời không hợp lệ)")
                trace.append({"step": step, "tool": None, "ok": False})
                if invalid >= MAX_INVALID_STREAK:
                    return LoopOutcome(False, step, "model liên tục trả lời không hợp lệ", trace)
                continue

            tool = self.tools.get(action.tool)
            if tool is None:
                result = ToolResult(False, f"Không có công cụ '{action.tool}'. Công cụ có: {', '.join(self.tools)}.")
            elif tool.max_calls is not None and calls.get(tool.name, 0) >= tool.max_calls:
                result = ToolResult(False, f"Đã hết lượt dùng {tool.name} ({tool.max_calls} lần).")
            elif (refusal := self._refuse_read(tool, action, step, seen_reads, reads_in_row)) is not None:
                result = refusal
                refused_reads += 1
            else:
                calls[tool.name] = calls.get(tool.name, 0) + 1
                refused_reads = 0
                if tool.read_only:
                    seen_reads[self._read_key(action)] = step
                    reads_in_row += 1
                else:
                    reads_in_row = 0
                try:
                    args = tool.args.model_validate(action.args)
                    result = await tool.run(args)
                except ValidationError as exc:
                    problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
                    result = ToolResult(False, f"Tham số sai: {_short(problems, 700)}")
                except (TaskCancelled, AgentTaskError):
                    raise
                except Exception as exc:  # noqa: BLE001 - a tool bug must not end the video
                    log.exception("công cụ %s lỗi", action.tool)
                    result = ToolResult(False, f"Lỗi công cụ: {_short(str(exc), 300)}")

            invalid = invalid + 1 if (tool is None or not result.ok and tool is not None and not calls.get(tool.name)) else 0
            last = (action.tool, result)
            log_lines.append(f"{step}. {action.tool} → {'ổn' if result.ok else 'lỗi'}" + (f": {result.note}" if result.note else ""))
            trace.append({"step": step, "tool": action.tool, "ok": result.ok, "note": result.note})
            if self.on_step:
                await self.on_step(step, action, result)
            if result.ok and result.done:
                return LoopOutcome(True, step, "xong", trace)
            if invalid >= MAX_INVALID_STREAK:
                return LoopOutcome(False, step, "model liên tục gọi công cụ sai", trace)
            if refused_reads >= MAX_REFUSED_READS:
                return LoopOutcome(False, step, "model cứ tra cứu mà không chịu ghi kết quả", trace)

        return LoopOutcome(False, self.max_steps, f"hết {self.max_steps} bước mà chưa kết thúc", trace)
