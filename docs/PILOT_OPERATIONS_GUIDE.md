# OMEGA SRI V3 — Pilot Operations & Troubleshooting Guide

## 1. First-Time Super Admin Bootstrap (One-Time Only)
Never hardcode credentials. Supply them via environment variables when running the bootstrap CLI:
```bash
docker compose exec -T \
  -e OMEGA_SUPERADMIN_EMAIL='admin@your-domain.com' \
  -e OMEGA_SUPERADMIN_NAME='OMEGA Super Admin' \
  -e OMEGA_SUPERADMIN_PASSWORD='<12+ char strong password>' \
  api python -m backend.core.bootstrap_admin
```
- Enforces `>= 12` characters with uppercase, lowercase, and digit.
- Blocks repeated execution once a `super_admin` exists (exits with code `1`).

## 2. Dedicated Pilot Institute Onboarding & Test Data Separation
- Existing automated test tenants (`pilot-alpha-*`, `pilot-beta-*`) are preserved without deleting DB records.
- Onboard the dedicated coaching institute using a distinct slug prefix (`pilot-cohort-01`) via `POST /api/v1/portal/institutes/onboard`.
- To deactivate test tenants without deleting records, log in as `super_admin` and call `PATCH /api/v1/admin/tenants/{tenant_id}/subscription` with `{"is_active": false}`.

## 3. Daily Operations: Start, Restart, Shutdown & Backups
- **Start:** `docker compose up -d`
- **Graceful Restart:** `docker compose restart api worker` (or `docker compose down && docker compose up -d` — preserves `pgdata`, `shared_output`, and `shared_reports` volumes).
- **Backup (Schedule via host `cron` daily at 02:00 UTC):**
  ```bash
  sh scripts/backup_postgres.sh /var/backups/omega_sri_v3
  ```
- **Restore:**
  ```bash
  docker compose exec -T postgres pg_restore -U omega -d omega_sri_v3 --clean < omega_sri_v3_YYYYMMDD_HHMMSS.dump
  ```

## 4. TLS Certificate Requirements (Public Deployment)
- The local stack uses a self-signed certificate in `deploy/certs/` (`CN=localhost`). Browsers show a security warning and external/mobile devices cannot trust it.
- Before any public pilot URL is shared, replace `deploy/certs/fullchain.pem` and `deploy/certs/privkey.pem` with a CA-signed / Let's Encrypt certificate for your pilot domain.

## 5. Pilot Troubleshooting Guide
| Symptom | Likely Cause | Resolution |
|---|---|---|
| Celery job stays `pending` | Worker container down or Redis unreachable | Check `docker compose ps` and `docker compose logs worker`; verify `OMEGA_CELERY_EAGER=0` and `OMEGA_REDIS_URL=redis://redis:6379/0`. |
| `429 Too Many Requests` on `/api/v1/auth/login` | Auth rate limiter triggered (`60/min` per IP) | Wait 60 seconds; for institutional NATs behind one IP, raise `OMEGA_AUTH_RATE_LIMIT_PER_MIN`. |
| `422` on Study Package generation | Topic has `< 3` verified explained bank items | Select a Quant/English/GA topic with verified explanations; never fabricate explanations. |
| API exits on startup with `RuntimeError` | `OMEGA_ENV=production` with default/short `OMEGA_V3_SECRET_KEY` | Set a `>= 32`-char random `OMEGA_V3_SECRET_KEY` in `.env`. |

