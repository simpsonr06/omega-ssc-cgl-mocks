"""Generate and publish SSC CGL Mock Test papers (Phases 5–7)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from engine.generation.generator import MockGenerationEngine
from engine.publishing.docx_publisher import publish_docx
from engine.publishing.pdf_publisher import publish_pdf
from engine.validation.validator import validate_question, write_validation_report


def generate_and_publish(
    mock_number: int = 1,
    mode: str = "MODE_1",
    difficulty: str | None = None,
    seed: int | None = None,
    include_diagrams: bool = True,
) -> dict[str, Path]:
    gen = MockGenerationEngine(ENGINE_ROOT)
    paper = gen.generate_mock(
        mock_number=mock_number,
        mode=mode,
        difficulty_profile=difficulty,
        seed=seed,
        include_diagrams=include_diagrams,
        validator_fn=validate_question,
    )

    json_path = ENGINE_ROOT / "output" / "mock_papers" / f"SSC_CGL_MOCK_TEST_{mock_number:02d}.json"
    pdf_path = ENGINE_ROOT / "output" / "mock_papers" / f"SSC_CGL_MOCK_TEST_{mock_number:02d}.pdf"
    docx_path = ENGINE_ROOT / "output" / "mock_papers" / f"SSC_CGL_MOCK_TEST_{mock_number:02d}.docx"
    ak_pdf_path = ENGINE_ROOT / "output" / "answer_keys" / f"SSC_CGL_MOCK_TEST_{mock_number:02d}_ANSWER_KEY.pdf"
    audit_dir = ENGINE_ROOT / "output" / "audit_reports"

    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(paper, indent=2, ensure_ascii=False), encoding="utf-8")

    publish_pdf(paper, pdf_path, ak_pdf_path)
    publish_docx(paper, docx_path)
    audit_md = write_validation_report(paper, audit_dir)

    return {
        "json": json_path,
        "pdf": pdf_path,
        "docx": docx_path,
        "answer_key_pdf": ak_pdf_path,
        "audit_md": audit_md,
    }


if __name__ == "__main__":
    outs = generate_and_publish(mock_number=1, mode="MODE_1", seed=202601)
    for k, v in outs.items():
        print(f"{k}: {v}")

