"""Celery application configuration with safe eager fallback for local CPU-only dev/tests."""
from __future__ import annotations

import os

from celery import Celery

REDIS_URL = os.environ.get("OMEGA_REDIS_URL", "")
EAGER_MODE = os.environ.get("OMEGA_CELERY_EAGER", "1" if not REDIS_URL else "0") == "1"

celery_app = Celery(
    "omega_sri_v3",
    broker=REDIS_URL or "memory://",
    backend=REDIS_URL or "cache+memory://",
    include=["backend.worker.tasks"],
)
celery_app.conf.update(
    task_always_eager=EAGER_MODE,
    task_eager_propagates=False,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
)

