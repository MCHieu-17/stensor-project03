"""OpenAI-compatible JSON completions with schema validation and one repair round."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from .settings import LLMSettings

log = logging.getLogger("agent_kit.llm")

T = TypeVar("T", bound=BaseModel)
Messages = list[dict[str, Any]]
# (messages, temperature, max_tokens) -> (content, usage)
ChatFn = Callable[[Messages, float, int], Awaitable[tuple[str, Any]]]


class LLMError(RuntimeError):
    pass


def extract_json(text: str) -> str:
    """Return the first balanced JSON object found in a model reply."""
    out = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", out, re.IGNORECASE)
    if fence:
        out = fence.group(1).strip()
    start = out.find("{")
    if start < 0:
        raise LLMError("Model không trả về JSON object.")
    depth, in_string, escaped = 0, False, False
    for i in range(start, len(out)):
        ch = out[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return out[start : i + 1]
    raise LLMError("JSON trả về bị cắt cụt (không cân bằng ngoặc).")


def _issues(exc: ValidationError) -> str:
    return " | ".join(
        f"{'.'.join(map(str, e['loc'])) or '(root)'}: {e['msg']}" for e in exc.errors()
    )


class LLMClient:
    def __init__(
        self,
        settings: LLMSettings | None = None,
        *,
        log_dir: Path | None = None,
        chat: ChatFn | None = None,
    ) -> None:
        self.settings = settings or LLMSettings()
        self.log_dir = log_dir
        self._chat = chat or self._openai_chat
        self._client: Any = None

    # ---- transport --------------------------------------------------------------------------

    def _openai(self) -> Any:
        if self._client is None:
            if not self.settings.openai_api_key.strip():
                raise LLMError("Thiếu OPENAI_API_KEY (điền vào .env, endpoint OpenAI-compatible).")
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(
                api_key=self.settings.openai_api_key.strip(),
                base_url=self.settings.openai_base_url or None,
                timeout=self.settings.openai_timeout_ms / 1000,
                max_retries=2,
            )
        return self._client

    async def _openai_chat(self, messages: Messages, temperature: float, max_tokens: int):
        client = self._openai()
        body: dict[str, Any] = {
            "model": self.settings.openai_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if self.settings.openai_json_mode == "json_object":
            body["response_format"] = {"type": "json_object"}
        try:
            res = await client.chat.completions.create(**body)
        except Exception as exc:  # noqa: BLE001
            if not re.search(
                r"temperature|max_tokens|max_completion_tokens|Unsupported parameter",
                str(exc),
                re.I,
            ):
                raise
            body.pop("temperature"), body.pop("max_tokens")
            res = await client.chat.completions.create(**body)
        return res.choices[0].message.content or "", res.usage

    # ---- public API -------------------------------------------------------------------------

    async def complete_json(
        self,
        *,
        label: str,
        system: str,
        user: str | list[dict[str, Any]],
        schema: type[T],
        temperature: float = 0.6,
        max_tokens: int = 8000,
    ) -> T:
        """Chat call returning a validated model. One repair round when the reply is invalid."""
        messages: Messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        raw = await self._call(label, messages, temperature, max_tokens)
        last_error = "unknown"
        for attempt in range(2):
            try:
                return schema.model_validate(json.loads(extract_json(raw)))
            except ValidationError as exc:
                last_error = _issues(exc)
            except (json.JSONDecodeError, LLMError) as exc:
                last_error = str(exc)
            if attempt == 1:
                break
            log.warning("[llm:%s] JSON lỗi, gọi sửa lỗi: %s", label, last_error)
            messages += [
                {"role": "assistant", "content": raw[:6000]},
                {
                    "role": "user",
                    "content": f"JSON trên không hợp lệ hoặc sai schema. Lỗi cụ thể:\n{last_error}\n\n"
                    "Hãy trả lại DUY NHẤT một JSON object hợp lệ, đúng schema, không giải thích, không markdown.",
                },
            ]
            raw = await self._call(label, messages, temperature, max_tokens)
        raise LLMError(f"Không nhận được JSON hợp lệ từ model: {last_error}")

    async def _call(
        self, label: str, messages: Messages, temperature: float, max_tokens: int
    ) -> str:
        content, usage = await self._chat(messages, temperature, max_tokens)
        if self.log_dir:
            await asyncio.to_thread(self._write_log, label, messages, content, usage)
        return content

    def _write_log(self, label: str, messages: Messages, content: str, usage: Any) -> None:
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)  # type: ignore[union-attr]
            now = datetime.now(UTC)
            safe = [{**m, "content": _strip_images(m["content"])} for m in messages]
            payload = {
                "at": now.isoformat(),
                "messages": safe,
                "content": content,
                "usage": getattr(usage, "model_dump", lambda: usage)(),
            }
            name = f"{label}-{now.strftime('%Y%m%dT%H%M%S%f')}.json"
            (self.log_dir / name).write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), "utf-8"
            )  # type: ignore[operator]
        except Exception:  # noqa: BLE001 - logging must never break an agent
            log.debug("could not write LLM log", exc_info=True)


def _strip_images(content: Any) -> Any:
    if isinstance(content, str):
        return content
    return [
        {"type": "image_url", "image_url": {"url": "[image omitted from log]"}}
        if part.get("type") == "image_url"
        else part
        for part in content
    ]
