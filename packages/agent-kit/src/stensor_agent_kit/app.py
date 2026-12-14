"""App factory shared by every agent service."""

from __future__ import annotations

from fastapi import FastAPI
from stensor_contracts import AgentManifest, CapabilityInfo


def create_agent_app(
    *,
    name: str,
    department: str,
    version: str = "0.1.0",
    capabilities: list[CapabilityInfo] | None = None,
) -> FastAPI:
    """Build a FastAPI app exposing the standard ``/health`` and ``/manifest`` routes."""
    manifest = AgentManifest(
        name=name, department=department, version=version, capabilities=capabilities or []
    )
    app = FastAPI(title=name, version=version)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "name": name}

    @app.get("/manifest", response_model=AgentManifest)
    def get_manifest() -> AgentManifest:
        return manifest

    return app
