"""Result handlers: how a department reacts to task events.

A department registers a handler once and refers to it by name when enqueuing tasks::

    @task_handler("marketing.plan")
    def on_plan(task: TaskRun, event: TaskEvent) -> None: ...

Handlers are called inside the transaction that records the event, for progress events and
for every terminal event. They must be idempotent.
"""

from collections.abc import Callable

from stensor_contracts import TaskEvent

from .models import TaskRun

Handler = Callable[[TaskRun, TaskEvent], None]
_HANDLERS: dict[str, Handler] = {}


def task_handler(name: str) -> Callable[[Handler], Handler]:
    def register(fn: Handler) -> Handler:
        if name in _HANDLERS and _HANDLERS[name] is not fn:
            raise ValueError(f"handler registered twice: {name}")
        _HANDLERS[name] = fn
        return fn

    return register


def get_handler(name: str) -> Handler | None:
    return _HANDLERS.get(name)
