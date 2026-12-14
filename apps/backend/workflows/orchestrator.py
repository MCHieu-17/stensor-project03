"""Orchestrator: dispatches queued tasks to agents and reconciles lost tasks.

Single loop, no broker: Postgres is the queue (``FOR UPDATE SKIP LOCKED``), so several
orchestrator processes may run safely.
"""

import logging
from collections import Counter
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from org.models import Capability
from stensor_contracts import TaskError, TaskEvent, TaskState, TaskStatus

from .agent_client import AgentClient, AgentRejected, AgentUnavailable
from .engine import apply_event
from .models import TaskRun

log = logging.getLogger(__name__)

# After a failed dispatch wait this long (x attempt number) before trying again.
RETRY_BACKOFF = timedelta(seconds=5)


def callback_url(task: TaskRun) -> str:
    return f"{settings.BACKEND_INTERNAL_URL.rstrip('/')}/internal/v1/tasks/{task.id}/events"


class Orchestrator:
    def __init__(self, client: AgentClient) -> None:
        self.client = client

    def tick(self) -> dict[str, int]:
        """One pass. Returns counters (useful for logs and tests)."""
        stats = Counter()
        stats["cancelled"] += self._handle_cancellations()
        stats["dispatched"] += self._dispatch_queued()
        stats["reconciled"] += self._reconcile_stale()
        return dict(stats)

    # ---- dispatch ---------------------------------------------------------------------------

    def _dispatch_queued(self) -> int:
        now = timezone.now()
        queued = (
            TaskRun.objects.filter(status=TaskRun.Status.QUEUED, cancel_requested=False)
            .filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now))
            .values_list("capability", flat=True)
            .distinct()
        )
        count = 0
        for name in queued:
            capability = Capability.objects.select_related("agent").filter(name=name).first()
            if capability is None or not capability.agent.enabled:
                continue  # waits until the agent registers / is enabled
            count += self._dispatch_capability(capability, now)
        return count

    def _dispatch_capability(self, capability: Capability, now) -> int:
        with transaction.atomic():
            active = TaskRun.objects.filter(
                capability=capability.name, status__in=TaskRun.ACTIVE
            ).count()
            slots = capability.max_concurrency - active
            if slots <= 0:
                return 0
            tasks = list(
                TaskRun.objects.select_for_update(skip_locked=True)
                .filter(
                    status=TaskRun.Status.QUEUED,
                    capability=capability.name,
                    cancel_requested=False,
                )
                .filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now))
                .order_by("created_at")[:slots]
            )
            for task in tasks:
                task.status = TaskRun.Status.DISPATCHED
                task.attempts += 1
                task.dispatched_at = task.heartbeat_at = now
                task.save(
                    update_fields=[
                        "status",
                        "attempts",
                        "dispatched_at",
                        "heartbeat_at",
                        "updated_at",
                    ]
                )
        # Network calls happen after the commit so row locks are never held across HTTP.
        for task in tasks:
            self._send(capability, task)
        return len(tasks)

    def _send(self, capability: Capability, task: TaskRun) -> None:
        envelope = {
            "task_id": str(task.id),
            "capability": task.capability,
            "input": task.input,
            "callback_url": callback_url(task),
            "storage_prefix": task.storage_prefix,
        }
        try:
            self.client.submit(capability.agent.base_url, envelope)
        except AgentRejected as exc:
            self._fail(task, "rejected", str(exc))
        except AgentUnavailable as exc:
            if task.attempts >= settings.TASK_MAX_ATTEMPTS:
                self._fail(task, "agent_unavailable", str(exc))
            else:
                self._requeue(
                    task, f"agent_unavailable: {exc}"[:300], RETRY_BACKOFF * task.attempts
                )

    # ---- failure helpers --------------------------------------------------------------------

    def _fail(self, task: TaskRun, code: str, message: str) -> None:
        event = TaskEvent(
            task_id=str(task.id), type="failed", error=TaskError(code=code, message=message[:500])
        )
        apply_event(task.id, event)

    def _requeue(self, task: TaskRun, message: str, delay: timedelta) -> None:
        TaskRun.objects.filter(pk=task.pk, status__in=TaskRun.ACTIVE).update(
            status=TaskRun.Status.QUEUED,
            message=message,
            next_attempt_at=timezone.now() + delay,
        )

    # ---- cancellation -----------------------------------------------------------------------

    def _handle_cancellations(self) -> int:
        count = 0
        for task in TaskRun.objects.filter(
            cancel_requested=True, status=TaskRun.Status.QUEUED
        ):  # never reached an agent: just drop it
            apply_event(task.id, TaskEvent(task_id=str(task.id), type="cancelled"))
            count += 1
        for task in TaskRun.objects.filter(
            cancel_requested=True, cancel_sent=False, status__in=TaskRun.ACTIVE
        ):
            capability = (
                Capability.objects.select_related("agent").filter(name=task.capability).first()
            )
            if capability is None:
                continue
            try:
                self.client.cancel(capability.agent.base_url, str(task.id))
                TaskRun.objects.filter(pk=task.pk).update(cancel_sent=True)
                count += 1
            except AgentUnavailable:
                log.warning("cancel for %s not delivered; will retry", task.id)
        return count

    # ---- reconciliation ---------------------------------------------------------------------

    def _reconcile_stale(self) -> int:
        """Tasks that stopped sending events: ask the agent what happened to them."""
        threshold = timezone.now() - timedelta(seconds=settings.TASK_STALE_SECONDS)
        count = 0
        for task in TaskRun.objects.filter(status__in=TaskRun.ACTIVE, heartbeat_at__lt=threshold):
            capability = (
                Capability.objects.select_related("agent").filter(name=task.capability).first()
            )
            if capability is None:
                continue
            try:
                state = self.client.get(capability.agent.base_url, str(task.id))
            except AgentUnavailable:
                # Agent down: give it five stale periods before re-dispatching elsewhere.
                if task.heartbeat_at < timezone.now() - 5 * timedelta(
                    seconds=settings.TASK_STALE_SECONDS
                ):
                    self._retry_or_fail(task)
                    count += 1
                continue
            if state is None:  # agent restarted and forgot the task
                self._retry_or_fail(task)
            else:
                self._absorb_state(task, state)
            count += 1
        return count

    def _retry_or_fail(self, task: TaskRun) -> None:
        if task.attempts >= settings.TASK_MAX_ATTEMPTS:
            self._fail(task, "lost", "Agent không còn nhớ tác vụ này sau nhiều lần thử.")
        else:
            self._requeue(task, "Agent mất tác vụ, đưa lại vào hàng đợi.", timedelta(0))

    def _absorb_state(self, task: TaskRun, state: TaskState) -> None:
        tid = str(task.id)
        if state.status == TaskStatus.SUCCEEDED:
            event = TaskEvent(task_id=tid, type="succeeded", progress=1.0, output=state.output)
        elif state.status == TaskStatus.FAILED:
            event = TaskEvent(task_id=tid, type="failed", error=state.error)
        elif state.status == TaskStatus.CANCELLED:
            event = TaskEvent(task_id=tid, type="cancelled")
        else:  # still alive: refresh the heartbeat
            TaskRun.objects.filter(pk=task.pk).update(heartbeat_at=timezone.now())
            return
        apply_event(task.id, event)
