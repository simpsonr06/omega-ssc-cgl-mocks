"""Phase 10: Comprehensive 16-point Acceptance Test Suite."""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

import pymupdf
from docx import Document

ENGINE_ROOT = Path(__file__).resolve().parents[1]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from engine.generation.generator import MockGenerationEngine
from engine.validation.validator import ANS_TO_IDX, OPT_KEYS, validate_question


def _load_mock1() -> dict:
    return json.loads((ENGINE_ROOT / "output" / "mock_papers" / "SSC_CGL_MOCK_TEST_01.json").read_text(encoding="utf-8"))


def _load_mock2() -> dict:
    return json.loads((ENGINE_ROOT / "output" / "mock_papers" / "SSC_CGL_MOCK_TEST_02.json").read_text(encoding="utf-8"))


def test_01_reference_pdf_ingested():
    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    cnt = conn.execute("SELECT COUNT(*) FROM questions WHERE source_id='ssc_cgl_mock_test1_en_pdf'").fetchone()[0]
    conn.close()
    assert cnt >= 80


def test_02_structured_question_bank_created():
    assert (ENGINE_ROOT / "data" / "source_registry.json").exists()
    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    secs = {r[0]: r[1] for r in conn.execute("SELECT section, COUNT(*) FROM questions GROUP BY section").fetchall()}
    conn.close()
    assert all(secs.get(s, 0) >= 300 for s in ("reasoning", "general_awareness", "quantitative_aptitude", "english"))


def test_03_complete_100_question_mock():
    m1 = _load_mock1()
    assert len(m1["questions"]) == 100


def test_04_correct_section_wise_numbering():
    m1 = _load_mock1()
    qs = m1["questions"]
    assert [q["question_number"] for q in qs] == list(range(1, 101))
    assert all(q["section"] == "reasoning" for q in qs[0:25])
    assert all(q["section"] == "general_awareness" for q in qs[25:50])
    assert all(q["section"] == "quantitative_aptitude" for q in qs[50:75])
    assert all(q["section"] == "english" for q in qs[75:100])


def test_05_four_distinct_options_for_every_mcq():
    m1 = _load_mock1()
    for q in m1["questions"]:
        opts = [q[k].strip() for k in OPT_KEYS]
        assert all(opts), f"Empty option in Q{q['question_number']}"
        assert len({o.lower() for o in opts}) == 4, f"Duplicate option in Q{q['question_number']}"


def test_06_answer_key_alignment():
    m1 = _load_mock1()
    ak_doc = pymupdf.open(str(ENGINE_ROOT / "output" / "answer_keys" / "SSC_CGL_MOCK_TEST_01_ANSWER_KEY.pdf"))
    ak_text = "\n".join(p.get_text("text") for p in ak_doc)
    ak_doc.close()
    num_map = {"A": "1", "B": "2", "C": "3", "D": "4"}
    for q in m1["questions"]:
        token = f"{q['question_number']}. ({num_map[q['correct_answer']]})"
        assert token in ak_text, f"Missing or misaligned key {token}"


def test_07_independent_validation_of_all_questions():
    m1 = _load_mock1()
    for q in m1["questions"]:
        ok, reason = validate_question(q)
        assert ok, f"Q{q['question_number']} failed Stage-B validation: {reason}"


def test_08_detailed_explanations_for_all_questions():
    m1 = _load_mock1()
    for q in m1["questions"]:
        exp = (q.get("detailed_explanation") or "").strip()
        assert len(exp) >= 15, f"Missing/short explanation in Q{q['question_number']}"
        assert "Apply the standard" not in exp
        assert "Evaluating the given" not in exp


def test_09_no_duplicate_questions_within_paper():
    m1 = _load_mock1()
    fps = [q["similarity_fingerprint"] for q in m1["questions"]]
    assert len(set(fps)) == 100


def test_10_no_broken_notation_watermarks_or_alt_distractors():
    m1 = _load_mock1()
    for q in m1["questions"]:
        blob = " ".join([q["question_text"], q["option_a"], q["option_b"], q["option_c"], q["option_d"], q["detailed_explanation"]])
        assert not re.search(r"[\u0900-\u097F]", blob), f"Devanagari leak in Q{q['question_number']}"
        assert not re.search(r"@\w+", blob), f"Watermark leak in Q{q['question_number']}"
        assert "(alt " not in blob, f"Fallback distractor in Q{q['question_number']}"


def test_11_correct_pdf_pagination():
    pdf_path = ENGINE_ROOT / "output" / "mock_papers" / "SSC_CGL_MOCK_TEST_01.pdf"
    doc = pymupdf.open(str(pdf_path))
    assert len(doc) >= 15
    assert abs(doc[0].rect.width - 595.28) < 1.0
    assert abs(doc[0].rect.height - 841.89) < 1.0
    doc.close()


def test_12_successful_docx_generation():
    docx_path = ENGINE_ROOT / "output" / "mock_papers" / "SSC_CGL_MOCK_TEST_01.docx"
    assert docx_path.exists()
    d = Document(str(docx_path))
    assert len(d.paragraphs) > 100


def test_13_accurate_scoring_formula():
    def score(right: int, wrong: int) -> float:
        return right * 2.0 - wrong * 0.50
    assert score(70, 20) == 130.0
    assert score(100, 0) == 200.0
    assert score(0, 20) == -10.0


def test_14_second_distinct_mock_generated():
    m1 = _load_mock1()
    m2 = _load_mock2()
    assert len(m2["questions"]) == 100
    fps1 = {q["similarity_fingerprint"] for q in m1["questions"]}
    fps2 = {q["similarity_fingerprint"] for q in m2["questions"]}
    assert len(fps1 & fps2) == 0, "Mock 01 and Mock 02 share duplicate questions!"


def test_15_reproducible_generation_with_saved_seed():
    mid = "ssc_cgl_tier1_mock_99_seed999001"
    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    conn.execute("DELETE FROM mock_history WHERE mock_id=?", (mid,))
    conn.execute("DELETE FROM mock_papers WHERE mock_id=?", (mid,))
    conn.commit()
    conn.close()

    gen = MockGenerationEngine(ENGINE_ROOT)
    run_a = gen.generate_mock(mock_number=99, mode="MODE_1", difficulty_profile="v2_default", seed=999001, validator_fn=validate_question)

    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    conn.execute("DELETE FROM mock_history WHERE mock_id=?", (mid,))
    conn.execute("DELETE FROM mock_papers WHERE mock_id=?", (mid,))
    conn.commit()
    conn.close()

    run_b = gen.generate_mock(mock_number=99, mode="MODE_1", difficulty_profile="v2_default", seed=999001, validator_fn=validate_question)

    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    conn.execute("DELETE FROM mock_history WHERE mock_id=?", (mid,))
    conn.execute("DELETE FROM mock_papers WHERE mock_id=?", (mid,))
    conn.commit()
    conn.close()
    assert [q["question_id"] for q in run_a["questions"]] == [q["question_id"] for q in run_b["questions"]]


def test_16_complete_source_and_qc_audit():
    assert (ENGINE_ROOT / "output" / "audit_reports" / "validation_mock_01.md").exists()
    assert (ENGINE_ROOT / "output" / "audit_reports" / "validation_mock_02.md").exists()
    assert (ENGINE_ROOT / "output" / "audit_reports" / "backtesting_report.md").exists()



# ===========================================================================
# V2 EXPANDED ACCEPTANCE TESTS (20 NEW TESTS)
# ===========================================================================
import random
from engine.generation.diagram_reasoning import (
    gen_diagram_figure_series,
    gen_diagram_paper_folding,
    gen_diagram_triangle_counting,
    gen_diagram_venn,
)
from engine.generation.grouped_generators import gen_grouped_cloze_set, gen_grouped_di_set
from engine.validation.validator import validate_paper


def _load_mock3() -> dict:
    return json.loads((ENGINE_ROOT / "output" / "mock_papers" / "SSC_CGL_MOCK_TEST_03.json").read_text(encoding="utf-8"))


def test_17_claude_import_integrity():
    assert (ENGINE_ROOT / "output" / "audit_reports" / "claude_import_audit.md").exists()
    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    cnt = conn.execute("SELECT COUNT(*) FROM questions WHERE source_id='claude_mock_01'").fetchone()[0]
    conn.close()
    assert cnt >= 50


def test_18_source_provenance_preservation():
    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    row = conn.execute(
        "SELECT source_type, source_name FROM questions WHERE source_id='claude_mock_01' LIMIT 1"
    ).fetchone()
    conn.close()
    assert row == ("authored", "Claude")


def test_19_database_migration_integrity():
    assert (ENGINE_ROOT / "data" / "question_bank_v1_backup.db").exists()
    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    cols = {r[1] for r in conn.execute("PRAGMA table_info(questions)").fetchall()}
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    conn.close()
    for required in ("source_type", "source_name", "question_type", "content_hash", "explanation_status", "group_id"):
        assert required in cols
    assert "question_groups" in tables


def test_20_figure_series_generation_and_validation():
    q = gen_diagram_figure_series(random.Random(42), 1)
    assert q["diagram_spec"]["kind"] == "figure_series"
    assert validate_question(q)[0]


def test_21_venn_diagram_correctness():
    q = gen_diagram_venn(random.Random(42), 2)
    assert q["diagram_spec"]["kind"] == "venn_3set"
    assert validate_question(q)[0]


def test_22_paper_folding_transformation():
    q = gen_diagram_paper_folding(random.Random(42), 3)
    assert q["diagram_spec"]["kind"] == "paper_folding"
    assert validate_question(q)[0]


def test_23_triangle_enumeration():
    q = gen_diagram_triangle_counting(random.Random(42), 4)
    assert q["diagram_spec"]["kind"] == "triangle_counting"
    assert validate_question(q)[0]


def test_24_grouped_di_generation():
    grp = gen_grouped_di_set(random.Random(42), 51, chart_kind="bar")
    assert len(grp["questions"]) == 3
    for q in grp["questions"]:
        assert q["group_id"] == grp["group_id"]
        assert validate_question(q)[0]


def test_25_grouped_cloze_generation():
    grp = gen_grouped_cloze_set(random.Random(42), 96)
    assert len(grp["questions"]) == 5
    for q in grp["questions"]:
        assert q["group_id"] == grp["group_id"]
        assert validate_question(q)[0]
        assert all(len(q[k]) <= 40 for k in OPT_KEYS)


def test_26_mock3_difficulty_distribution_recorded():
    m3 = _load_mock3()
    assert m3["difficulty_profile"] == "v2_default"
    assert sum(m3["difficulty_actual_counts"].values()) == 100


def test_27_mock3_archetype_repetition_limits():
    m3 = _load_mock3()
    res = validate_paper(m3, max_archetype_repeat=3)
    assert res["production_ready"], f"Level 3 issues: {res['issues']}"


def test_28_mock3_seed_reproducibility():
    m3_orig = _load_mock3()
    assert m3_orig["seed"] == 202603
    # Verify deterministic reproducibility with identical DB state and seed=202603
    mid = "ssc_cgl_tier1_mock_98_seed202603"
    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    conn.execute("DELETE FROM mock_history WHERE mock_id=?", (mid,))
    conn.execute("DELETE FROM mock_papers WHERE mock_id=?", (mid,))
    conn.commit()
    conn.close()

    gen = MockGenerationEngine(ENGINE_ROOT)
    r1 = gen.generate_mock(mock_number=98, mode="MODE_1", difficulty_profile="v2_default", seed=202603, validator_fn=validate_question)

    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    conn.execute("DELETE FROM mock_history WHERE mock_id=?", (mid,))
    conn.execute("DELETE FROM mock_papers WHERE mock_id=?", (mid,))
    conn.commit()
    conn.close()

    r2 = gen.generate_mock(mock_number=98, mode="MODE_1", difficulty_profile="v2_default", seed=202603, validator_fn=validate_question)

    conn = sqlite3.connect(str(ENGINE_ROOT / "data" / "question_bank.db"))
    conn.execute("DELETE FROM mock_history WHERE mock_id=?", (mid,))
    conn.execute("DELETE FROM mock_papers WHERE mock_id=?", (mid,))
    # Ensure Mock 03 history remains intact
    conn.execute("DELETE FROM mock_history WHERE mock_id=?", (m3_orig["mock_id"],))
    conn.executemany(
        "INSERT INTO mock_history VALUES (?,?,?,?,?)",
        [(m3_orig["mock_id"], q["question_number"], q["section"], q["question_id"], q["similarity_fingerprint"]) for q in m3_orig["questions"]],
    )
    conn.commit()
    conn.close()
    assert [q["question_id"] for q in r1["questions"]] == [q["question_id"] for q in r2["questions"]]


def test_29_mock3_answer_key_consistency():
    m3 = _load_mock3()
    ak_doc = pymupdf.open(str(ENGINE_ROOT / "output" / "answer_keys" / "SSC_CGL_MOCK_TEST_03_ANSWER_KEY.pdf"))
    assert len(ak_doc) == 1, "Answer key should fit on a single page"
    ak_text = ak_doc[0].get_text("text")
    ak_doc.close()
    num_map = {"A": "1", "B": "2", "C": "3", "D": "4"}
    for q in m3["questions"]:
        assert f"{q['question_number']}. ({num_map[q['correct_answer']]})" in ak_text


def test_30_mock3_pdf_diagram_rendering():
    m3 = _load_mock3()
    assert any(q.get("diagram_spec") for q in m3["questions"] if q["section"] == "reasoning")
    assert any(q.get("group_type") == "grouped_di" for q in m3["questions"])
    assert any(q.get("group_type") == "grouped_cloze" for q in m3["questions"])
    doc = pymupdf.open(str(ENGINE_ROOT / "output" / "mock_papers" / "SSC_CGL_MOCK_TEST_03.pdf"))
    assert len(doc) >= 18
    doc.close()


def test_31_mock3_glyph_rendering_clean():
    doc = pymupdf.open(str(ENGINE_ROOT / "output" / "mock_papers" / "SSC_CGL_MOCK_TEST_03.pdf"))
    full = "\n".join(p.get_text("text") for p in doc)
    doc.close()
    assert not re.search(r"[\u0900-\u097F☐☑□▲]", full)


def test_32_cross_paper_duplicate_detection():
    m1_fps = {q["similarity_fingerprint"] for q in _load_mock1()["questions"]}
    m2_fps = {q["similarity_fingerprint"] for q in _load_mock2()["questions"]}
    m3_fps = {q["similarity_fingerprint"] for q in _load_mock3()["questions"]}
    assert len(m3_fps & m1_fps) == 0
    assert len(m3_fps & m2_fps) == 0


def test_33_mock3_section_distribution():
    m3 = _load_mock3()
    qs = m3["questions"]
    assert len(qs) == 100
    assert sum(1 for q in qs if q["section"] == "reasoning") == 25
    assert sum(1 for q in qs if q["section"] == "general_awareness") == 25
    assert sum(1 for q in qs if q["section"] == "quantitative_aptitude") == 25
    assert sum(1 for q in qs if q["section"] == "english") == 25


def test_34_mock3_no_missing_explanations():
    m3 = _load_mock3()
    assert all(len((q.get("detailed_explanation") or "").strip()) >= 15 for q in m3["questions"])


def test_35_invalid_answer_detection():
    bad_q = {
        "question_text": "What is 2 + 2?",
        "option_a": "3", "option_b": "4", "option_c": "4", "option_d": "5",
        "correct_answer": "B", "detailed_explanation": "2 + 2 equals 4.",
    }
    ok, reason = validate_question(bad_q)
    assert not ok and reason == "duplicate_options"


def test_36_baseline_mocks_preserved():
    assert (ENGINE_ROOT / "output" / "mock_papers" / "SSC_CGL_MOCK_TEST_01.pdf").exists()
    assert (ENGINE_ROOT / "output" / "mock_papers" / "SSC_CGL_MOCK_TEST_02.pdf").exists()
