# OMEGA SRI V3 — Architecture Decisions & Implementation Checklist

## 1. Architecture Decisions
1. **Modular Monolith (`backend/`):** FastAPI + SQLAlchemy (`omega_v3.db` SQLite for local dev/testing, PostgreSQL-ready via `OMEGA_V3_DB_URL`), keeping V2 `engine/` and `question_bank.db` / `tier2_question_bank.db` strictly read-only.
2. **Versioned Exam Configs (`config/exam_configs/`):** `tier1_2026_v1.json`, `tier2_paper1_2026_v1.json`, `tier2_paper2_stats_2026_v1.json`, and `tier2_paper3_finance_2026_v1.json` decouple SSC notification rules from application code.
3. **Server-Authoritative CBT Timers:** `ExamAttempt` stores UTC `expires_at` and `section_expires_at`; `sync_attempt_timers()` enforces section auto-locking and exam auto-submission server-side.
4. **Atomic Concurrency-Safe Submission:** `finalize_attempt()` uses an atomic `UPDATE ... WHERE id=? AND status='in_progress'` transition so concurrent or duplicate submissions return `409 Conflict`.
5. **Zero Answer Leakage:** `correct_answer` and `detailed_explanation` are omitted from all pre-submission CBT endpoints and only returned by `/result` after submission.

## 2. Live Completion Checklist
- [x] **Phase 0:** Complete Repository Audit (`main` @ `627116f`)
- [x] **Stage 1 (Vertical Slice):**
  - [x] Dedicated `v3` branch created from `main`
  - [x] Versioned exam configs (Tier-I, Tier-II Paper I/II/III)
  - [x] FastAPI core, PBKDF2 + HS256 JWT auth, RBAC, tenant isolation, audit logging
  - [x] Read-only V2 mock paper seeder (`ExamPaper`, `ExamPaperQuestion`) & SVG diagram renderer
  - [x] Server-authoritative CBT lifecycle (timers, section auto-lock, persistence, refresh recovery, mark for review, clear, submit)
  - [x] Scoring (`+2/-0.5` & `+3/-1` Merit/Qualifying), topic/subtopic accuracy, and evidence-based weakness diagnosis (`A`–`F`)
  - [x] React + Vite + TypeScript CBT interface & Results dashboard (`frontend/`)
  - [x] Automated V3 CBT tests (`6/6`) + V2 acceptance suite (`36/36`) passing
- [x] **Stage 2 (Study Material + Adaptive Practice):**
  - [x] Read-only verified & explained bank query (`length(detailed_explanation) >= 30` + Stage-B `validate_question`, excluding the 9,261 unexplained Tier-I records)
  - [x] Versioned `StudyPackage` PDF generator using OMEGA Editorial Spine design (`backend/study/`)
  - [x] Targeted Adaptive Practice & Retest Engine (`backend/practice/`) isolated from official CBT mock scores
  - [x] React Student Learning Dashboard, Study Viewer, and Practice/Retest runner (`frontend/`)
  - [x] End-to-end Stage 2 acceptance test (`tests/test_v3_stage2.py`) passing
- [x] **Stage 3 (Institute B2B, Background Jobs & Production Infra):**
  - [x] Multi-tenant onboarding, RBAC (`super_admin`, `institute_admin`, `faculty`, `student`), batch CRUD/archiving, concurrent-safe enrollment, assignments, and OMEGA batch performance reports (`backend/portal/`, `backend/admin/`)
  - [x] Celery + Redis async worker with `BackgroundJob` deduplication and retry/failure tracking (`backend/worker/`)
  - [x] Alembic migrations (`alembic/`), `Dockerfile`, `docker-compose.yml` (PostgreSQL 16 + Redis 7), `.github/workflows/ci.yml`, and `docs/DEPLOYMENT_AND_BACKUP.md`
  - [x] React Institute, Faculty, Super-Admin & Student Assignment portals (`frontend/`)
  - [x] Stage 3 B2B, RBAC, isolation, async-job, and Alembic migration tests (`tests/test_v3_stage3.py`)

