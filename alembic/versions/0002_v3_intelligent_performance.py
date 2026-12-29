"""Add intelligent performance tracking, taxonomy, mastery, and learning resource tables.

Revision ID: 0002_v3_intelligent_performance
Revises: 0001_v3_initial
Create Date: 2026-12-29
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_v3_intelligent_performance"
down_revision = "0001_v3_initial"
branch_labels = None
depends_on = None


def _existing_tables(bind) -> set[str]:
    return set(sa.inspect(bind).get_table_names())


def upgrade() -> None:
    bind = op.get_bind()
    existing = _existing_tables(bind)
    from backend.core.database import Base
    import backend.core.models  # noqa: F401

    target_tables = [
        "topic_taxonomy",
        "question_classification_overrides",
        "question_performance_records",
        "student_topic_mastery",
        "weakness_records",
        "learning_resources",
        "resource_topic_mappings",
        "study_recommendations",
    ]
    tables_to_create = [
        Base.metadata.tables[name]
        for name in target_tables
        if name not in existing and name in Base.metadata.tables
    ]
    if tables_to_create:
        Base.metadata.create_all(bind=bind, tables=tables_to_create)


def downgrade() -> None:
    bind = op.get_bind()
    existing = _existing_tables(bind)
    for name in (
        "study_recommendations",
        "resource_topic_mappings",
        "learning_resources",
        "weakness_records",
        "student_topic_mastery",
        "question_performance_records",
        "question_classification_overrides",
        "topic_taxonomy",
    ):
        if name in existing:
            op.drop_table(name)

