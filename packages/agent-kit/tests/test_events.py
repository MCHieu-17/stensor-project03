import httpx
from stensor_agent_kit import HttpEventSink
from stensor_contracts import TaskEvent


def sink_with(handler, **kw):
    return HttpEventSink("tok", backoff=0, transport=httpx.MockTransport(handler), **kw)


async def test_terminal_event_is_retried_until_success():
    calls = []

    def handler(request):
        calls.append(request.headers["authorization"])
        return httpx.Response(503 if len(calls) < 3 else 200)

    sink = sink_with(handler)
    await sink.send("http://b/cb", TaskEvent(task_id="t", type="succeeded", output={}))
    assert len(calls) == 3 and calls[0] == "Bearer tok"


async def test_progress_event_is_single_attempt():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(500)

    await sink_with(handler).send(
        "http://b/cb", TaskEvent(task_id="t", type="progress", progress=0.1)
    )
    assert len(calls) == 1


async def test_client_error_is_not_retried():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(400)

    await sink_with(handler).send("http://b/cb", TaskEvent(task_id="t", type="failed"))
    assert len(calls) == 1
