"""Delivery of task events to the orchestrator's callback URL."""

from __future__ import annotations

import asyncio
import logging
from typing import Protocol

import httpx
from stensor_contracts import TaskEvent

log = logging.getLogger("agent_kit.events")

_TERMINAL = {"succeeded", "failed", "cancelled"}


class EventSink(Protocol):
    async def send(self, url: str, event: TaskEvent) -> None: ...
    async def close(self) -> None: ...


class HttpEventSink:
    """POSTs events with a bearer token.

    Progress/log events are best-effort (single attempt, never slow the task down);
    terminal events are retried with exponential backoff because losing them stalls a workflow.
    """

    def __init__(
        self,
        token: str,
        timeout: float = 5.0,
        retries: int = 5,
        backoff: float = 0.5,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = httpx.AsyncClient(
            timeout=timeout,
            headers={"Authorization": f"Bearer {token}"},
            transport=transport,
        )
        self._retries = retries
        self._backoff = backoff

    async def send(self, url: str, event: TaskEvent) -> None:
        attempts = self._retries if event.type in _TERMINAL else 1
        body = event.model_dump(mode="json")
        for attempt in range(attempts):
            try:
                response = await self._client.post(url, json=body)
                if response.status_code < 400:
                    return
                if response.status_code < 500 and response.status_code != 429:
                    log.warning(
                        "event %s rejected by %s: %s", event.type, url, response.status_code
                    )
                    return
            except httpx.HTTPError as exc:
                log.debug("event delivery failed (%s): %s", event.type, exc)
            if attempt + 1 < attempts:
                await asyncio.sleep(self._backoff * 2**attempt)
        log.warning("gave up delivering %s event for task %s", event.type, event.task_id)

    async def close(self) -> None:
        await self._client.aclose()
