"""Application settings for OMEGA SRI V3."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ENGINE_ROOT / "data"
EXAM_CONFIGS_DIR = ENGINE_ROOT / "config" / "exam_configs"


class Settings:
    def __init__(self) -> None:
        self.engine_root: Path = ENGINE_ROOT
        self.database_url: str = os.environ.get(
            "OMEGA_V3_DB_URL",
            f"sqlite:///{(DATA_DIR / 'omega_v3.db').as_posix()}",
        )
        self.secret_key: str = os.environ.get(
            "OMEGA_V3_SECRET_KEY",
            "omega-sri-v3-dev-secret-key-change-in-prod",
        )
        self.token_ttl_minutes: int = int(os.environ.get("OMEGA_V3_TOKEN_TTL_MIN", "480"))
        self.default_tenant_slug: str = "omega-b2c"


settings = Settings()
