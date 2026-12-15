import json

import httpx
import pytest
from django.contrib.auth import get_user_model
from org.models import AgentService, Capability, Department
from rest_framework.test import APIClient
from stensor_contracts import TaskEvent
from workflows import engine
from workflows.agent_client import AgentClient

TOKENS = {"planner": "planner-token-0123456789abcdef", "producer": "producer-token-0123456789abcdef"}


@pytest.fixture(autouse=True)
def service_tokens(settings):
    """Each fake agent gets its own token, like in production."""
    settings.AGENT_SERVICES = {
        slug: {"department": "marketing", "url": f"http://{slug}", "token": token, "token_env": "X"}
        for slug, token in TOKENS.items()
    }
    return TOKENS


@pytest.fixture(autouse=True)
def storage_root(settings, tmp_path):
    settings.STORAGE_ROOT = tmp_path / "storage"
    settings.STORAGE_ROOT.mkdir()
    settings.BACKEND_INTERNAL_URL = "http://backend:8000"
    return settings.STORAGE_ROOT


def make_user(username: str, *roles: str):
    """A user holding ``roles`` (``member``/``reviewer``) in the marketing department."""
    from django.contrib.auth.models import Group
    from org.permissions import group_name

    user = get_user_model().objects.create_user(username, password="pw")
    for role in roles:
        user.groups.add(Group.objects.get_or_create(name=group_name("marketing", role))[0])
    return user


@pytest.fixture
def user(db):
    return make_user("tester", "member", "reviewer")


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def agents(db):
    """Planner + producer registered with the capabilities the marketing workflow uses."""
    dept = Department.objects.create(slug="marketing", name="Marketing")
    planner = AgentService.objects.create(
        slug="planner", department=dept, base_url="http://planner"
    )
    producer = AgentService.objects.create(
        slug="producer", department=dept, base_url="http://producer"
    )
    for name, agent, limit in [
        ("marketing.research", planner, 2),
        ("marketing.plan", planner, 2),
        ("marketing.produce_video", producer, 2),
        ("marketing.format.analyze_sample", producer, 1),
        ("marketing.format.draft", producer, 1),
    ]:
        Capability.objects.create(name=name, agent=agent, manifest_concurrency=limit)
    return {"planner": planner, "producer": producer}


def emit(task, type_, **kwargs):
    """Simulate an agent callback for a task."""
    return engine.apply_event(task.id, TaskEvent(task_id=str(task.id), type=type_, **kwargs))


def make_variant(title="World model là gì"):
    return {
        "angle": "Góc nhìn mới",
        "title": title,
        "hook": "Bạn có biết AI đang học thế giới?",
        "captions": [
            {"platform": p, "caption": f"Caption {p} đủ dài để hợp lệ nhé", "hashtags": ["ai", "#tech"]}
            for p in ("tiktok", "reels", "shorts")
        ],
        "whyItWorks": "Dễ hiểu, gần gũi.",
        "estDurationSec": 60,
        "outline": [
            {"label": f"Ch {i}", "narration": "x" * 45, "visualIdea": "hình minh hoạ"}
            for i in range(4)
        ],
    }


class FakeAgents:
    """httpx transport that plays the role of every agent service and records requests."""

    def __init__(self):
        self.submitted: list[dict] = []
        self.cancelled: list[str] = []
        self.known: dict[str, dict] = {}
        self.fail_with: int | None = None  # status code to answer submits with
        self.tokens: list[tuple[str, str | None]] = []  # (host, Authorization) per request

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.tokens.append((request.url.host, request.headers.get("Authorization")))
        if request.method == "POST" and path == "/v1/tasks":
            if self.fail_with:
                return httpx.Response(self.fail_with, text="boom")
            body = json.loads(request.content)
            self.submitted.append({**body, "_host": request.url.host})
            self.known[body["task_id"]] = {"status": "running"}
            return httpx.Response(
                202, json=self._state(body["task_id"], "queued", body["capability"])
            )
        task_id = path.split("/")[3] if path.startswith("/v1/tasks/") else ""
        if request.method == "POST" and path.endswith("/cancel"):
            self.cancelled.append(task_id)
            return httpx.Response(200, json=self._state(task_id, "running", "x"))
        if request.method == "GET" and task_id:
            state = self.known.get(task_id)
            if state is None:
                return httpx.Response(404)
            return httpx.Response(200, json={**self._state(task_id, state["status"], "x"), **state})
        return httpx.Response(404)

    @staticmethod
    def _state(task_id, status, capability):
        return {"task_id": task_id, "capability": capability, "status": status, "progress": 0}


@pytest.fixture
def fake_agents():
    return FakeAgents()


@pytest.fixture
def orchestrator(agents, fake_agents):
    from workflows.orchestrator import Orchestrator

    return Orchestrator(AgentClient(transport=httpx.MockTransport(fake_agents)))
