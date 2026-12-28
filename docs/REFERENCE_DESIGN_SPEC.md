# Reference Design Specification (`ssc-cgl-mock-test1-en.pdf`)

This specification documents the exact visual, geometric, typographic, and structural design of the 21-page reference document (`sample/ssc-cgl-mock-test1-en.pdf`), measured directly from the PDF. Our publishing engine reproduces this design philosophy and layout discipline using original branding ("SSC CGL Mock Series"), never copying the reference publisher's name, handle, or questions.

---

## 1. Document Geometry
- **Page Dimensions:** Standard A4 Portrait — `595.28 × 841.89 pt` (`210 × 297 mm`).
- **Margins:**
  - Left: `51.02 pt` (`18.0 mm`)
  - Right: `51.03 pt` (`18.0 mm`)
  - Printable width: `493.23 pt` (`174.0 mm`)
  - Top margin: `~42–50 pt` (`15–17.5 mm`)
  - Bottom margin: `~50 pt` (`17.6 mm`, footer baseline at `~30 pt` from bottom)
- **Header & Footer:**
  - **Cover Page (p. 1):** No running header or page number; bottom disclaimer left-aligned, series tag right-aligned.
  - **Interior Pages (pp. 2–21):** No top running header. Bottom running footer with a subtle horizontal separation or clean whitespace, left-aligned series identifier (`SSC CGL: Full Mock Test Series · Test N`, `#5B6780`, `8.6 pt`), right-aligned publisher tag (`@series_tag` or custom imprint, `#5B6780`, `8.6 pt`) + bold page number (`9.4 pt`, `#16223B`).
- **Content Density & Pagination Logic:**
  - **Question pages (pp. 3–12):** ~8–12 questions per page depending on tables/diagrams/passages (average 10 questions/page).
  - **Keep-together rule:** A question stem, its embedded table/diagram, and all 4 options must never split across a page boundary.
  - **Section transitions:** Sections flow continuously when space permits (e.g., Reasoning ends at Q25 on p. 5 and General Awareness starts immediately below with its full-width section banner; GA ends at Q50 on p. 7 and Maths starts below; Maths ends at Q75 on p. 9 and English starts below). Cloze Test / Reading Comprehension passages sit in a bordered box at the top of a block/page (p. 12) followed by their linked questions.
  - **Fixed structural breaks:** Cover (p. 1) → Instructions (p. 2) → Questions (pp. 3–12) → Answer Key & Scorecard (p. 13, dedicated page) → Detailed Explanations ("Reasons", pp. 14–21, starting on a fresh page).

---

## 2. Design System

### Color Palette (Measured Hex Values)
| Role | Hex | Usage |
|---|---|---|
| Deep Navy | `#0D2147` | Cover background, major titles (`Test 1`, `Before you start`), section headers |
| Body Ink | `#16223B` | Question stems, options, explanation body text, bold labels |
| Muted Slate | `#5B6780` | Section metadata (`Questions 1 to 25 · 15 minutes`), footers, instructions lead |
| Muted Navy Dot | `#3C5687` | Inactive test grids on cover page |
| Accent Yellow | `#FACC15` | Section header underline (`2.0 pt` rule), active test dots on cover, cover badge pill, closing divider rule |
| Light Border | `#D8DFE9` | Table gridlines, scorecard borders, Cloze passage box border |
| White | `#FFFFFF` | Interior page background, cover primary title text |

### Typography
- **Display Font (`Anton` / condensed bold sans fallback `Helvetica-Bold` when custom TTF unavailable):**
  - Cover hero title: `167 pt` (`SSC CGL`), subtitle `66 pt` (`MOCK TESTS`), sub-metric `27 pt` (`1,000 QUESTIONS`)
  - Page title (`Test 1`, `Before you start`, `Test 1: answer key`): `27–30 pt`, `#0D2147`
  - Section headers (`Reasoning`, `General Awareness`, `Maths`, `English`, `Reasons: ...`): `17 pt`, `#0D2147`
  - Sub-headings (`Marking`, `Time for each section`, `Your score in this test`): `15 pt`, `#0D2147`
  - Question numbers (left gutter): `12.5 pt` (questions), `12.0 pt` (explanations), `#0D2147`
- **Body Font (`Hind` family — Regular, SemiBold, Bold; fallback `Helvetica` / `DejaVuSans`):**
  - Question stems: `11.0 pt` SemiBold, `#16223B`, leading `14.5 pt`
  - Answer options: `11.0 pt` Regular, `#16223B`
  - Explanations body: `10.2 pt` Regular, `#16223B`, leading `13.5 pt`
  - Explanation callout labels (`Trick:`, `Common mistake:`, `Dated information:`): `10.2 pt` Bold, `#16223B`
  - Footer & metadata: `8.6–9.4 pt` Regular, `#5B6780`
- **Math & Symbols (`DejaVuSans` / `NewCMMath`):**
  - Native Unicode math (`√`, `π`, `θ`, `α`, `β`, `°`, `₹`, `×`, `÷`, `−`, `²`, `³`) and stacked fractions rendered cleanly with horizontal vinculum bars.

### Question Numbering & Option Alignment
- **Two-column question layout:** Left gutter (`~26 pt` wide) holds the bold/display question number (`1`..`100`); right content column (`~467 pt` wide) holds the stem, optional table/diagram, and options.
- **Option alignment (adaptive grid):**
  - **4-across (`1 × 4`)** for short options (numbers, single words, short codes): 4 equal columns across the `467 pt` content width.
  - **2-across (`2 × 2`)** for medium-length phrases/sentences: 2 equal columns, 2 rows.
  - **1-across (`1 × 4` stacked)** for long sentences (e.g., active/passive, direct/indirect speech, long GA statements).
  - Option labels use `(1)`, `(2)`, `(3)`, `(4)` consistently.

### Section Dividers, Tables & Diagrams
- **Section Banner:** Left-aligned `17 pt` navy title + right-aligned `9.4 pt` muted slate metadata (`Questions 1 to 25 · 15 minutes`), underlined by a full-width `2.0 pt` solid `#FACC15` yellow bar.
- **Tables:** Clean horizontal rules (`#D8DFE9` interior, `#FACC15` header accent on instructions table), left-aligned text columns, right/center-aligned numeric columns, generous cell padding (`6–8 pt`).
- **Diagrams:** Crisp black-and-white vector line art (`1.0–1.5 pt` stroke, `#16223B`) with dashed mirror lines (Q15) or labeled square nets (Q25), centered or aligned cleanly above the options.

---

## 3. Content Architecture (21-Page Blueprint)
1. **Page 1 — Cover Page:** Deep navy `#0D2147` canvas; top series header + edition tag; bold white `SSC CGL` + yellow `FULL MOCK TESTS`; 10×100 dot-matrix visual (100 dots per test, active test highlighted in `#FACC15`); yellow pill badge (`Mock Test N: 100 Questions`); bottom disclaimer ("Practice material. Not an official SSC publication.").
2. **Page 2 — Instructions ("Before you start"):** Overview paragraph, 4-section pattern table (Questions, Marks, Time, Total), two-column `Marking` (`+2 / −0.50 / 0` with worked example) and `Time for each section` (15-min sectional timer note), `How to use this test` numbered steps, and `About the questions` (provenance & current-affairs verification date).
3. **Pages 3–12 — Four Examination Sections:**
   - Reasoning (Q1–25, 15 min)
   - General Awareness (Q26–50, 15 min)
   - Quantitative Aptitude / Maths (Q51–75, 15 min)
   - English (Q76–100, 15 min, ending with boxed 5-question Cloze Test / RC passage)
4. **Page 13 — Answer Key & Scorecard:**
   - `Test N: answer key` with 4 compact 5-column section grids (5 questions per row × 5 rows = 25 per section).
   - `Your score in this test` table: columns `Section | Right | Wrong | Blank | Score out of 50`, rows for all 4 sections + `Total`, plus formula `Score = right × 2 − wrong × 0.50`.
5. **Pages 14–21 — Detailed Explanations ("Reasons"):**
   - Section-prefixed headers (`Reasons: Reasoning`, `Reasons: General Awareness`, `Reasons: Maths`, `Reasons: English`).
   - Each entry: Question number in left gutter + bold `(option) Answer text`, concise step-by-step explanation, and optional `Trick:`, `Common mistake:`, and `Dated information:` lines.
   - Closing yellow rule + `End of Mock Test N` summary note.

---

## 4. Observed Question Archetypes
- **Reasoning:** Letter series, letter-cluster coding, word/number analogy, syllogisms, sentence-word coding, number series, mathematical operator substitution, odd-one-out (numbers & words), letter-to-number coding, calendar/day calculation, Venn/set arithmetic, coded blood relations, non-verbal mirror image (vector), ranking/order, custom operator (`★`), direction & distance, linear seating arrangement, matrix/table pattern, dictionary order, cube/dice open net (vector).
- **General Awareness:** History (modern/ancient/medieval), Polity (Constitution dates, writs, articles, amendments), Geography (passes, rivers, atmosphere), Science (pH, vitamins, optics), Economy (MPC/RBI), Culture (temples, classical dances, UNESCO heritage), National symbols, Computer shortcuts, Digital India/organizations, Current Affairs (awards, sports, dated facts).
- **Quantitative Aptitude:** LCM/HCF remainders, geometry (inscribed circle, chord intersection, triangle angles, incentre), divisibility, heights & distances, SI vs. CI difference, profit/loss & successive discounts, alligation/mixtures, time & speed (trains, boats/streams), time & work (efficiency/wages), fraction comparison, 3D mensuration (cuboid diagonal), trigonometry (`sec θ + tan θ`), algebraic surds & quadratic roots, ratio & proportion, tabular Data Interpretation, averages (error correction).
- **English:** Spot the error, sentence improvement, antonyms, synonyms, fill in the blanks, one-word substitution, idioms & phrases, para-jumbles (PQRS/ABCD), active/passive voice, direct/indirect narration, spelling check, 5-blank Cloze Test in a bordered passage box.

