# Source Verification & Provenance Policy

## Reliability Levels
Every source in `data/source_registry.json` and every question in `data/question_bank.db` carries an explicit reliability grade:

| Level | Definition | Permitted Use |
|---|---|---|
| **A** | Official SSC documents, notices, and verified official answer keys | Ground-truth pattern, official PYQ answers, trend baseline |
| **B** | Verified PYQs and established examination-paper compilations (e.g., RankMitra, RankiQ shift compilations) | Trend analysis, concept/archetype modeling, PYQ-inspired generation |
| **C** | Reputable coaching-institute mock papers and standard prep books | Archetype diversity, editorial difficulty calibration, reference design |
| **D** | Secondary educational resources | Supplementary factual cross-checking only |
| **E** | Original generated or transformed questions pending independent verification | Must pass Stage-B validation before entering any mock paper; **never** labeled as PYQs |

## Copyright & Access Rules
1. Respect access restrictions and copyright. Never bypass login walls, scrape gated response sheets, or redistribute commercial mock papers verbatim.
2. Commercial/coaching mock stems (`Level C`) are used for structural and stylistic study, not copied into generated mocks.
3. Every question retains `source_id`, `original_or_transformed`, `verification_status`, and `similarity_fingerprint`.
4. Current affairs questions must record `event_date`, `source_publication_date`, `verification_date`, `as_of_date`, and `source_url` (or local verified source reference).

