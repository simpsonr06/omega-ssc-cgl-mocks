"""OMEGA SRI V3 complete schema (Stages 1-3).

Revision ID: 0001_v3_initial
Revises:
Create Date: 2026-12-28
"""
from __future__ import annotations

from alembic import op
from backend.core.database import Base
import backend.core.models  # noqa: F401

revision = "0001_v3_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
