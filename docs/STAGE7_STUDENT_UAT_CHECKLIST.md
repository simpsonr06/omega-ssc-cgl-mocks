# OMEGA SRI V3 — Stage 7 Student UAT Checklist (5-Student Cohort)

> **Instructions:** Each of the 5 internal pilot students (`pilot.student01`–`pilot.student05`) must execute the test cases below on **https://localhost** (accepting the local self-signed certificate) and record actual outcomes. **Do not mark PASS until a human tester executes the case.**

## Assigned Tester Accounts
- `STU-01`: `pilot.student01@omega-internal.local`
- `STU-02`: `pilot.student02@omega-internal.local`
- `STU-03`: `pilot.student03@omega-internal.local`
- `STU-04`: `pilot.student04@omega-internal.local`
- `STU-05`: `pilot.student05@omega-internal.local`

## Executable Student Test Cases

| Case ID | Workflow Step | Tester ID | Date | Expected Result | Actual Result | Status | Feedback |
|---|---|---|---|---|---|---|---|
| `UAT-S01` | Login, logout & dashboard navigation | `STU-01..05` | — | Student signs in, views Exam Library & Assigned Exams, signs out cleanly | Pending human execution | **NOT TESTED** | — |
| `UAT-S02` | Student account & profile check | `STU-01..05` | — | Topbar shows student name; only own history/assignments visible | Pending human execution | **NOT TESTED** | — |
| `UAT-S05` | Exam assignment & availability | `STU-01..05` | — | `tier1_s1_mock_01` appears under "Assigned by Your Institute" | Pending human execution | **NOT TESTED** | — |
| `UAT-S06` | CBT instructions & exam start | `STU-01..05` | — | Instructions show 100 Qs, 60 min, +2/-0.5, and enter full-screen CBT | Pending human execution | **NOT TESTED** | — |
| `UAT-S07` | Question navigation, answer saving & review | `STU-01..05` | — | Save & Next, Previous, Mark for Review, Clear Response update palette | Pending human execution | **NOT TESTED** | — |
| `UAT-S08` | Server timer & sectional locking | `STU-01..05` | — | Section timer counts down; expired/locked section blocks edits | Pending human execution | **NOT TESTED** | — |
| `UAT-S09` | Refresh recovery & submission | `STU-01..05` | — | Browser F5 resumes same attempt with saved answers; Submit locks exam | Pending human execution | **NOT TESTED** | — |
| `UAT-S10` | Result & score calculations | `STU-01..05` | — | Scorecard matches +2/-0.5 marking and section breakdown | Pending human execution | **NOT TESTED** | — |
| `UAT-S11` | Topic/subtopic weakness diagnosis | `STU-01..05` | — | Weak topics list probable error class, confidence, and evidence | Pending human execution | **NOT TESTED** | — |
| `UAT-S12` | Personalized study package creation | `STU-01..05` | — | "Generate Study Packages" creates topic mastery guide on Dashboard | Pending human execution | **NOT TESTED** | — |
| `UAT-S13` | PDF download & content quality | `STU-01..05` | — | "Download PDF" downloads valid OMEGA study PDF with verified examples | Pending human execution | **NOT TESTED** | — |
| `UAT-S14` | Targeted practice & difficulty adaptation | `STU-01..05` | — | Practice set adapts difficulty and shows explanations after submit | Pending human execution | **NOT TESTED** | — |
| `UAT-S15` | Retest & improvement history | `STU-01..05` | — | Retest delta displays vs CBT baseline without altering CBT mock score | Pending human execution | **NOT TESTED** | — |
