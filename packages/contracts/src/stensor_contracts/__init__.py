"""Shared contracts between backend, agents and tools.

Root modules are the protocol every service speaks (``tasks``, ``agent``, ``tools``); each
department's domain payloads live in its own subpackage (``stensor_contracts.marketing``).
"""

from .agent import PROTOCOL_VERSION, AgentManifest, CapabilityInfo
from .base import CamelModel, Model, StrictCamelModel
from .tasks import TaskEnvelope, TaskError, TaskEvent, TaskState, TaskStatus

__all__ = [
    "PROTOCOL_VERSION",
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
