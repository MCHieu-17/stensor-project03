"""HTTP client the orchestrator uses to talk to agent services (each with its own token)."""

from collections.abc import Callable

import httpx
from org.models import AgentService
from stensor_contracts import TaskState


class AgentUnavailable(Exception):
    """The agent could not be reached (network error or 5xx)."""


class AgentRejected(Exception):
    """The agent refused the task (4xx), e.g. unknown capability or invalid input."""


class AgentClient:
    def __init__(
        self,
        *,
        token_for: Callable[[str], str] | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if token_for is None:
            from org.registry import agent_token as token_for
        self._token_for = token_for
        self._client = httpx.Client(timeout=15, transport=transport)

    def close(self) -> None:
        self._client.close()

    def _request(self, agent: AgentService, method: str, path: str, **kwargs) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self._token_for(agent.slug)}"}
        try:
            response = self._client.request(
                method, f"{agent.base_url}{path}", headers=headers, **kwargs
            )
        except httpx.HTTPError as exc:
            raise AgentUnavailable(str(exc)) from exc
        if response.status_code >= 500:
            raise AgentUnavailable(f"{response.status_code}: {response.text[:200]}")
        return response

    def submit(self, agent: AgentService, envelope: dict) -> TaskState:
        response = self._request(agent, "POST", "/v1/tasks", json=envelope)
        if response.status_code >= 400:
            raise AgentRejected(f"{response.status_code}: {response.text[:300]}")
        return TaskState.model_validate(response.json())

    def get(self, agent: AgentService, task_id: str) -> TaskState | None:
        """``None`` when the agent does not know the task (e.g. it restarted)."""
        response = self._request(agent, "GET", f"/v1/tasks/{task_id}")
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return TaskState.model_validate(response.json())

    def cancel(self, agent: AgentService, task_id: str) -> None:
        self._request(agent, "POST", f"/v1/tasks/{task_id}/cancel")
