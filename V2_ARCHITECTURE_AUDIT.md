# SSC CGL Mock Engine V2 — Repository & Architecture Audit

## 1. Current Repository & Database State
- **Engine Root:** `D:\Simpson\Exam\SSC CGL\SSC_CGL_MOCK_ENGINE\`
- **Database:** `data/question_bank.db` (SQLite, **7,129** rows in `questions`, **53** rows in `sources`, **2** baseline mocks in `mock_papers` / `mock_history`).
- **Baseline Mocks (Protected — Do Not Overwrite):**
  - Mock 01: `ssc_cgl_tier1_mock_01_seed202601` (`MODE_1`, `seed=202601`)
  - Mock 02: `ssc_cgl_tier1_mock_02_seed202602` (`MODE_7`, `seed=202602`)
- **Current `questions` Columns (29):** `question_id`, `section`, `subject`, `topic`, `subtopic`, `archetype`, `question_text`, `option_a..d`, `correct_answer`, `detailed_explanation`, `shortcut_method`, `common_mistake`, `difficulty`, `difficulty_basis`, `estimated_solving_time_sec`, `source_id`, `original_or_transformed`, `verification_status`, `date_added`, `similarity_fingerprint`, `concept_fingerprint`, `passage_group_id`, `passage_text`, `table_json`, `diagram_spec`, `metadata_json`.

## 2. How V1 Works (and Its Limitations)
1. **Classification (`engine/classification/classifier.py`):** Keyword-based `TOPIC_RULES` + `sanitize_english_text()` (strips Devanagari, `@\w+`, `[SSC CGL ...]`, `☐`) + difficulty from RankiQSSC `% Attempted Right` or word-count heuristic.
2. **Generation (`engine/generation/generator.py` & `parametric_generators.py`):**
   - Excludes `reference_mock`, selects from `questions` with `passage_group_id IS NULL`, and uses 13 Quant + 12 Reasoning parametric generators (capped at 2 per archetype in Stage A1, 3 in Stage A3).
   - **Limitation 1 (Explained Quant/Reasoning Bottleneck):** In `question_bank.db`, `english` (1,349) and `general_awareness` (1,347) have rich explanations, whereas `quantitative_aptitude` (19) and `reasoning` (20) only have explanations in the excluded `reference_mock`. Thus 100% of Quant & Reasoning in Mock 01/02 came from 25 parametric templates.
   - **Limitation 2 (Missing Diagram Variety):** Only Mirror Image and Cube Net exist; missing **Figure Series**, **Venn Diagrams**, **Paper Folding**, and **Triangle Counting**.
   - **Limitation 3 (No Grouped Sets):** `generator.py` filters `passage_group_id IS NULL`, so **Grouped DI** (1 chart/table → 3 MCQs) and **Grouped Cloze Test** (1 passage → 5 blanks) are not generated.
   - **Limitation 4 (Difficulty Calibration):** V1 does not enforce the `25% Easy / 55% Moderate / 20% Hard` target profile or multi-factor difficulty scoring across steps, complexity, and solving time.
3. **Validation (`engine/validation/validator.py`):** Stage-B checks structure, 4 distinct options, Devanagari/watermark/garbled-equation rejection, SymPy/logic checks for parametric items, and non-null explanation (`>= 15` chars). Lacks 3-level reporting (Individual / Independent Solver / Complete Paper) and grouped-set consistency checks.
4. **Publishing (`engine/publishing/pdf_publisher.py`, `docx_publisher.py`):** Navy/Yellow/White A4 ReportLab PDF + standalone Answer Key PDF + DOCX. Needs vector renderers for the 4 new Reasoning diagrams, Bar/Pie/Line DI charts, and grouped Cloze/DI flowables.

## 3. Claude Source Directory Inventory (`D:\Simpson\Exam\SSC CGL\sample\files`)
All 5 source files are present and will be treated strictly **read-only**:
- `SSC_CGL_Mock_01.docx` (199,180 bytes)
- `SSC_CGL_Mock_01.pdf` (265,551 bytes, 26 pages)
- `SSC_CGL_Mock_01_Answer_Key.pdf` (59,115 bytes, 2 pages)
- `SSC_CGL_Mock_01_Ledger.csv` (29,090 bytes, 100 rows)
- `SSC_CGL_Mock_01_Report.pdf` (65,220 bytes, 3 pages)

**Key Correspondence Finding:** `SSC_CGL_Mock_01_Ledger.csv` contains 100 rows of structured metadata (`Q`, `Section`, `Topic`, `Difficulty`, `Correct option`, `Source basis`, `Source reference`, `Checked on`, `Validation`, `Issue`), **not** the question stems/options/explanations. Therefore, Phase 3 will parse stems, options, passages, and explanations from `SSC_CGL_Mock_01.docx` (cross-checked against `SSC_CGL_Mock_01.pdf` and `SSC_CGL_Mock_01_Answer_Key.pdf`) and join them on `Q` (1–100) with `SSC_CGL_Mock_01_Ledger.csv`.

## 4. Proposed V2 Architecture & Migration Risks
- **Schema Migration (Additive & Non-Destructive):** Backup `question_bank.db` first, then `ALTER TABLE questions ADD COLUMN ...` for V2 provenance fields (`source_type`, `source_name`, `source_year`, `source_shift`, `verified_by`, `question_type`, `generator_id`, `content_hash`, `explanation_status`, `group_id`) plus `question_groups` table for Grouped DI & Grouped Cloze sets. All 7,129 existing rows are backfilled in a transaction without altering existing IDs or `mock_history`.
- **Risk Mitigation:**
  - *Baseline preservation:* Mock 01 & 02 files and DB history rows are never touched.
  - *Trust hierarchy:* Claude-authored items are tagged `source_type='authored'`, `source_name='Claude'`, `verification_status='pending'` until independently verified, and never labeled as PYQs.
  - *Visual accuracy:* All new diagrams (Figure Series, Venn, Paper Folding, Triangle Counting) and DI charts use deterministic coordinate/set/enumeration algorithms so the diagram and the verified answer cannot diverge.

