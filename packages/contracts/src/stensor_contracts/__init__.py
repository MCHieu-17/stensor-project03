"""Shared contracts between backend, agents and tools."""

from .agent import AgentManifest, CapabilityInfo
from .base import CamelModel, Model, StrictCamelModel
from .tasks import TaskEnvelope, TaskError, TaskEvent, TaskState, TaskStatus

__all__ = [
    "AgentManifest",
    "CamelModel",
    "CapabilityInfo",
    "Model",
    "StrictCamelModel",
    "TaskEnvelope",
    "TaskError",
    "TaskEvent",
    "TaskState",
    "TaskStatus",
]
