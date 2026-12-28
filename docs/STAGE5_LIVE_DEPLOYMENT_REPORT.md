# OMEGA SRI V3 — Stage 5 Live Deployment & Pilot Readiness Report

**Branch:** `v3` (`main` untouched)  
**Host Environment:** Ubuntu 26.04.1 LTS (WSL2) · Docker Engine `29.1.3` · Docker Compose `v2.40.3`  
**Date:** 2026-12-28

---

## 1. Live Infrastructure Verification (Executed)
All 5 services in `docker-compose.yml` built, started, and passed healthchecks:
- `postgres:16-alpine` (`Healthy`, persistent volume `pgdata`)
- `redis:7-alpine` (`Healthy`)
- `ssc_cgl_mock_engine-api` (`Healthy`, `alembic upgrade head` -> `0001_v3_initial (head)`)
- `ssc_cgl_mock_engine-worker` (`celery@be43ea8c7f50: OK pong`, `include=["backend.worker.tasks"]` fixed during live testing)
- `nginx:1.27-alpine` (ports `80`/`443`, TLS 1.2/1.3, serving `frontend/dist` and proxying `/api/` + `/health`)
- **Restart Recovery:** `docker compose restart api worker` completed cleanly; `https://127.0.0.1/health` returned `{"status":"ok","service":"omega-sri-v3"}` with PostgreSQL state intact.

---

## 2. Live Redis Celery & End-to-End 2-Institute Workflow (Executed)
Executed live over HTTPS (`https://127.0.0.1`) against PostgreSQL 16 + Redis 7 + Celery Worker:
1. Verified React frontend HTML served over HTTPS (`200 OK`) and `/health` (`{"status":"ok","service":"omega-sri-v3"}`).
2. Onboarded two independent institutes (`pilot-alpha-*` and `pilot-beta-*`) on PostgreSQL.
3. Created Faculty & Student accounts, created batch, enrolled student, assigned `tier1_s1_mock_01`, and verified cross-tenant isolation (`404` when Institute Beta queried Institute Alpha's batch).
4. Executed Student CBT (Tier-I) → Weakness Diagnosis → Personalized Study Package PDF (`%PDF`) → Targeted Adaptive Practice & Retest.
5. Executed live Redis-brokered Celery job (`POST /api/v1/portal/batches/{id}/report-async` twice -> deduplicated to single `job_id=cdfb2c0302f345f1`, `status=completed`, `artifact=output/v3_batch_reports/tenant_4/BATCH_REPORT_bf11accc00da4d38.pdf`) and downloaded the generated batch PDF (`%PDF`).

---

## 3. PostgreSQL Backup & Restore Evidence (Executed)
- **Backup:** `docker compose exec -T postgres pg_dump -U omega -Fc omega_sri_v3 > /tmp/omega_pilot_backup.dump` (`461K`).
- **Restore:** Created fresh database `omega_restore_test`, ran `pg_restore -U omega -d omega_restore_test`, and verified live row counts (`tenants=5`, `attempts=2`, `jobs=2`).

---

## 4. Security Verification Summary
- Production mode (`OMEGA_ENV=production`) active in Docker Compose with `>=32`-char `OMEGA_V3_SECRET_KEY`, explicit `OMEGA_CORS_ORIGINS`, TLS 1.2/1.3 + HSTS + `X-Frame-Options: DENY` in `deploy/nginx.conf`, and per-IP auth rate limiting (`429`).
- Cross-tenant isolation (`404`) and RBAC (`403`) verified both in pytest and live HTTPS execution.

---

## 5. Controlled 1-Institute Pilot Checklist
- [x] `v3` branch isolated from `main` and all V2 artifacts/question banks preserved.
- [x] 5-container Docker Compose stack verified healthy on Linux/Docker.
- [x] Alembic migrations, Redis Celery tasks, and PostgreSQL backup/restore verified live.
- [ ] Replace self-signed TLS cert in `deploy/certs/` with Let's Encrypt / CA-signed cert on the public pilot domain.
- [ ] Bootstrap `super_admin`, onboard the 1 pilot coaching institute, and restrict access to the pilot student cohort for SSC CGL Tier-I.

