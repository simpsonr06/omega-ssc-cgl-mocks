"""Application settings for OMEGA SRI V3 with production secret validation."""
from __future__ import annotations

import os
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ENGINE_ROOT / "data"
EXAM_CONFIGS_DIR = ENGINE_ROOT / "config" / "exam_configs"

INSECURE_DEFAULT_SECRET = "omega-sri-v3-dev-secret-key-change-in-prod"


class Settings:
    def __init__(self) -> None:
        self.engine_root: Path = ENGINE_ROOT
        self.env: str = os.environ.get("OMEGA_ENV", "development").lower()
        self.database_url: str = os.environ.get(
            "OMEGA_V3_DB_URL",
            f"sqlite:///{(DATA_DIR / 'omega_v3.db').as_posix()}",
        )
        self.secret_key: str = os.environ.get("OMEGA_V3_SECRET_KEY", INSECURE_DEFAULT_SECRET)
        self.token_ttl_minutes: int = int(os.environ.get("OMEGA_V3_TOKEN_TTL_MIN", "480"))
        self.default_tenant_slug: str = "omega-b2c"
        self.cors_origins: list[str] = [
            o.strip()
            for o in os.environ.get("OMEGA_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
            if o.strip()
        ]
        self.validate_production_security()

    def validate_production_security(self) -> None:
        if self.env == "production":
            if self.secret_key == INSECURE_DEFAULT_SECRET or len(self.secret_key) < 32:
                raise RuntimeError("Insecure OMEGA_V3_SECRET_KEY rejected in production mode (must be >= 32 chars).")


settings = Settings()
