"""SQLAlchemy ORM models for OMEGA SRI V3 (Tenants, Auth, Exams, CBT Attempts, Analytics)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    plan: Mapped[str] = mapped_column(String(32), default="b2c", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="student", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(120), nullable=False)
    details_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ExamConfigVersion(Base):
    __tablename__ = "exam_config_versions"

    config_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    paper_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    config_json: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ExamPaper(Base):
    __tablename__ = "exam_papers"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    tenant_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    config_id: Mapped[str] = mapped_column(ForeignKey("exam_config_versions.config_id"), nullable=False)
    tier: Mapped[str] = mapped_column(String(32), nullable=False)
    paper_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    mock_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_json_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    total_marks: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    questions: Mapped[list[ExamPaperQuestion]] = relationship(
        "ExamPaperQuestion", back_populates="paper", cascade="all, delete-orphan"
    )


class ExamPaperQuestion(Base):
    __tablename__ = "exam_paper_questions"
    __table_args__ = (
        UniqueConstraint("paper_id", "qno", name="uq_paper_qno"),
        Index("ix_paper_qno", "paper_id", "qno"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    paper_id: Mapped[str] = mapped_column(ForeignKey("exam_papers.id"), nullable=False)
    qno: Mapped[int] = mapped_column(Integer, nullable=False)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String(120), default="General", nullable=False)
    subtopic: Mapped[str] = mapped_column(String(120), default="General", nullable=False)
    archetype: Mapped[str] = mapped_column(String(120), default="general", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), default="moderate", nullable=False)
    question_type: Mapped[str] = mapped_column(String(32), default="mcq", nullable=False)
    group_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    group_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    passage_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    option_a: Mapped[str] = mapped_column(Text, nullable=False)
    option_b: Mapped[str] = mapped_column(Text, nullable=False)
    option_c: Mapped[str] = mapped_column(Text, nullable=False)
    option_d: Mapped[str] = mapped_column(Text, nullable=False)
    correct_answer: Mapped[str] = mapped_column(String(1), nullable=False)
    detailed_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    table_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    diagram_spec_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    estimated_solving_time_sec: Mapped[int] = mapped_column(Integer, default=45, nullable=False)

    paper: Mapped[ExamPaper] = relationship("ExamPaper", back_populates="questions")


class ExamAttempt(Base):
    __tablename__ = "exam_attempts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    paper_id: Mapped[str] = mapped_column(ForeignKey("exam_papers.id"), nullable=False, index=True)
    config_id: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="in_progress", nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_section_idx: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    section_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    section_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    locked_sections_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    dest_wpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    dest_accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)


class AttemptResponse(Base):
    __tablename__ = "attempt_responses"
    __table_args__ = (UniqueConstraint("attempt_id", "qno", name="uq_attempt_qno"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("exam_attempts.id"), nullable=False, index=True)
    qno: Mapped[int] = mapped_column(Integer, nullable=False)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    selected_option: Mapped[str | None] = mapped_column(String(1), nullable=True)
    is_marked_for_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    time_spent_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AttemptResult(Base):
    __tablename__ = "attempt_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("exam_attempts.id"), unique=True, nullable=False)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    paper_id: Mapped[str] = mapped_column(String(80), nullable=False)
    total_score: Mapped[float] = mapped_column(Float, nullable=False)
    merit_score: Mapped[float] = mapped_column(Float, nullable=False)
    qualifying_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_score: Mapped[float] = mapped_column(Float, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False)
    wrong_count: Mapped[int] = mapped_column(Integer, nullable=False)
    unattempted_count: Mapped[int] = mapped_column(Integer, nullable=False)
    negative_marks: Mapped[float] = mapped_column(Float, nullable=False)
    avg_response_time_sec: Mapped[float] = mapped_column(Float, nullable=False)
    section_breakdown_json: Mapped[str] = mapped_column(Text, nullable=False)
    topic_breakdown_json: Mapped[str] = mapped_column(Text, nullable=False)
    subtopic_breakdown_json: Mapped[str] = mapped_column(Text, nullable=False)
    weakness_diagnosis_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class StudyPackage(Base):
    __tablename__ = "study_packages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    source_attempt_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    subtopic: Mapped[str | None] = mapped_column(String(120), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    diagnosis_label: Mapped[str] = mapped_column(String(160), default="Targeted Revision", nullable=False)
    diagnosis_confidence: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    package_json: Mapped[str] = mapped_column(Text, nullable=False)
    pdf_path: Mapped[str] = mapped_column(String(400), nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PracticeSession(Base):
    __tablename__ = "practice_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    source_attempt_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    study_package_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    topic_filter: Mapped[str | None] = mapped_column(String(120), nullable=True)
    subtopic_filter: Mapped[str | None] = mapped_column(String(120), nullable=True)
    target_difficulty: Mapped[str] = mapped_column(String(32), default="balanced", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="in_progress", nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wrong_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accuracy_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_time_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    baseline_accuracy_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    improvement_delta_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PracticeSessionQuestion(Base):
    __tablename__ = "practice_session_questions"
    __table_args__ = (UniqueConstraint("session_id", "qno", name="uq_practice_qno"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("practice_sessions.id"), nullable=False, index=True)
    qno: Mapped[int] = mapped_column(Integer, nullable=False)
    source_question_id: Mapped[str] = mapped_column(String(120), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    subtopic: Mapped[str] = mapped_column(String(120), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    option_a: Mapped[str] = mapped_column(Text, nullable=False)
    option_b: Mapped[str] = mapped_column(Text, nullable=False)
    option_c: Mapped[str] = mapped_column(Text, nullable=False)
    option_d: Mapped[str] = mapped_column(Text, nullable=False)
    correct_answer: Mapped[str] = mapped_column(String(1), nullable=False)
    detailed_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    selected_option: Mapped[str | None] = mapped_column(String(1), nullable=True)
    time_spent_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class TenantSubscription(Base):
    __tablename__ = "tenant_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), unique=True, nullable=False)
    plan_name: Mapped[str] = mapped_column(String(32), default="institute_pro", nullable=False)
    max_students: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    max_batches: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Batch(Base):
    __tablename__ = "batches"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(48), nullable=False)
    faculty_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class BatchMembership(Base):
    __tablename__ = "batch_memberships"
    __table_args__ = (UniqueConstraint("batch_id", "user_id", name="uq_batch_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    batch_id: Mapped[str] = mapped_column(ForeignKey("batches.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class BatchAssignment(Base):
    __tablename__ = "batch_assignments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    batch_id: Mapped[str] = mapped_column(ForeignKey("batches.id"), nullable=False, index=True)
    assigned_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    assignment_type: Mapped[str] = mapped_column(String(32), nullable=False)  # 'exam' | 'study_topic'
    paper_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    study_topic: Mapped[str | None] = mapped_column(String(120), nullable=True)
    available_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class BackgroundJob(Base):
    __tablename__ = "background_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_key: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    task_name: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    retries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    artifact_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TopicTaxonomy(Base):
    __tablename__ = "topic_taxonomy"
    __table_args__ = (UniqueConstraint("section_id", "topic", "subtopic", name="uq_taxonomy_node"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subject: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    subtopic: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class QuestionClassificationOverride(Base):
    __tablename__ = "question_classification_overrides"
    __table_args__ = (UniqueConstraint("paper_id", "qno", name="uq_q_class_override"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    paper_id: Mapped[str] = mapped_column(ForeignKey("exam_papers.id"), nullable=False, index=True)
    qno: Mapped[int] = mapped_column(Integer, nullable=False)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    subtopic: Mapped[str] = mapped_column(String(120), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), default="moderate", nullable=False)
    classified_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class QuestionPerformanceRecord(Base):
    __tablename__ = "question_performance_records"
    __table_args__ = (
        UniqueConstraint("attempt_id", "qno", name="uq_qperf_attempt_qno"),
        Index("ix_qperf_user_topic", "user_id", "section_id", "topic"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    paper_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("exam_attempts.id"), nullable=False, index=True)
    qno: Mapped[int] = mapped_column(Integer, nullable=False)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    subtopic: Mapped[str] = mapped_column(String(120), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False)
    selected_answer: Mapped[str | None] = mapped_column(String(1), nullable=True)
    correct_answer: Mapped[str] = mapped_column(String(1), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # correct | incorrect | unattempted
    marks_awarded: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    negative_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    time_spent_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    explanation_ref: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class StudentTopicMastery(Base):
    __tablename__ = "student_topic_mastery"
    __table_args__ = (UniqueConstraint("user_id", "section_id", "topic", "subtopic", name="uq_user_topic_mastery"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    subtopic: Mapped[str] = mapped_column(String(120), default="__all__", nullable=False)
    total_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wrong_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unattempted_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accuracy_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_time_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    marks_obtained: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    mastery_status: Mapped[str] = mapped_column(String(32), default="not_assessed", nullable=False)
    trend_delta_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    practice_sessions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retest_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class WeaknessRecord(Base):
    __tablename__ = "weakness_records"
    __table_args__ = (UniqueConstraint("attempt_id", "section_id", "topic", "subtopic", name="uq_weakness_attempt_topic"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("exam_attempts.id"), nullable=False, index=True)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    subtopic: Mapped[str] = mapped_column(String(120), default="__all__", nullable=False)
    error_pattern: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accuracy_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)  # active | improving | resolved
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class LearningResource(Base):
    __tablename__ = "learning_resources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    subtopic: Mapped[str] = mapped_column(String(120), default="__all__", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), default="lesson", nullable=False)  # lesson | study_pdf | formula_sheet
    concept_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    formulas_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    worked_examples_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    common_mistakes_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    shortcuts_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    pdf_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_ref: Mapped[str] = mapped_column(String(200), default="OMEGA SRI Verified Bank", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ResourceTopicMapping(Base):
    __tablename__ = "resource_topic_mappings"
    __table_args__ = (UniqueConstraint("resource_id", "section_id", "topic", "subtopic", name="uq_res_topic_map"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    resource_id: Mapped[str] = mapped_column(ForeignKey("learning_resources.id"), nullable=False, index=True)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    subtopic: Mapped[str] = mapped_column(String(120), default="__all__", nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class StudyRecommendation(Base):
    __tablename__ = "study_recommendations"
    __table_args__ = (UniqueConstraint("user_id", "attempt_id", "section_id", "topic", name="uq_study_rec_attempt_topic"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    attempt_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    weakness_id: Mapped[int | None] = mapped_column(ForeignKey("weakness_records.id"), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(ForeignKey("learning_resources.id"), nullable=True)
    study_package_id: Mapped[str | None] = mapped_column(ForeignKey("study_packages.id"), nullable=True)
    section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    subtopic: Mapped[str] = mapped_column(String(120), default="__all__", nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="recommended", nullable=False)  # recommended | viewed | completed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

