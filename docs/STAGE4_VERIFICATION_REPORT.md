# OMEGA SRI V3 — Stage 4 Production Readiness & Pilot Verification Report

**Branch:** `v3` (`main` untouched)  
**Date:** 2026-12-28

---

## 1. Automated Test Report
Executed across V3 Stages 1–4 + V2 Regression Suite:
- `tests/test_v3_cbt.py` (7 tests): Versioned configs, zero pre-submission answer leakage, persistence/review/clear/refresh recovery, sectional auto-lock & server timer progression, `+2/-0.5` & `+3/-1` Merit/Qualifying scoring, tenant isolation, concurrent submit (`[200, 409]`), total exam timer expiry auto-submit, and `401` auth guards.
- `tests/test_v3_stage2.py` (1 E2E test): CBT diagnosis → personalized OMEGA Study PDF (`%PDF`, `>=30`-char verified explanations, PYQ provenance) → completion tracking → adaptive practice/retest → positive improvement delta → official CBT score isolation → tenant isolation (`404`).
- `tests/test_v3_stage3.py` (2 tests): Full B2B chain (Institute onboard → Faculty → Batch → concurrent enrollment → assignment → CBT → Faculty performance & PDF report → idempotent Celery job deduplication → Super-Admin overview/subscription/audit logs) + fresh `alembic upgrade head`.
- `tests/test_v3_stage4.py` (3 tests): Production insecure-secret rejection (`OMEGA_ENV=production`), expired JWT rejection (`401`), auth rate-limit (`429`), SQLite backup/restore round-trip (`PRAGMA integrity_check == ok`), read-only question-bank verification, and full Pilot E2E chain.
- `tests/test_acceptance.py` (36 tests): Full V2 Tier-I regression suite.
- **Frontend Build:** `tsc -b && vite build` (`30` modules transformed, `524ms`, 0 TypeScript errors).

---

## 2. Live Docker / PostgreSQL 16 / Redis 7 Verification Status
- **Docker CLI:** `29.10.1` installed; `docker compose config --quiet` passed (`DOCKER_COMPOSE_CONFIG_OK`), confirming `docker-compose.yml` syntax and service definitions (`postgres:16-alpine`, `redis:7-alpine`, `api`, `worker`).
- **Docker Daemon Status:** **Not running** on this Windows host (`//./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`).
- **Impact:** Live multi-container `docker compose up`, live PostgreSQL 16 `pg_dump`/`pg_restore`, and live Redis-brokered Celery worker restarts were **not executed** in this environment and must be run on the target Linux/Docker pilot host before go-live.

---

## 3. Security & Tenant-Isolation Report
- **Production Secret Gate (`backend/core/config.py`):** Raises `RuntimeError` if `OMEGA_ENV=production` and `OMEGA_V3_SECRET_KEY` is the dev default or `< 32` chars.
- **JWT & Passwords (`backend/core/security.py`):** PBKDF2-HMAC-SHA256 (120,000 iterations + per-user random salt) and HS256 JWT with `exp` enforcement (`401` on expired/tampered tokens).
- **Rate Limiting & CORS (`backend/app.py`):** Sliding-window per-IP rate limit on `/api/v1/auth/*` (`429` verified) and explicit `OMEGA_CORS_ORIGINS` allowlist.
- **HTTPS Reverse Proxy (`deploy/nginx.conf`):** TLS 1.2/1.3, HSTS, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `/api/` proxy to `api:8000`.
- **Cross-Tenant & RBAC Isolation:** Verified across CBT attempts, study packages, PDFs, practice sessions, batch enrollment, assignments, and performance reports.

---

## 4. Database Reliability & Backup/Restore Evidence
- **Alembic Migrations:** Verified `python -m alembic upgrade head` on a clean database (`0001_v3_initial.py`), creating all 16 application tables.
- **Backup & Restore:** Verified SQLite online backup (`sqlite3.Connection.backup`) + `PRAGMA integrity_check == ok` on the restored DB; `question_bank.db` (`31,815` rows) and `tier2_question_bank.db` (`2,767` rows) verified `ok` in read-only URI mode (`?mode=ro`).

---

## 5. Pilot Deployment Instructions (1-Institute Controlled Pilot)
1. Provision Ubuntu 24.04 host with Docker Engine & Docker Compose v2.
2. Clone branch `v3` of `omega-ssc-cgl-mocks`, copy `.env.example` to `.env`, set `OMEGA_ENV=production`, a 64-char `OMEGA_V3_SECRET_KEY`, and a strong `POSTGRES_PASSWORD`.
3. Mount `data/question_bank.db` and `data/tier2_question_bank.db` read-only, configure TLS certs for `deploy/nginx.conf`, and run `docker compose up --build -d`.
4. Create the `super_admin` bootstrap user, onboard the pilot coaching institute via `POST /api/v1/portal/institutes/onboard`, and schedule daily `pg_dump -Fc` backups per `docs/DEPLOYMENT_AND_BACKUP.md`.

---

## 6. Known Limitations & Unresolved Risks
1. **Docker/Postgres/Redis Live Boot Pending:** Must be executed on the pilot Linux host (Docker Desktop daemon was stopped on this Windows workstation).
2. **Tier-I Explained Reasoning Depth:** `question_bank.db` has minimal explained `reasoning` items outside `reference_mock`; study packages for such topics return `422` rather than fabricating explanations.
3. **In-Memory Rate Limiter:** `_AUTH_RATE_BUCKETS` in `backend/app.py` is per-process; if scaling to multiple Uvicorn workers, move rate-limit counters to Redis.

