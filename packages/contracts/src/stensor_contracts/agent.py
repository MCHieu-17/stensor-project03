"""Agent Contract: what every agent/tool service exposes at ``/manifest``."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CapabilityInfo(BaseModel):
    """One unit of work an agent can perform, e.g. ``marketing.plan``."""

    name: str = Field(pattern=r"^[a-z0-9_]+(\.[a-z0-9_]+)+$")
    description: str = ""
    input_schema: dict = Field(default_factory=dict)
    output_schema: dict = Field(default_factory=dict)


class AgentManifest(BaseModel):
    name: str
    department: str
    version: str
    capabilities: list[CapabilityInfo] = Field(default_factory=list)
