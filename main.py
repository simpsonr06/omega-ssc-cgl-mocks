"""SSC CGL Tier-I Mock Examination Generation System — Unified CLI."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from engine.generation.generator import MockGenerationEngine
from engine.publishing.docx_publisher import publish_docx
from engine.publishing.omega_publisher import publish_omega_pdf
from engine.publishing.pdf_publisher import publish_pdf
from engine.trend_analysis.analyzer import run_trend_analysis
from engine.validation.backtester import run_holdout_backtest, score_mock_paper
from engine.validation.validator import validate_question, write_validation_report


def cmd_generate(args: argparse.Namespace) -> None:
    gen = MockGenerationEngine(ENGINE_ROOT)
    topic_weights = json.loads(args.topic_weights) if args.topic_weights else None

    paper = gen.generate_mock(
        mock_number=args.mock_number,
        mode=args.mode,
        difficulty_profile=args.difficulty,
        seed=args.seed,
        topic_weights=topic_weights,
        include_diagrams=not args.no_diagrams,
        cutoff_date=args.cutoff_date,
        validator_fn=validate_question,
        series_number=args.series,
        max_archetype_repeat=args.max_archetype_repeat,
    )

    n = args.mock_number
    out_base = Path(args.output_dir) if args.output_dir else (ENGINE_ROOT / "output")
    json_path = out_base / "mock_papers" / f"SSC_CGL_MOCK_TEST_{n:02d}.json"
    pdf_path = out_base / "mock_papers" / f"SSC_CGL_MOCK_TEST_{n:02d}.pdf"
    docx_path = out_base / "mock_papers" / f"SSC_CGL_MOCK_TEST_{n:02d}.docx"
    ak_pdf_path = out_base / "answer_keys" / f"SSC_CGL_MOCK_TEST_{n:02d}_ANSWER_KEY.pdf"
    audit_dir = out_base / "audit_reports"

    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(paper, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.theme == "classic":
        publish_pdf(paper, pdf_path, ak_pdf_path)
    else:
        publish_omega_pdf(paper, pdf_path, ak_pdf_path, theme=args.theme)
    if not args.no_docx:
        publish_docx(paper, docx_path)
    audit_md = write_validation_report(paper, audit_dir)

    trend_path = ENGINE_ROOT / "data" / "historical_analysis" / "trend_summary.json"
    trend_data = json.loads(trend_path.read_text(encoding="utf-8")) if trend_path.exists() else {}
    bench = score_mock_paper(paper, trend_data)

    print(f"Generated Mock Test {n:02d} (seed={paper['seed']}, mode={paper['mode']}, score={bench['total_score']}/100)")
    print(f"  PDF:        {pdf_path}")
    print(f"  Answer Key: {ak_pdf_path}")
    if not args.no_docx:
        print(f"  DOCX:       {docx_path}")
    print(f"  Audit:      {audit_md}")


def main() -> None:
    parser = argparse.ArgumentParser(description="SSC CGL Tier-I Mock Examination Generation System")
    sub = parser.add_subparsers(dest="command", required=True)

    p_gen = sub.add_parser("generate", help="Generate and publish a full 100-question SSC CGL Tier-I mock test")
    p_gen.add_argument("--mock-number", type=int, required=True, help="Mock test number (e.g., 1, 2, 3)")
    p_gen.add_argument("--mode", default="MODE_1", choices=["MODE_1", "MODE_2", "MODE_3", "MODE_4", "MODE_5", "MODE_6", "MODE_7"])
    p_gen.add_argument("--difficulty", default=None, choices=["v2_default", "easy", "moderate", "difficult", "balanced", "actual_exam_simulation", "high_difficulty_practice"])
    p_gen.add_argument("--seed", type=int, default=None, help="Random seed for reproducible generation")
    p_gen.add_argument("--topic-weights", default=None, help="JSON dict of topic weights for MODE_5")
    p_gen.add_argument("--cutoff-date", default=None, help="Current affairs cutoff date (YYYY-MM-DD)")
    p_gen.add_argument("--no-diagrams", action="store_true", help="Exclude vector diagram questions")
    p_gen.add_argument("--no-docx", action="store_true", help="Skip DOCX output")
    p_gen.add_argument("--theme", default="classic", choices=["classic", "omega_forest_ochre", "omega_navy_bronze"])
    p_gen.add_argument("--output-dir", default=None, help="Optional custom output directory")
    p_gen.add_argument("--series", type=int, default=1, help="Series number (e.g., 1 or 2)")
    p_gen.add_argument("--max-archetype-repeat", type=int, default=2, help="Max repeats per parametric archetype")
    p_gen.set_defaults(func=cmd_generate)

    p_tr = sub.add_parser("trend-analysis", help="Run Phase 4 historical trend analysis")
    p_tr.set_defaults(func=lambda _: print(json.dumps(run_trend_analysis(ENGINE_ROOT / "data" / "question_bank.db", ENGINE_ROOT / "data" / "historical_analysis")["cycles_analyzed"])))

    p_bt = sub.add_parser("backtest", help="Run Phase 8 holdout backtesting and benchmarking")
    p_bt.set_defaults(func=lambda _: print(json.dumps(run_holdout_backtest(ENGINE_ROOT), indent=2)))

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

