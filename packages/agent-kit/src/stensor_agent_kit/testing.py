"""Test helpers: in-memory event sink and a reference ``echo`` agent."""

from __future__ import annotations

import asyncio

from pydantic import BaseModel
from stensor_contracts import TaskEvent

from .agent import Agent
from .runner import AgentTaskError, TaskContext


class ListSink:
    """Collects events in memory instead of POSTing them."""

    def __init__(self) -> None:
        self.events: list[TaskEvent] = []

    async def send(self, url: str, event: TaskEvent) -> None:
        self.events.append(event)

    async def close(self) -> None:
        return None

    def types(self, task_id: str | None = None) -> list[str]:
        return [e.type for e in self.events if task_id in (None, e.task_id)]


class EchoIn(BaseModel):
    message: str
    steps: int = 2
    delay: float = 0.0
    fail: bool = False


class EchoOut(BaseModel):
    echoed: str


def make_echo_agent() -> Agent:
    """Smallest possible agent; also the template shown in ``docs/adding-an-agent.md``."""
    agent = Agent(name="echo", department="demo")

    @agent.capability("demo.echo", input_model=EchoIn, output_model=EchoOut, max_concurrency=2)
    async def echo(ctx: TaskContext, data: EchoIn) -> EchoOut:
        """Repeat the message, reporting progress."""
        for i in range(data.steps):
            ctx.check_cancelled()
            await asyncio.sleep(data.delay)
            await ctx.progress((i + 1) / data.steps, f"step {i + 1}")
        if data.fail:
            raise AgentTaskError("echo_failed", "requested failure", retryable=True)
        return EchoOut(echoed=data.message)

    return agent
