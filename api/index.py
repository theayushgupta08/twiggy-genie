"""Vercel ASGI entry point. Keep secrets and application code on the server."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
os.environ.setdefault("TWIGGY_LOCAL_TRANSPORT", "1")

from app.main import app as app  # noqa: E402
