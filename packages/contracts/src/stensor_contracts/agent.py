"""Agent Contract: what every agent/tool service exposes at ``/manifest``."""

from __future__ import annotations

from typing import Any

from pydantic import Field

from .base import Model

# Version of the Agent Contract itself (envelope, events, task routes). Bump it on a breaking
# change; the registry refuses to dispatch to services that speak another version.
PROTOCOL_VERSION = "1"


class CapabilityInfo(Model):
    """One unit of work an agent can perform, e.g. ``marketing.plan``."""

    name: str = Field(pattern=r"^[a-z0-9_]+(\.[a-z0-9_]+)+$")
    description: str = ""
    max_concurrency: int = Field(default=1, ge=1)
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)


class AgentManifest(Model):
    name: str
    department: str
    version: str  # the service's own release
    protocol_version: str = PROTOCOL_VERSION
    capabilities: list[CapabilityInfo] = Field(default_factory=list)
