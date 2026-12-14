"""``Agent``: declare capabilities, get a FastAPI app that follows the Agent Contract."""
# NOTE: no `from __future__ import annotations` here: FastAPI must resolve the locally defined
# `Annotated[...]` dependency aliases inside build_app().

import secrets
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ValidationError
from stensor_contracts import AgentManifest, CapabilityInfo, TaskEnvelope, TaskState

from .events import EventSink, HttpEventSink
from .runner import Capability, TaskContext, TaskRunner, UnknownCapability
from .settings import AgentSettings, get_settings
from .storage import Storage

Handler = Callable[[TaskContext, Any], Awaitable[Any]]


class Agent:
    """
    >>> agent = Agent(name="marketing-planner", department="marketing")
    >>> @agent.capability("marketing.plan", input_model=PlanInput, output_model=PlanOutput)
    ... async def plan(ctx, data): ...
    >>> app = agent.build_app()
    """

    def __init__(self, *, name: str, department: str, version: str = "0.1.0") -> None:
        self.name, self.department, self.version = name, department, version
        self._capabilities: dict[str, Capability] = {}

    def capability(
        self,
        name: str,
        *,
        input_model: type[BaseModel],
        output_model: type[BaseModel] | None = None,
        description: str = "",
        max_concurrency: int = 1,
    ) -> Callable[[Handler], Handler]:
        def register(handler: Handler) -> Handler:
            if name in self._capabilities:
                raise ValueError(f"capability registered twice: {name}")
            self._capabilities[name] = Capability(
                name=name,
                handler=handler,
                input_model=input_model,
                output_model=output_model,
                description=description or (handler.__doc__ or "").strip(),
                max_concurrency=max_concurrency,
            )
            return handler

        return register

    def manifest(self) -> AgentManifest:
        return AgentManifest(
            name=self.name,
            department=self.department,
            version=self.version,
            capabilities=[
                CapabilityInfo(
                    name=cap.name,
                    description=cap.description,
                    max_concurrency=cap.max_concurrency,
                    input_schema=cap.input_model.model_json_schema(by_alias=True),
                    output_schema=cap.output_model.model_json_schema(by_alias=True)
                    if cap.output_model
                    else {},
                )
                for cap in self._capabilities.values()
            ],
        )

    def build_app(
        self,
        *,
        settings: AgentSettings | None = None,
        sink: EventSink | None = None,
        lifespan: Callable[[FastAPI], AbstractAsyncContextManager[None]] | None = None,
    ) -> FastAPI:
        """``lifespan``: the service's own startup/shutdown, run inside the task runner's."""
        settings = settings or get_settings()
        manifest = self.manifest()
        service_lifespan = lifespan

        @asynccontextmanager
        async def app_lifespan(app: FastAPI):
            runner = TaskRunner(
                self._capabilities,
                sink or HttpEventSink(settings.internal_token, timeout=settings.event_timeout_sec),
                Storage(settings.storage_root),
                max_finished=settings.max_finished_tasks,
            )
            app.state.runner = runner
            try:
                if service_lifespan is None:
                    yield
                else:
                    async with service_lifespan(app):
                        yield
            finally:
                await runner.shutdown()

        app = FastAPI(title=self.name, version=self.version, lifespan=app_lifespan)

        def require_token(authorization: Annotated[str | None, Header()] = None) -> None:
            expected = f"Bearer {settings.internal_token}"
            if not authorization or not secrets.compare_digest(authorization, expected):
                raise HTTPException(status_code=401, detail="invalid internal token")

        def runner_of() -> TaskRunner:
            return app.state.runner

        Runner = Annotated[TaskRunner, Depends(runner_of)]
        Auth = Depends(require_token)

        @app.get("/health")
        def health() -> dict[str, str]:
            return {"status": "ok", "name": self.name}

        @app.get("/manifest", response_model=AgentManifest)
        def get_manifest() -> AgentManifest:
            return manifest

        @app.post("/v1/tasks", status_code=202, response_model=TaskState, dependencies=[Auth])
        async def submit(envelope: TaskEnvelope, runner: Runner) -> TaskState:
            try:
                return runner.submit(envelope)
            except UnknownCapability as exc:
                raise HTTPException(404, f"unknown capability: {exc.args[0]}") from exc
            except ValidationError as exc:
                raise HTTPException(
                    422, exc.errors(include_url=False, include_context=False)
                ) from exc

        @app.get("/v1/tasks/{task_id}", response_model=TaskState, dependencies=[Auth])
        async def get_task(task_id: str, runner: Runner) -> TaskState:
            state = runner.get(task_id)
            if state is None:
                raise HTTPException(404, "task not found")
            return state

        @app.post("/v1/tasks/{task_id}/cancel", response_model=TaskState, dependencies=[Auth])
        async def cancel_task(task_id: str, runner: Runner) -> TaskState:
            state = runner.cancel(task_id)
            if state is None:
                raise HTTPException(404, "task not found")
            return state

        return app
