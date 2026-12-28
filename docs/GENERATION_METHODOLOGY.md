# Mock Generation Methodology

## Two-Stage Pipeline
1. **Stage A — Generation / Selection:** Depending on the selected mode (`MODE_1` through `MODE_7`), questions are either selected from verified non-E bank entries (with strict cross-mock and intra-mock diversity checks) or parametrically/conceptually synthesized from verified SSC archetypes.
2. **Stage B — Independent Validation Gate:** Every candidate question is independently verified before entering a paper:
   - **Quantitative Aptitude:** Independent Python/SymPy solver verifies numerical answer, uniqueness among 4 options, and step-by-step math.
   - **Reasoning:** Deterministic solvers verify series, coding, syllogisms, blood relations, directions, seating, and mirror/cube rules.
   - **General Awareness:** Provenance check + current-affairs cutoff/dated-info check.
   - **English:** Grammar/uniqueness/distractor checks and Cloze passage integrity.

## Diversity & Anti-Repetition
- **Exact & Near-Duplicate Guard:** Normalized text hash + TF-IDF cosine similarity + BM25 + concept/archetype fingerprint.
- **Cross-Mock History:** Tracks `mock_history` in SQLite so consecutive mocks do not repeat stems, numerical tuples, or over-index on a single archetype.

