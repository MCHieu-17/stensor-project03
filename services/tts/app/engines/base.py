from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


class EngineError(RuntimeError):
    """Raised when an engine cannot load or synthesize."""


@dataclass
class Voice:
    id: str
    label: str
    gender: Optional[str] = None
    region: Optional[str] = None
    character: Optional[str] = None
    tags: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "gender": self.gender,
            "region": self.region,
            "character": self.character,
            "tags": list(self.tags),
        }


class Engine:
    id: str = ""
    label: str = ""
    requires_gpu: bool = False
    license: str = ""
    commercial_use: bool = True
    note: str = ""
    sample_rate: int = 24000

    def probe(self) -> Tuple[bool, Optional[str]]:
        """Return ``(available, reason_when_unavailable)``."""
        return True, None

    def voices(self) -> List[Voice]:
        raise NotImplementedError

    def synth(self, text: str, voice: Optional[str], speed: float) -> Tuple[np.ndarray, int]:
        raise NotImplementedError

    def unload(self) -> None:
        """Optional: free memory/VRAM when switching engines."""
