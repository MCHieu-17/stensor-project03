from __future__ import annotations

import os
from pathlib import Path

MODELS_DIR = Path(os.getenv("MODELS_DIR", "/models")).expanduser().resolve()
PREVIEW_DIR = Path(os.getenv("PREVIEW_DIR", str(MODELS_DIR / "previews"))).expanduser().resolve()
PACKAGE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = Path(os.getenv("TTS_ASSETS_DIR", str(PACKAGE_DIR.parent / "assets"))).expanduser().resolve()

DEFAULT_ENGINES = "vieneu,zerotts,omnivoice"


def enabled_engines() -> list[str]:
    raw = os.getenv("TTS_ENGINES", DEFAULT_ENGINES)
    return [part.strip().lower() for part in raw.split(",") if part.strip()]


def env_str(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "") or default)
    except ValueError:
        return default


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except ValueError:
        return default


def ensure_dirs() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
