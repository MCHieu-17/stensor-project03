"""Call a tool service (renderer, ...) through the same task contract agents expose.

The caller polls ``GET /v1/tasks/{id}`` instead of receiving callbacks: a tool call is an implementation
detail of the calling agent's own task, so only the agent reports to Django.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Callable
from typing import Any

import httpx

from .runner import AgentTaskError, TaskCancelled, TaskContext

log = logging.getLogger("agent_kit.tools")

ProgressFn = Callable[[float, str | None], Any]
_TERMINAL = {"succeeded", "failed", "cancelled"}


class ToolClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        poll_interval: float = 0.7,
        max_poll_errors: int = 8,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.poll_interval, self.max_poll_errors = poll_interval, max_poll_errors
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def run(
        self,
        capability: str,
        data: dict[str, Any],
        ctx: TaskContext | None = None,
        *,
        on_progress: ProgressFn | None = None,
    ) -> dict[str, Any]:
        """Submit, wait for the result, return its ``output``.

        Cancelling the calling task (``ctx.cancelled`` or asyncio cancellation) cancels the tool task.
        """
        task_id = uuid.uuid4().hex
        try:
            res = await self._http.post(
                "/v1/tasks",
                json={"task_id": task_id, "capability": capability, "input": data},
            )
        except httpx.HTTPError as exc:
            raise AgentTaskError(
                "tool_unavailable", f"Không gọi được {capability}: {exc}", retryable=True
            ) from exc
        if res.status_code >= 400:
            raise AgentTaskError(
                "tool_rejected",
                f"{capability} từ chối task ({res.status_code}): {res.text[:300]}",
                retryable=res.status_code >= 500,
            )

        errors, last_progress = 0, -1.0
        try:
            while True:
                if ctx is not None and ctx.cancelled:
                    await self._cancel(task_id)
                    raise TaskCancelled
                await asyncio.sleep(self.poll_interval)
                try:
                    state = (await self._http.get(f"/v1/tasks/{task_id}")).json()
                    errors = 0
                except (httpx.HTTPError, ValueError) as exc:
                    errors += 1
                    if errors >= self.max_poll_errors:
                        raise AgentTaskError(
                            "tool_unavailable",
                            f"Mất kết nối tới {capability}: {exc}",
                            retryable=True,
                        ) from exc
                    continue

                progress = float(state.get("progress") or 0)
                if on_progress and progress != last_progress:
                    last_progress = progress
                    maybe = on_progress(progress, state.get("message"))
                    if asyncio.iscoroutine(maybe):
                        await maybe
                status = state.get("status")
                if status == "succeeded":
                    return state.get("output") or {}
                if status == "cancelled":
                    raise TaskCancelled
                if status == "failed":
                    err = state.get("error") or {}
                    raise AgentTaskError(
                        err.get("code", "tool_failed"),
                        err.get("message", f"{capability} thất bại."),
                        retryable=bool(err.get("retryable")),
                    )
        except asyncio.CancelledError:
            await asyncio.shield(self._cancel(task_id))
            raise

    async def _cancel(self, task_id: str) -> None:
        try:
            await self._http.post(f"/v1/tasks/{task_id}/cancel")
        except httpx.HTTPError:
            log.debug("could not cancel tool task %s", task_id, exc_info=True)
