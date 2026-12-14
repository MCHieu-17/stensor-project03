"""HTTP client the orchestrator uses to talk to agent services."""

import httpx
from django.conf import settings
from stensor_contracts import TaskState


class AgentUnavailable(Exception):
    """The agent could not be reached (network error or 5xx)."""


class AgentRejected(Exception):
    """The agent refused the task (4xx), e.g. unknown capability or invalid input."""


class AgentClient:
    def __init__(
        self, *, token: str | None = None, transport: httpx.BaseTransport | None = None
    ) -> None:
        self._client = httpx.Client(
            timeout=15,
            headers={"Authorization": f"Bearer {token or settings.INTERNAL_TOKEN}"},
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def _request(self, method: str, url: str, **kwargs) -> httpx.Response:
        try:
            response = self._client.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise AgentUnavailable(str(exc)) from exc
        if response.status_code >= 500:
            raise AgentUnavailable(f"{response.status_code}: {response.text[:200]}")
        return response

    def submit(self, base_url: str, envelope: dict) -> TaskState:
        response = self._request("POST", f"{base_url}/v1/tasks", json=envelope)
        if response.status_code >= 400:
            raise AgentRejected(f"{response.status_code}: {response.text[:300]}")
        return TaskState.model_validate(response.json())

    def get(self, base_url: str, task_id: str) -> TaskState | None:
        """``None`` when the agent does not know the task (e.g. it restarted)."""
        response = self._request("GET", f"{base_url}/v1/tasks/{task_id}")
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return TaskState.model_validate(response.json())

    def cancel(self, base_url: str, task_id: str) -> None:
        self._request("POST", f"{base_url}/v1/tasks/{task_id}/cancel")
