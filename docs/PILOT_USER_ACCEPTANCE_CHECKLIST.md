# OMEGA SRI V3 — Pilot User Acceptance Checklist

> **Scope Note:** Automated API & Docker E2E checks below were executed and verified. **Manual Real-User UAT** items are marked `[ ] PENDING REAL USER` and must be signed off by actual pilot students, faculty, and the institute administrator before general release.

---

## 1. Institute Administrator Checklist
| Item | Automated / API Check | Live Real-User UAT |
|---|---|---|
| Onboard dedicated pilot institute (`pilot-cohort-01`) | **PASS** (verified in `stage5_live_verify.py`) | [ ] PENDING REAL USER |
| Create Faculty & Student accounts within seat limits | **PASS** (`POST /api/v1/portal/users`) | [ ] PENDING REAL USER |
| Create Batch & enroll students (concurrent-safe) | **PASS** (`POST /api/v1/portal/batches/{id}/enroll`) | [ ] PENDING REAL USER |
| Verify cross-tenant isolation against other institutes | **PASS** (`404` verified) | [ ] PENDING REAL USER |

## 2. Faculty Checklist
| Item | Automated / API Check | Live Real-User UAT |
|---|---|---|
| Sign in & view Institute/Faculty Portal | **PASS** (`GET /api/v1/portal/dashboard`) | [ ] PENDING REAL USER |
| Assign SSC CGL Tier-I CBT to batch with deadline | **PASS** (`POST /api/v1/portal/batches/{id}/assignments`) | [ ] PENDING REAL USER |
| View batch performance & topic weaknesses | **PASS** (`GET /api/v1/portal/batches/{id}/performance`) | [ ] PENDING REAL USER |
| Trigger async Celery batch PDF report & download | **PASS** (`report-async` + `%PDF`) | [ ] PENDING REAL USER |

## 3. Student Checklist (SSC CGL Tier-I Pilot)
| Item | Automated / API Check | Live Real-User UAT |
|---|---|---|
| Register/Login & view assigned Tier-I examination | **PASS** (`GET /api/v1/portal/student/assignments`) | [ ] PENDING REAL USER |
| Full-screen CBT: server timer, section lock, Save/Review/Clear | **PASS** (`tests/test_v3_cbt.py` 7/7 + live API) | [ ] PENDING REAL USER |
| Refresh recovery mid-exam without losing answers | **PASS** (`test_v3_02`) | [ ] PENDING REAL USER |
| View Scorecard, Topic Accuracy & Weakness Diagnosis | **PASS** (`GET /api/v1/cbt/attempts/{id}/result`) | [ ] PENDING REAL USER |
| Generate & download Personalized Study PDF | **PASS** (`%PDF` verified) | [ ] PENDING REAL USER |
| Complete Targeted Practice & Retest (score isolated from CBT) | **PASS** (`tests/test_v3_stage2.py` + live API) | [ ] PENDING REAL USER |
| Desktop & Mobile browser usability check | **CSS/Build PASS** (`npm run build` + responsive CSS) | [ ] PENDING REAL USER |

