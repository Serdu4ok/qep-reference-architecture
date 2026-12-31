"""Single place that resolves environment configuration.

Values are resolved in this order, first match wins:

1. variables already exported in the shell / container,
2. `.env.{ENV}` in the templates root (e.g. `.env.dev`), if present,
3. `config/.env.example` — the committed defaults.

Both the QEP Service (`app.py`) and the test suite (`tests/conftest.py`)
call `load_env()`, so they always agree on `API_URL`, `QEP_SERVICE_URL`, etc.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_PATH = Path(__file__).resolve().parent.parent


def load_env() -> None:
    """Load env files without overriding values the shell already set."""
    os.environ.setdefault("ROOT_PATH", str(ROOT_PATH))
    env_name = os.environ.get("ENV", "dev")
    load_dotenv(ROOT_PATH / f".env.{env_name}", override=False)
    load_dotenv(ROOT_PATH / "config" / ".env.example", override=False)
