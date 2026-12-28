# OMEGA SRI V3 — Stage 7 Defect Register

| Defect ID | Severity | Component | Description | Status | Verification |
|---|---|---|---|---|---|
| `DEF-001` | **P2** (Major Usability) | Frontend (`App.tsx`, `api.ts`) | Study Viewer (`study_view`) and Institute Batch table lacked an authenticated Blob-download button for Study PDFs and Batch Report PDFs (plain links cannot send the JWT `Authorization` header). | **FIXED** | Added `downloadAuthedPdf()` in `api.ts` + **Download PDF** / **Report PDF** buttons in `App.tsx`; `tsc -b && vite build` passed (`541ms`). |
| `UAT-UX-01` | **P2** (Role Routing) | Frontend (`App.tsx`) | All 4 roles were redirected to `"catalog"` (Student Exam Library) after login/refresh, and non-students saw student `"Learning Dashboard"` controls. | **FIXED** | Added `routeByRole()` on login & session restore (`student`→`catalog`, `faculty`/`institute_admin`→`institute`, `super_admin`→`admin`) and removed student controls from non-student topbars. |
| `UAT-UX-02` | **P2** (Admin/Faculty UI) | Frontend (`App.tsx`, `api.ts`) | Institute Admin & Faculty portals lacked UI forms for user creation, student enrollment, batch archiving, and paper/due-date selection (`Assign Mock 01` was hardcoded). | **FIXED** | Added Admin Create User & Create Batch forms, Enroll Student selector, Archive/Restore toggle, and dynamic Exam Paper + Due Date assignment controls. |
| `UAT-SEC-01` | **P3** (Ownership) | Backend (`portal/router.py`) | Faculty could create/archive or access any batch in their tenant rather than only batches assigned to `faculty_user_id == user.id`. | **FIXED** | Restricted `POST/PATCH /batches` to `institute_admin` and scoped all faculty batch routes via `_get_authorized_batch()` (`403` on unassigned batches); verified in `test_v3_stage7_rbac.py`. |
| `DEF-002` | **P3** (Minor / Env) | TLS (`deploy/certs/`) | Localhost Nginx uses a self-signed certificate; browsers display a one-time security warning. | **OPEN (Expected for Localhost)** | Documented CA/Mkcert trust steps for later LAN testing in `STAGE7_INTERNAL_PILOT_REPORT.md`. |
| `DEF-003` | **P3** (Minor / Scale) | API (`backend/app.py`) | `/api/v1/auth/*` rate limiter uses in-memory per-process buckets (`60/min` per IP). | **OPEN (Deferred)** | Acceptable for 1-worker 5-student internal pilot; move to Redis before multi-worker scaling. |

**P0 / P1 Critical Defects Found:** `0`.

