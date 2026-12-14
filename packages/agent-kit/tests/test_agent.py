import asyncio

import httpx
from conftest import AUTH


def envelope(task_id="t1", **input_):
    return {
        "task_id": task_id,
        "capability": "demo.echo",
        "input": {"message": "hi", **input_},
        "callback_url": "http://backend/cb",
    }


async def wait_status(client, task_id, *statuses, timeout=3.0):
    async with asyncio.timeout(timeout):
        while True:
            state = (await client.get(f"/v1/tasks/{task_id}")).json()
            if state["status"] in statuses:
                return state
            await asyncio.sleep(0.01)


async def test_health_and_manifest(client):
    assert (await client.get("/health")).json() == {"status": "ok", "name": "echo"}
    manifest = (await client.get("/manifest")).json()
    cap = manifest["capabilities"][0]
    assert cap["name"] == "demo.echo" and cap["max_concurrency"] == 2
    assert "message" in cap["input_schema"]["properties"]
    assert "echoed" in cap["output_schema"]["properties"]


async def test_tasks_require_token(client):
    anon = httpx.AsyncClient(transport=client._transport, base_url="http://agent")
    assert (await anon.post("/v1/tasks", json=envelope())).status_code == 401
    assert (await anon.get("/health")).status_code == 200


async def test_task_succeeds_and_emits_events(client, sink):
    response = await client.post("/v1/tasks", json=envelope(steps=2))
    assert response.status_code == 202
    state = await wait_status(client, "t1", "succeeded")
    assert state["output"] == {"echoed": "hi"} and state["progress"] == 1.0
    types = sink.types("t1")
    assert types[0] == "progress" and types[-1] == "succeeded"
    assert sink.events[-1].output == {"echoed": "hi"}


async def test_submit_is_idempotent(client, sink):
    first = (await client.post("/v1/tasks", json=envelope())).json()
    second = (await client.post("/v1/tasks", json=envelope())).json()
    assert first["task_id"] == second["task_id"]
    await wait_status(client, "t1", "succeeded")
    assert sink.types("t1").count("succeeded") == 1


async def test_unknown_capability_and_bad_input(client):
    bad_cap = {**envelope(), "capability": "demo.nope"}
    assert (await client.post("/v1/tasks", json=bad_cap)).status_code == 404
    bad_input = {**envelope(), "input": {"steps": 2}}
    assert (await client.post("/v1/tasks", json=bad_input)).status_code == 422
    assert (await client.get("/v1/tasks/missing")).status_code == 404


async def test_failure_reports_structured_error(client, sink):
    await client.post("/v1/tasks", json=envelope(fail=True))
    state = await wait_status(client, "t1", "failed")
    assert state["error"] == {
        "code": "echo_failed",
        "message": "requested failure",
        "retryable": True,
    }
    assert sink.events[-1].type == "failed" and sink.events[-1].error.code == "echo_failed"


async def test_cancel_running_task(client, sink):
    await client.post("/v1/tasks", json=envelope(steps=50, delay=0.05))
    await wait_status(client, "t1", "running")
    assert (await client.post("/v1/tasks/t1/cancel")).status_code == 200
    state = await wait_status(client, "t1", "cancelled")
    assert state["finished_at"] and sink.events[-1].type == "cancelled"


async def test_concurrency_limit_per_capability(client):
    for i in range(3):
        await client.post("/v1/tasks", json=envelope(f"c{i}", steps=1, delay=0.2))
    await asyncio.sleep(0.05)
    statuses = [(await client.get(f"/v1/tasks/c{i}")).json()["status"] for i in range(3)]
    assert sorted(statuses) == ["queued", "running", "running"]
    for i in range(3):
        await wait_status(client, f"c{i}", "succeeded")


def test_auth_header_constant():
    assert AUTH["Authorization"] == "Bearer test-token"


def test_settings_refuse_weak_tokens_when_secrets_are_required():
    import pytest
    from pydantic import ValidationError
    from stensor_agent_kit import AgentSettings

    assert AgentSettings(internal_token="dev-internal-token").internal_token  # local dev is fine
    for weak in ["dev-internal-token", "change-me", "short"]:
        with pytest.raises(ValidationError, match="INTERNAL_TOKEN"):
            AgentSettings(internal_token=weak, require_secrets=True)
    assert AgentSettings(internal_token="x" * 32, require_secrets=True)


def test_get_settings_error_never_echoes_the_token(monkeypatch):
    import pytest
    from stensor_agent_kit import settings as mod

    monkeypatch.setenv("INTERNAL_TOKEN", "secret-but-too-short")
    monkeypatch.setenv("REQUIRE_SECRETS", "1")
    mod.get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError) as info:
            mod.get_settings()
        assert "INTERNAL_TOKEN" in str(info.value)
        assert "secret-but-too-short" not in str(info.value)
        assert info.value.__cause__ is None and info.value.__suppress_context__
    finally:
        mod.get_settings.cache_clear()


def test_build_app_runs_the_services_own_lifespan(tmp_path):
    from contextlib import asynccontextmanager

    from fastapi.testclient import TestClient
    from pydantic import BaseModel
    from stensor_agent_kit import Agent, AgentSettings

    class In(BaseModel):
        pass

    seen = []

    @asynccontextmanager
    async def lifespan(app):
        seen.append("start")
        yield
        seen.append("stop")

    agent = Agent(name="t", department="tools")

    @agent.capability("tools.noop", input_model=In)
    async def noop(ctx, data):
        return None

    settings = AgentSettings(internal_token="x" * 32, storage_root=tmp_path)
    with TestClient(agent.build_app(settings=settings, lifespan=lifespan)) as client:
        assert client.get("/health").status_code == 200
        assert seen == ["start"]
    assert seen == ["start", "stop"]
