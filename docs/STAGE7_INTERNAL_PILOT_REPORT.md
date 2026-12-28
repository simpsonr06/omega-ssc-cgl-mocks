# OMEGA SRI V3 — Stage 7 Internal Pilot & UAT Report

**Branch:** `v3` · **Base Commit:** `4b88eea`  
**Date:** 2026-12-28  
**Final Verdict:** **PARTIAL — Internal Pilot Environment Ready; Human UAT Pending**

---

## 1. Technical Environment & Service Status (Verified Live)
- **Host:** Windows 11 + WSL2 Ubuntu `26.04.1 LTS` (`Docker 29.1.3`, `Docker Compose v2.40.3`).
- **Live Containers (`docker compose ps`):** `postgres:16-alpine` (`Healthy`), `redis:7-alpine` (`Healthy`), `api` (`Healthy`), `worker` (`celery@b315558e116e: OK pong`), `nginx:1.27-alpine` (`Up`, HTTPS `443` / HTTP `80`->`301`).
- **Bootstrap:** `super_admin` (`pilot_sa@omega-sri.local`) already bootstrapped and repeated bootstrap blocked (`exit 1`).
- **HTTPS Access:** `https://127.0.0.1/health` → `{"status":"ok","service":"omega-sri-v3"}`; `https://127.0.0.1/` → `HTTP 200`.

---

## 2. Internal Pilot Institute & Accounts (No Passwords Published)
Provisioned idempotently via `scripts/setup_internal_pilot.py` (`tenant_id=6`, `slug=omega-internal-pilot-01`, batch `PILOT-CGL26`, assigned paper `tier1_s1_mock_01`):
- **Institute Admin:** `pilot.admin@omega-internal.local` (`role=institute_admin`)
- **Faculty Lead:** `pilot.faculty@omega-internal.local` (`role=faculty`)
- **5 Pilot Students:** `pilot.student01@omega-internal.local` through `pilot.student05@omega-internal.local` (`role=student`, all enrolled in `PILOT-CGL26`)
- **Onboarding:** Distribute initial temporary passwords out-of-band (never via Git/logs) and instruct testers to sign in at `https://localhost`.

---

## 3. Human Tester Participation & UAT Status
- **Human Testers Executed So Far:** `0 / 7` (Environment and checklists are prepared; actual human execution is **PENDING**).
- **Checklists:** [STAGE7_STUDENT_UAT_CHECKLIST.md](file:///D:/Simpson/Exam/SSC%20CGL/SSC_CGL_MOCK_ENGINE/docs/STAGE7_STUDENT_UAT_CHECKLIST.md) and [STAGE7_FACULTY_ADMIN_UAT_CHECKLIST.md](file:///D:/Simpson/Exam/SSC%20CGL/SSC_CGL_MOCK_ENGINE/docs/STAGE7_FACULTY_ADMIN_UAT_CHECKLIST.md).

---

## 4. Defects & Fixes ([STAGE7_DEFECT_REGISTER.md](file:///D:/Simpson/Exam/SSC%20CGL/SSC_CGL_MOCK_ENGINE/docs/STAGE7_DEFECT_REGISTER.md))
- **`DEF-001` (P2, Fixed):** Added authenticated Blob PDF download (`downloadAuthedPdf()`) for Study Packages and Batch Reports in `frontend/src/api.ts` and `frontend/src/App.tsx`; `npm run build` succeeded (`541ms`).
- **`DEF-002` (P3, Open):** Self-signed localhost TLS cert.
- **`DEF-003` (P3, Open):** In-memory auth rate limiter (acceptable for 5-student single-worker pilot).

---

## 5. Access Decision & Future LAN Testing Requirements (Phase F)
- **Current Access Mode:** `https://localhost` (`127.0.0.1`) only. **No public internet exposure.**
- **Requirements for Optional Later LAN Stage:**
  1. Bind host LAN IP (e.g., `192.168.x.x`) and add `https://<LAN-IP>` to `OMEGA_CORS_ORIGINS` in `.env`.
  2. Open Windows Defender Firewall TCP `443` (and `80` for redirect) **strictly for the Private/Trusted LAN subnet** — never `Any`/Public.
  3. Generate a SAN-enabled local CA certificate (`mkcert <LAN-IP> localhost 127.0.0.1`) and install the root CA on the 5 pilot devices.

---

## 6. Recommendation
Proceed to **live human UAT execution** with the 5 internal students, 1 faculty, and 1 admin on `https://localhost` using the Stage 7 checklists. Only after all `UAT-S*`, `UAT-F*`, and `UAT-A*` cases are signed off as `PASS` should LAN testing or an external coaching-institute pilot begin.
