"""Task execution: concurrency limits, cancellation, idempotency and event emission."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from stensor_contracts import TaskEnvelope, TaskError, TaskEvent, TaskState, TaskStatus
from stensor_contracts.tasks import utcnow

from .events import EventSink
from .storage import Storage

log = logging.getLogger("agent_kit.runner")

PROGRESS_MIN_INTERVAL = 0.5


class TaskCancelled(Exception):
    """Raised inside a handler by ``ctx.check_cancelled()``."""


class AgentTaskError(Exception):
    """Raise from a handler to fail the task with a structured error."""

    def __init__(self, code: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.code, self.message, self.retryable = code, message, retryable


class UnknownCapability(KeyError):
    pass


@dataclass
class Capability:
    name: str
    handler: Callable[[TaskContext, Any], Awaitable[Any]]
    input_model: type[BaseModel]
    output_model: type[BaseModel] | None = None
    description: str = ""
    max_concurrency: int = 1


@dataclass
class _Task:
    envelope: TaskEnvelope
    state: TaskState
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    aio_task: asyncio.Task | None = None


class TaskContext:
    """Handed to every handler: progress/log reporting, cancellation and a storage folder."""

    def __init__(self, task: _Task, runner: TaskRunner) -> None:
        self._task, self._runner = task, runner
        self._last_progress = 0.0
        self.task_id = task.envelope.task_id
        self.capability = task.envelope.capability
        self.storage = runner.storage
        self.storage_prefix = task.envelope.storage_prefix

    @property
    def work_dir(self) -> Path:
        """Folder for this task's output files (created on demand)."""
        return self.storage.dir(self.storage_prefix) if self.storage_prefix else self.storage.root

    @property
    def cancelled(self) -> bool:
        return self._task.cancel_event.is_set()

    def check_cancelled(self) -> None:
        if self.cancelled:
            raise TaskCancelled

    async def progress(
        self, fraction: float, message: str | None = None, *, data: dict[str, Any] | None = None
    ) -> None:
        """Report progress. ``data`` carries step results (e.g. a written spec) and is never throttled."""
        fraction = min(max(fraction, 0.0), 1.0)
        now = time.monotonic()
        if data is None and fraction < 1.0 and now - self._last_progress < PROGRESS_MIN_INTERVAL:
            self._task.state.progress = fraction  # keep polling state fresh without an event
            return
        self._last_progress = now
        self._task.state.progress = fraction
        if message:
            self._task.state.message = message
        await self._runner._emit(
            self._task,
            TaskEvent(
                task_id=self.task_id, type="progress", progress=fraction, message=message, data=data
            ),
        )

    async def log(self, message: str) -> None:
        await self._runner._emit(
            self._task, TaskEvent(task_id=self.task_id, type="log", message=message)
        )


def _dump(output: Any) -> dict[str, Any] | None:
    if output is None:
        return None
    if hasattr(output, "wire"):
        return output.wire()
    if isinstance(output, BaseModel):
        return output.model_dump(mode="json")
    return dict(output)


class TaskRunner:
    def __init__(
        self,
        capabilities: dict[str, Capability],
        sink: EventSink,
        storage: Storage,
        max_finished: int = 1000,
    ) -> None:
        self.capabilities = capabilities
        self.sink = sink
        self.storage = storage
        self._max_finished = max_finished
        self._tasks: OrderedDict[str, _Task] = OrderedDict()
        self._semaphores = {
            n: asyncio.Semaphore(c.max_concurrency) for n, c in capabilities.items()
        }

    # ---- public API -------------------------------------------------------------------------

    def submit(self, envelope: TaskEnvelope) -> TaskState:
        """Idempotent by ``task_id``: resubmitting returns the existing state."""
        existing = self._tasks.get(envelope.task_id)
        if existing:
            return existing.state
        capability = self.capabilities.get(envelope.capability)
        if capability is None:
            raise UnknownCapability(envelope.capability)
        data = capability.input_model.model_validate(envelope.input)  # ValidationError -> 422

        state = TaskState(
            task_id=envelope.task_id, capability=envelope.capability, status=TaskStatus.QUEUED
        )
        task = _Task(envelope=envelope, state=state)
        self._tasks[envelope.task_id] = task
        task.aio_task = asyncio.create_task(
            self._run(task, capability, data), name=f"task:{envelope.task_id}"
        )
        self._evict()
        return state

    def get(self, task_id: str) -> TaskState | None:
        task = self._tasks.get(task_id)
        return task.state if task else None

    def cancel(self, task_id: str) -> TaskState | None:
        task = self._tasks.get(task_id)
        if task is None:
            return None
        if not task.state.status.terminal:
            task.cancel_event.set()
            if task.aio_task and not task.aio_task.done():
                task.aio_task.cancel()
        return task.state

    async def shutdown(self) -> None:
        pending = [t.aio_task for t in self._tasks.values() if t.aio_task and not t.aio_task.done()]
        for aio in pending:
            aio.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        await self.sink.close()

    # ---- internals --------------------------------------------------------------------------

    async def _run(self, task: _Task, capability: Capability, data: BaseModel) -> None:
        state, tid = task.state, task.envelope.task_id
        try:
            async with self._semaphores[capability.name]:
                state.status, state.started_at = TaskStatus.RUNNING, utcnow()
                await self._emit(
                    task, TaskEvent(task_id=tid, type="progress", progress=0.0, message="started")
                )
                ctx = TaskContext(task, self)
                result = await capability.handler(ctx, data)
                if capability.output_model and not isinstance(result, capability.output_model):
                    result = capability.output_model.model_validate(result)
                state.output, state.progress = _dump(result), 1.0
                await self._finish(
                    task,
                    TaskStatus.SUCCEEDED,
                    TaskEvent(task_id=tid, type="succeeded", progress=1.0, output=state.output),
                )
        except (asyncio.CancelledError, TaskCancelled):
            await self._finish(task, TaskStatus.CANCELLED, TaskEvent(task_id=tid, type="cancelled"))
        except AgentTaskError as exc:
            error = TaskError(code=exc.code, message=exc.message, retryable=exc.retryable)
            state.error = error
            await self._finish(
                task, TaskStatus.FAILED, TaskEvent(task_id=tid, type="failed", error=error)
            )
        except Exception as exc:  # noqa: BLE001 - a task must never crash the service
            log.exception("task %s (%s) crashed", tid, capability.name)
            error = TaskError(code="internal_error", message=str(exc) or type(exc).__name__)
            state.error = error
            await self._finish(
                task, TaskStatus.FAILED, TaskEvent(task_id=tid, type="failed", error=error)
            )

    async def _finish(self, task: _Task, status: TaskStatus, event: TaskEvent) -> None:
        task.state.status, task.state.finished_at = status, utcnow()
        # A cancelled asyncio task would abort the awaited delivery; shield it.
        await asyncio.shield(self._emit(task, event))

    async def _emit(self, task: _Task, event: TaskEvent) -> None:
        url = task.envelope.callback_url
        if not url:
            return
        try:
            await self.sink.send(url, event)
        except Exception:  # noqa: BLE001 - delivery problems must not fail the task
            log.exception("event delivery crashed for task %s", event.task_id)

    def _evict(self) -> None:
        finished = [tid for tid, t in self._tasks.items() if t.state.status.terminal]
        for tid in finished[: max(0, len(finished) - self._max_finished)]:
            del self._tasks[tid]
