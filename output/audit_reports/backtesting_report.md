# Historical Holdout Backtesting & Benchmark Report

## Methodology
- **Training Cycle:** SSC CGL 2024–2025 Tier-I PYQs (`n = 24105`).
- **Held-Out Target Cycle:** SSC CGL 2026 Tier-I PYQs (`n = 7621`, excluded from 2024 baseline).
- **Metric:** 100-point examination-fidelity framework (target: 85–90 points for pattern/distribution similarity; not a prediction of exact future questions).

## 2024 → 2026 Holdout Topic-Distribution Similarity
- `reasoning`: **56.0%** L1 topic overlap
- `general_awareness`: **86.9%** L1 topic overlap
- `quantitative_aptitude`: **85.2%** L1 topic overlap
- `english`: **91.1%** L1 topic overlap

## Mock Test 01 — 100-Point Benchmark Score
- **Total Score:** **81.34 / 100**
- **Estimated Solving Time:** 49.8 minutes
  - official_pattern_compliance: `20.0`
  - topic_distribution_similarity: `14.65`
  - difficulty_similarity: `13.4`
  - question_construction_similarity: `15.0`
  - time_and_solving_demand: `8.29`
  - novelty_and_diversity: `10.0`

## Limitations
- 2024 English Compression was not present in the starter 2024 RankiQSSC set, so English holdout transfer is 0% for 2024→2026.
- Difficulty weights without candidate-response stats are labeled `editorial_estimate`.