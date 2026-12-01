"""Vercel Python Functions ASGI entrypoint for CreatorRevenue AI."""

import os

os.environ.setdefault("JOB_EXECUTION_MODE", "inline")

from app.main import app  # noqa: E402, F401
