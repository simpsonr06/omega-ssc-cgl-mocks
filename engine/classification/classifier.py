"""Rule-based topic, subtopic, archetype, and difficulty classifier."""
from __future__ import annotations

import re
from typing import Any

TOPIC_RULES: dict[str, list[tuple[str, str, str, list[str]]]] = {
    "reasoning": [
        ("Series", "Letter Series", "letter_series", ["letter group", "letter-cluster", "alphabetical", "series?"]),
        ("Series", "Number Series", "number_series", ["replace the question mark", "number series", "following series"]),
        ("Coding-Decoding", "Sentence/Word Coding", "sentence_coding", ["code language", "is written as", "coded as"]),
        ("Analogy", "Word Analogy", "word_analogy", ["related to the third", "::", "same way as the second"]),
        ("Odd One Out", "Number Classification", "odd_one_out", ["alike in a certain way", "different", "odd one"]),
        ("Syllogism", "Two-Statement Syllogism", "syllogism", ["statements:", "conclusions:", "syllogism"]),
        ("Blood Relations", "Coded Blood Relations", "blood_relations", ["mother of", "father of", "brother of", "related to"]),
        ("Direction & Distance", "Shortest Distance", "direction_distance", ["walks", "turns right", "turns left", "north", "south", "east", "west", "how far"]),
        ("Order, Ranking & Seating", "Linear Seating", "seating_arrangement", ["sit in a row", "facing north", "sitting", "left end", "right end", "row of students"]),
        ("Mathematical Operations", "Sign Substitution", "operator_substitution", ["means '÷'", "means '+'", "interchange", "★", "value of the following expression"]),
        ("Venn Diagram & Sets", "Set Arithmetic", "venn_sets", ["drink tea", "venn", "neither"]),
        ("Calendar & Clock", "Day of Week", "calendar", ["day of the week", "january", "august", "leap year", "clock"]),
        ("Dictionary & Word Formation", "Dictionary Order", "dictionary_order", ["english dictionary", "order of these words"]),
        ("Non-Verbal Reasoning", "Mirror/Water Image", "mirror_image", ["mirror image", "water image", "open box", "folded into a cube", "dice"]),
        ("Missing Number / Matrix", "Grid/Table Pattern", "matrix_pattern", ["study the pattern", "table", "triad"]),
    ],
    "general_awareness": [
        ("History", "Modern India & Freedom Struggle", "history_modern", ["1857", "revolt", "gandhi", "pact", "congress", "british", "swadeshi"]),
        ("History", "Ancient India", "history_ancient", ["harappa", "vedic", "maurya", "gupta", "samudragupta", "inscription", "buddha", "jain", "pottery", "neolithic"]),
        ("History", "Medieval India", "history_medieval", ["vijayanagara", "mughal", "delhi sultanate", "chola", "akbar", "babur", "maratha"]),
        ("Polity & Constitution", "Constitutional Framework", "polity", ["constitution", "article", "amendment", "writ", "habeas", "parliament", "president", "fundamental right", "constituent assembly"]),
        ("Geography", "Indian Physiography & Passes", "geography", ["river", "pass", "mountain", "himalaya", "atmosphere", "ozone", "stratosphere", "peninsular", "dam", "soil"]),
        ("Economics", "Monetary Policy & RBI", "economics", ["rbi", "monetary policy", "mpc", "finance commission", "gdp", "inflation", "bank", "fiscal", "budget"]),
        ("Chemistry", "Acids, Bases & pH", "science_chemistry", ["ph ", "acid", "base", "chemical", "element", "atom", "oxide"]),
        ("Biology", "Vitamins & Nutrition", "science_biology", ["vitamin", "blood", "cell", "liver", "protein", "disease", "plant", "species"]),
        ("Physics", "Optics", "science_physics", ["light", "scattering", "refraction", "reflection", "lens", "mirror", "unit", "force"]),
        ("Art & Culture", "Classical Dances & Music", "art_culture", ["dance", "temple", "festival", "unesco", "sattriya", "bharatanatyam", "instrument", "gharana"]),
        ("Computer & Technology", "Keyboard Shortcuts", "computer_gk", ["ctrl", "keyboard", "shortcut", "upi", "cpu", "memory", "software", "internet"]),
        ("Current Affairs", "Awards & Sports", "current_affairs", ["2025", "2026", "oscar", "world cup", "olympic", "award", "summit", "appointed"]),
    ],
    "quantitative_aptitude": [
        ("Simple & Compound Interest", "CI-SI Difference", "interest", ["simple interest", "compound interest", "per annum", "compounded", "lends", "borrows"]),
        ("Profit, Loss & Discount", "Marked Price & Successive Discount", "profit_loss", ["marked price", "cost price", "selling price", "discount", "profit", "gains", "loss"]),
        ("Number System", "LCM & HCF", "number_system", ["remainder", "divisible", "lcm", "hcf", "consecutive", "prime", "fraction", "decimal"]),
        ("Percentage", "Successive Percentage Change", "percentage", ["per cent", "%", "falls by", "rises by", "net change"]),
        ("Ratio, Proportion & Mixture", "Compound Ratio & Sharing", "ratio_mixture", ["ratio", "divided among", "share", "mixture", "mixed with", "alligation"]),
        ("Average", "Error Correction Average", "average", ["average", "mean"]),
        ("Time & Work", "Efficiency & Wages", "time_work", ["piece of work", "days", "together", "leaves", "wages", "pipe", "cistern"]),
        ("Time, Speed & Distance", "Trains & Relative Speed", "time_speed_distance", ["train", "platform", "km/h", "m/s", "boat", "still water", "downstream", "upstream", "speed"]),
        ("Algebra", "Quadratic Equations", "algebra", ["roots", "alpha", "x²", "x2", "√x", "equation", "biscuits"]),
        ("Geometry", "Triangles & Centres (Incentre/Circumcentre)", "geometry", ["triangle", "chord", "circle", "inscribed", "bisector", "incentre", "angle", "tangent"]),
        ("Mensuration", "3D Cuboid/Cube/Cylinder/Cone/Sphere", "mensuration", ["area", "volume", "room", "longest rod", "diagonal", "cm²", "perimeter", "cylinder", "cone"]),
        ("Trigonometry", "Trigonometric Identities", "trigonometry", ["sin", "cos", "tan", "sec", "cosec", "cot", "elevation", "shadow", "pole"]),
        ("Data Interpretation", "Table DI", "data_interpretation", ["the table shows", "bar graph", "pie chart", "production", "runs scored"]),
    ],
    "english": [
        ("Grammar - Error Spotting", "Subject-Verb Agreement", "error_spotting", ["part of the sentence that contains an error", "no error"]),
        ("Sentence Improvement", "Verb Form & Gerund", "sentence_improvement", ["replace the underlined part", "no improvement"]),
        ("Vocabulary - Synonyms", "Direct Synonym", "synonym", ["most appropriate synonym"]),
        ("Vocabulary - Antonyms", "Direct Antonym", "antonym", ["most appropriate antonym"]),
        ("One-Word Substitution", "General OWS", "one_word_substitution", ["one-word substitute", "one word substitute"]),
        ("Idioms & Phrases", "Figurative Idioms", "idiom", ["meaning of the given idiom", "idiom/phrase"]),
        ("Spelling Check", "Misspelt Word Identification", "spelling", ["incorrectly spelt", "correctly spelt", "spelt word"]),
        ("Fill in the Blanks", "Contextual Vocabulary", "fill_blank", ["fill in the blank"]),
        ("Voice & Narration", "Active/Passive Voice", "voice_narration", ["passive form", "active form", "indirect form", "direct form"]),
        ("Para-Jumbles", "4-Sentence Arrangement (ABCD/PQRS)", "para_jumble", ["arrange the sentences", "correct order"]),
        ("Cloze Test & Comprehension", "5-Blank Cloze Passage", "cloze_test", ["fill in blank (", "passage", "comprehension"]),
    ],
}

SECTION_TO_SUBJECT = {
    "reasoning": "General Intelligence & Reasoning",
    "general_awareness": "General Awareness",
    "quantitative_aptitude": "Quantitative Aptitude",
    "english": "English Comprehension",
}


def classify_question(
    section: str,
    question_text: str,
    chapter_hint: str | None = None,
    right_pct: float | None = None,
) -> dict[str, Any]:
    low = f"{chapter_hint or ''} {question_text}".lower()
    topic = "General"
    subtopic = "General"
    archetype = "standard_mcq"

    for t, st, arch, keywords in TOPIC_RULES.get(section, []):
        if any(kw in low for kw in keywords):
            topic, subtopic, archetype = t, st, arch
            break

    # Difficulty estimation
    if right_pct is not None:
        basis = "historical_shift_stats"
        if right_pct >= 65.0:
            difficulty = "easy"
        elif right_pct >= 35.0:
            difficulty = "moderate"
        else:
            difficulty = "difficult"
    else:
        basis = "editorial_estimate"
        words = len(question_text.split())
        if section == "quantitative_aptitude":
            difficulty = "difficult" if words > 42 else ("moderate" if words > 22 else "easy")
        elif section == "reasoning":
            difficulty = "difficult" if words > 45 or "sit in a row" in low else ("moderate" if words > 22 else "easy")
        elif section == "english":
            difficulty = "moderate" if ("arrange" in low or "passive" in low or "indirect" in low) else "easy"
        else:
            difficulty = "moderate" if words > 22 else "easy"

    # Solving time estimate (seconds)
    if section in ("quantitative_aptitude", "reasoning"):
        est_sec = 30 if difficulty == "easy" else (45 if difficulty == "moderate" else 70)
    elif section == "english":
        est_sec = 25 if difficulty == "easy" else 40
    else:
        est_sec = 20

    return {
        "subject": SECTION_TO_SUBJECT.get(section, section),
        "topic": topic,
        "subtopic": subtopic,
        "archetype": archetype,
        "difficulty": difficulty,
        "difficulty_basis": basis,
        "estimated_solving_time_sec": est_sec,
    }


_STRUCTURAL_LINE_START = re.compile(
    r"^(?:[A-D]\.|[1-4]\.|[I]{1,3}\.|Statements:|Conclusions:|Trick:|Common mistake:|Dated information:|Options:|Vocab:|\([1-4A-D]\)|Year\b|Factory\b)",
    re.IGNORECASE,
)


def sanitize_english_text(text: str | None) -> str | None:
    """Strip Devanagari script, Telegram handles, inline exam tags, and mid-sentence PDF line wraps."""
    if text is None:
        return None
    # Remove inline [SSC CGL ...] / [SSC CHSL ...] tags, Telegram/social handles, and leading ☐ checkboxes
    t = re.sub(r"\[SSC\s+(?:CGL|CHSL|MTS|CPO|STENO)[^\]]*\]", "", text, flags=re.IGNORECASE)
    t = re.sub(r"@\w+", "", t)
    t = re.sub(r"[☐☑□]+\s*", "", t)
    # Remove Devanagari characters and any resulting empty () or ( / )
    t = re.sub(r"[\u0900-\u097F]+", "", t)
    t = re.sub(r"\(\s*[/\-–,;]*\s*\)", "", t)
    t = re.sub(r"[ \t]+", " ", t)

    # Collapse mid-sentence line wraps while preserving intentional multi-line blocks
    lines = [ln.strip() for ln in t.splitlines()]
    out_lines: list[str] = []
    for ln in lines:
        if not ln:
            if out_lines and out_lines[-1] != "":
                out_lines.append("")
            continue
        if not out_lines or out_lines[-1] == "" or _STRUCTURAL_LINE_START.match(ln):
            out_lines.append(ln)
        else:
            # Join with previous line if previous line didn't end a structural block
            prev = out_lines[-1]
            if _STRUCTURAL_LINE_START.match(prev) and (prev.endswith(":") or len(prev) < 40):
                out_lines.append(ln)
            else:
                out_lines[-1] = f"{prev} {ln}"

    res = "\n".join(out_lines)
    res = re.sub(r" {2,}", " ", res)
    return res.strip()


