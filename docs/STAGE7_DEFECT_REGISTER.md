# OMEGA SRI V3 — Stage 7 Defect Register

| Defect ID | Severity | Component | Description | Status | Verification |
|---|---|---|---|---|---|
| `DEF-001` | **P2** (Major Usability) | Frontend (`App.tsx`, `api.ts`) | Study Viewer (`study_view`) and Institute Batch table lacked an authenticated Blob-download button for Study PDFs and Batch Report PDFs (plain links cannot send the JWT `Authorization` header). | **FIXED** | Added `downloadAuthedPdf()` in `api.ts` + **Download PDF** / **Report PDF** buttons in `App.tsx`; `tsc -b && vite build` passed (`541ms`). |
| `DEF-002` | **P3** (Minor / Env) | TLS (`deploy/certs/`) | Localhost Nginx uses a self-signed certificate; browsers display a one-time security warning. | **OPEN (Expected for Localhost)** | Documented CA/Mkcert trust steps for later LAN testing in `STAGE7_INTERNAL_PILOT_REPORT.md`. |
| `DEF-003` | **P3** (Minor / Scale) | API (`backend/app.py`) | `/api/v1/auth/*` rate limiter uses in-memory per-process buckets (`60/min` per IP). | **OPEN (Deferred)** | Acceptable for 1-worker 5-student internal pilot; move to Redis before multi-worker scaling. |

**P0 / P1 Critical Defects Found:** `0`.
