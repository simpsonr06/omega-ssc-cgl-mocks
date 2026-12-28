# OMEGA SRI V3 — Stage 7 Faculty & Institute Admin UAT Checklist

> **Instructions:** To be executed by the internal pilot Institute Admin (`pilot.admin@omega-internal.local`) and Faculty Lead (`pilot.faculty@omega-internal.local`) on **https://localhost**.

| Case ID | Role | Workflow Step | Tester ID | Date | Expected Result | Actual Result | Status | Feedback |
|---|---|---|---|---|---|---|---|---|
| `UAT-F03` | Faculty | Faculty account & permissions | `FAC-01` | — | Can access Institute Portal; `403` on Admin/Super-Admin actions | Pending human execution | **NOT TESTED** | — |
| `UAT-A04` | Admin / Faculty | Batch creation & student enrollment | `ADM-01` / `FAC-01` | — | Batch `PILOT-CGL26` visible with 5 enrolled students | Pending human execution | **NOT TESTED** | — |
| `UAT-F05` | Faculty | Exam assignment & availability | `FAC-01` | — | Assigning `tier1_s1_mock_01` makes it appear for all 5 students | Pending human execution | **NOT TESTED** | — |
| `UAT-F16` | Faculty | Batch reporting (Live + Async PDF) | `FAC-01` | — | Performance table shows real student scores; "Report PDF" downloads `%PDF` | Pending human execution | **NOT TESTED** | — |
| `UAT-S17` | Admin / Faculty | Institute isolation & access control | `ADM-01` / `FAC-01` | — | Cross-tenant batch/student queries return `404`; student portal access returns `403` | Pending human execution | **NOT TESTED** | — |
