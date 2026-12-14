from datetime import timedelta

import pytest
from django.utils import timezone
from workflows import engine
from workflows.models import TaskLog, TaskRun
from workflows.registry import task_handler

from tests.conftest import emit

pytestmark = pytest.mark.django_db
SEEN: list[tuple[str, str]] = []


@task_handler("test.record")
def _record(task, event):
    SEEN.append((str(task.id), event.type))


def make_task(capability="marketing.plan", **kw):
    return engine.enqueue(capability, {"a": 1}, handler="test.record", **kw)


def test_apply_event_lifecycle_and_idempotency():
    SEEN.clear()
    task = make_task()
    emit(task, "progress", progress=0.4, message="halfway")
    task.refresh_from_db()
    assert (task.status, task.progress, task.message) == ("running", 0.4, "halfway")
    emit(task, "log", message="hello")
    assert TaskLog.objects.filter(task=task, message="hello").count() == 1
    emit(task, "succeeded", output={"ok": True})
    task.refresh_from_db()
    assert task.status == "succeeded" and task.output == {"ok": True} and task.finished_at
    emit(task, "failed")  # late duplicate must be ignored
    task.refresh_from_db()
    assert task.status == "succeeded"
    assert [t for _, t in SEEN] == ["progress", "succeeded"]


def test_internal_events_endpoint_requires_the_owning_agents_token(
    client, agents, service_tokens
):
    task = make_task("marketing.plan")  # owned by the planner
    url = f"/internal/v1/tasks/{task.id}/events"
    body = {"type": "progress", "progress": 0.5}

    def post(token=None):
        auth = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return client.post(url, body, content_type="application/json", **auth).status_code

    assert post() == 401
    assert post("dev-internal-token") == 401
    assert post(service_tokens["producer"]) == 403  # valid service, wrong task owner
    assert post(service_tokens["planner"]) == 204
    task.refresh_from_db()
    assert task.progress == 0.5


def test_orchestrator_calls_each_agent_with_its_own_token(orchestrator, fake_agents, service_tokens):
    make_task("marketing.plan")
    make_task("marketing.produce_video")
    orchestrator.tick()
    assert sorted(fake_agents.tokens) == [
        ("planner", f"Bearer {service_tokens['planner']}"),
        ("producer", f"Bearer {service_tokens['producer']}"),
    ]


def test_dispatch_respects_capability_concurrency(orchestrator, fake_agents):
    tasks = [make_task("marketing.plan") for _ in range(3)]  # limit is 2
    assert orchestrator.tick()["dispatched"] == 2
    assert len(fake_agents.submitted) == 2
    envelope = fake_agents.submitted[0]
    assert (
        envelope["callback_url"]
        == f"http://backend:8000/internal/v1/tasks/{envelope['task_id']}/events"
    )
    assert envelope["_host"] == "planner"
    assert orchestrator.tick()["dispatched"] == 0  # no free slot
    emit(tasks[0], "succeeded", output={})
    assert orchestrator.tick()["dispatched"] == 1  # slot freed -> third task goes


def test_unavailable_agent_requeues_then_fails(orchestrator, fake_agents, settings):
    settings.TASK_MAX_ATTEMPTS = 2
    task = make_task()
    fake_agents.fail_with = 503
    orchestrator.tick()
    task.refresh_from_db()
    assert task.status == "queued" and task.attempts == 1 and task.next_attempt_at > timezone.now()
    TaskRun.objects.filter(pk=task.pk).update(next_attempt_at=timezone.now() - timedelta(seconds=1))
    orchestrator.tick()
    task.refresh_from_db()
    assert task.status == "failed" and task.error["code"] == "agent_unavailable"


def test_rejected_task_fails_immediately(orchestrator, fake_agents):
    task = make_task()
    fake_agents.fail_with = 422
    orchestrator.tick()
    task.refresh_from_db()
    assert task.status == "failed" and task.error["code"] == "rejected"


def _make_stale(task):
    TaskRun.objects.filter(pk=task.pk).update(heartbeat_at=timezone.now() - timedelta(hours=1))


def test_stale_task_forgotten_by_agent_is_redispatched(orchestrator, fake_agents):
    task = make_task()
    orchestrator.tick()
    fake_agents.known.clear()  # agent restarted
    _make_stale(task)
    orchestrator.tick()
    task.refresh_from_db()
    assert task.status in ("queued", "dispatched") and task.attempts >= 1
    assert len(fake_agents.submitted) == 2 or task.status == "queued"


def test_stale_task_finished_on_agent_is_absorbed(orchestrator, fake_agents):
    task = make_task()
    orchestrator.tick()
    fake_agents.known[str(task.id)] = {"status": "succeeded", "output": {"done": 1}}
    _make_stale(task)
    orchestrator.tick()
    task.refresh_from_db()
    assert task.status == "succeeded" and task.output == {"done": 1}


def test_cancel_queued_and_running(orchestrator, fake_agents):
    queued = make_task("marketing.plan")
    engine.request_cancel(queued.id)
    orchestrator.tick()
    queued.refresh_from_db()
    assert queued.status == "cancelled"

    running = make_task("marketing.plan")
    orchestrator.tick()
    engine.request_cancel(running.id)
    orchestrator.tick()
    assert fake_agents.cancelled == [str(running.id)]
    emit(running, "cancelled")  # agent confirms
    running.refresh_from_db()
    assert running.status == "cancelled"


def test_sync_mirrors_manifest_and_refuses_other_protocol_versions(agents):
    import httpx
    from org import registry
    from org.models import Capability

    planner = agents["planner"]
    manifest = {
        "name": "planner", "department": "marketing", "version": "1.2.0", "protocol_version": "1",
        "capabilities": [{"name": "marketing.plan", "max_concurrency": 3}],
    }  # fmt: skip

    def client() -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=manifest)))

    assert registry.sync_agent(planner, client()) is None
    assert list(planner.capabilities.values_list("name", "manifest_concurrency")) == [
        ("marketing.plan", 3)
    ]  # marketing.research disappeared from the manifest, so it is gone too

    manifest["protocol_version"] = "2"
    error = registry.sync_agent(planner, client())
    assert error and "v2" in error
    assert not Capability.objects.filter(agent=planner).exists()  # nothing gets dispatched to it
