"""Base models.

* ``Model``      – snake_case, used by the control-plane protocol (tasks, manifests).
* ``CamelModel`` – camelCase on the wire, snake_case in Python. Used for domain payloads that are
  also consumed by TypeScript (renderer props, stored JSON) so field names match the legacy data.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, StringConstraints
from pydantic.alias_generators import to_camel


class Model(BaseModel):
    model_config = ConfigDict(extra="ignore")


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore")

    def wire(self) -> dict[str, Any]:
        """JSON-ready dict with camelCase keys and without ``None`` values."""
        return self.model_dump(mode="json", by_alias=True, exclude_none=True)


class StrictCamelModel(CamelModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid", protected_namespaces=()
    )


def bounded(max_length: int, min_length: int = 0) -> Any:
    """Trimmed string with length bounds (mirrors ``z.string().trim().min().max()``)."""
    return Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length)
    ]
