"""Production settings must refuse missing or placeholder secrets."""

import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
GOOD = {
    "DJANGO_SECRET_KEY": "k" * 40,
    "PLANNER_TOKEN": "p" * 32,
    "PRODUCER_TOKEN": "q" * 32,
    "TTS_TOKEN": "s" * 32,
}


def _load_prod(**env: str) -> subprocess.CompletedProcess:
    clean = {k: v for k, v in os.environ.items() if k not in GOOD}
    return subprocess.run(
        [sys.executable, "-c", "import config.settings.prod"],
        cwd=BACKEND,
        env={**clean, **env},
        capture_output=True,
        text=True,
    )


def test_prod_settings_accept_real_secrets():
    assert _load_prod(**GOOD).returncode == 0


def test_prod_settings_refuse_placeholders():
    for name, bad in [
        ("DJANGO_SECRET_KEY", "change-me"),
        ("DJANGO_SECRET_KEY", ""),
        ("PLANNER_TOKEN", "dev-internal-token"),
        ("PRODUCER_TOKEN", "short"),
        ("TTS_TOKEN", ""),
    ]:
        result = _load_prod(**{**GOOD, name: bad})
        assert result.returncode != 0 and name in result.stderr, (name, bad)
