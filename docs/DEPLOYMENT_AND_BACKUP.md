# OMEGA SRI V3 — Production Deployment, Security & Backup Runbook

## 1. Environment & Secrets
- Copy `.env.example` to `.env` and set a 64-character `OMEGA_V3_SECRET_KEY` and strong `POSTGRES_PASSWORD`.
- Never commit `.env` or expose JWT secrets, passwords, or student PII in application/worker logs.
- Keep `data/question_bank.db` and `data/tier2_question_bank.db` mounted read-only in production containers.

## 2. Database Migrations (Alembic)
```bash
alembic upgrade head
```

## 3. Docker Compose Startup
```bash
docker compose up --build -d
```

## 4. PostgreSQL Backup & Recovery
- **Backup:**
  ```bash
  docker compose exec postgres pg_dump -U omega -Fc omega_sri_v3 > omega_v3_$(date +%F).dump
  ```
- **Restore:**
  ```bash
  docker compose exec -T postgres pg_restore -U omega -d omega_sri_v3 --clean < omega_v3_YYYY-MM-DD.dump
  ```
