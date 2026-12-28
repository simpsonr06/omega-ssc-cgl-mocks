# SSC CGL Tier-I Mock Examination Generation System

A reusable, source-grounded SSC CGL Tier-I examination research, question-bank management, intelligent mock-paper generation, independent Stage-B validation, and professional PDF/DOCX publishing engine.

## Installation (Windows, CPU-only, no paid APIs)
```powershell
pip install -r requirements.txt
```

## Quick Start
1. **Run starter ingestion (Phases 2–3):**
   ```powershell
   python engine/ingestion/run_starter_ingestion.py
   ```
2. **Run historical trend analysis (Phase 4):**
   ```powershell
   python main.py trend-analysis
   ```
3. **Generate Mock Test 01 with a reproducible seed (Phases 5–7):**
   ```powershell
   python main.py generate --mock-number 1 --mode MODE_1 --seed 202601
   ```
4. **Generate Mock Test 02 (distinct paper):**
   ```powershell
   python main.py generate --mock-number 2 --mode MODE_7 --difficulty actual_exam_simulation --seed 202602
   ```
5. **Run historical holdout backtesting & 100-point benchmark (Phase 8):**
   ```powershell
   python main.py backtest
   ```
6. **Run all 16 Acceptance Tests (Phase 10):**
   ```powershell
   pytest tests/ -v
   ```

## Outputs
- `output/mock_papers/SSC_CGL_MOCK_TEST_NN.pdf` — Print-ready A4 Navy/Yellow/White examination booklet
- `output/mock_papers/SSC_CGL_MOCK_TEST_NN.docx` — Editable Word document
- `output/answer_keys/SSC_CGL_MOCK_TEST_NN_ANSWER_KEY.pdf` — Standalone Answer Key & Scorecard
- `output/audit_reports/validation_mock_NN.md` — Source provenance & Stage-B rejection audit
- `output/audit_reports/backtesting_report.md` — 2024→2026 holdout backtest & benchmark report

