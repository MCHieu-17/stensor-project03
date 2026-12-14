import asyncio

import httpx
import pytest
from stensor_agent_kit import AgentTaskError, TaskCancelled, ToolClient


class FakeTool:
    """A scripted tool service: state sequence per task, records cancels."""

    def __init__(self, states):
        self.states, self.cancelled, self.polls = list(states), [], 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "POST" and path == "/v1/tasks":
            return httpx.Response(202, json={"status": "queued"})
        if path.endswith("/cancel"):
            self.cancelled.append(path)
            return httpx.Response(200, json={})
        self.polls += 1
        return httpx.Response(200, json=self.states.pop(0) if len(self.states) > 1 else self.states[0])


def client(handler) -> ToolClient:
    return ToolClient(
        "http://tool", "tok", poll_interval=0.001, transport=httpx.MockTransport(handler)
    )


async def test_returns_output_and_reports_progress():
    seen = []
    tool = FakeTool(
        [
            {"status": "running", "progress": 0.3, "message": "a"},
            {"status": "running", "progress": 0.3},
            {"status": "succeeded", "progress": 1, "output": {"file": "x.mp4"}},
        ]
    )
    out = await client(tool).run(
        "tools.render.video", {"a": 1}, on_progress=lambda p, m: seen.append((p, m))
    )
    assert out == {"file": "x.mp4"} and seen == [(0.3, "a"), (1.0, None)]


async def test_failed_tool_raises_structured_error():
    tool = FakeTool(
        [{"status": "failed", "error": {"code": "unreadable_media", "message": "hỏng", "retryable": True}}]
    )
    with pytest.raises(AgentTaskError) as err:
        await client(tool).run("tools.media.inspect", {})
    assert (err.value.code, err.value.message, err.value.retryable) == ("unreadable_media", "hỏng", True)


async def test_rejected_submission_and_unreachable_service():
    reject = client(lambda r: httpx.Response(422, text="bad input"))
    with pytest.raises(AgentTaskError, match="từ chối") as err:
        await reject.run("x.y", {})
    assert not err.value.retryable

    def down(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(AgentTaskError) as err2:
        await client(down).run("x.y", {})
    assert err2.value.code == "tool_unavailable" and err2.value.retryable


async def test_poll_errors_are_tolerated_then_fatal():
    calls = {"n": 0}

    def flaky(request):
        if request.method == "POST":
            return httpx.Response(202, json={})
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.ReadTimeout("slow")
        return httpx.Response(200, json={"status": "succeeded", "output": {"ok": 1}})

    assert await client(flaky).run("x.y", {}) == {"ok": 1}

    def dead(request):
        if request.method == "POST":
            return httpx.Response(202, json={})
        raise httpx.ReadTimeout("slow")

    c = ToolClient("http://t", "t", poll_interval=0.001, max_poll_errors=3, transport=httpx.MockTransport(dead))
    with pytest.raises(AgentTaskError, match="Mất kết nối"):
        await c.run("x.y", {})


async def test_cancelling_the_caller_cancels_the_tool():
    tool = FakeTool([{"status": "running", "progress": 0.1}])
    task = asyncio.create_task(client(tool).run("tools.render.video", {}))
    await asyncio.sleep(0.02)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert len(tool.cancelled) == 1


async def test_ctx_cancelled_flag_raises_task_cancelled():
    class Ctx:
        cancelled = True

    tool = FakeTool([{"status": "running"}])
    with pytest.raises(TaskCancelled):
        await client(tool).run("x.y", {}, ctx=Ctx())  # type: ignore[arg-type]
    assert len(tool.cancelled) == 1
