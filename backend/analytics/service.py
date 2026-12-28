"""Post-exam scoring, topic/subtopic analytics, and evidence-based weakness diagnosis."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from backend.core.models import AttemptResponse, ExamPaperQuestion


def compute_attempt_analytics(
    questions: list[ExamPaperQuestion],
    responses_by_qno: dict[int, AttemptResponse],
    cfg: dict[str, Any],
) -> dict[str, Any]:
    sec_cfg_map = {s["id"]: s for s in cfg["sections"]}

    total_score = 0.0
    merit_score = 0.0
    qualifying_score = 0.0
    max_score = float(cfg["total_marks"])
    correct_count = 0
    wrong_count = 0
    unattempted_count = 0
    negative_marks = 0.0
    total_time = 0.0
    timed_count = 0

    sec_stats: dict[str, dict[str, Any]] = {
        s["id"]: {
            "section_id": s["id"],
            "title": s["title"],
            "qualifying": bool(s.get("qualifying", False)),
            "total": 0,
            "correct": 0,
            "wrong": 0,
            "unattempted": 0,
            "score": 0.0,
            "max_score": round(s["question_count"] * s["marks_per_correct"], 2),
            "time_spent_sec": 0.0,
        }
        for s in cfg["sections"]
    }
    topic_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"topic": "", "section_id": "", "total": 0, "correct": 0, "wrong": 0, "unattempted": 0, "time_spent_sec": 0.0}
    )
    subtopic_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"subtopic": "", "topic": "", "total": 0, "correct": 0, "wrong": 0, "unattempted": 0}
    )

    wrong_by_topic: dict[str, list[dict[str, Any]]] = defaultdict(list)
    fast_guesses = 0
    slow_items = 0

    for q in questions:
        sc = sec_cfg_map.get(q.section_id) or cfg["sections"][0]
        pos_m = float(sc["marks_per_correct"])
        neg_m = float(sc["negative_marks"])
        is_qual = bool(sc.get("qualifying", False))

        resp = responses_by_qno.get(q.qno)
        sel = resp.selected_option if resp else None
        t_spent = float(resp.time_spent_sec) if resp else 0.0
        is_review = bool(resp.is_marked_for_review) if resp else False

        if t_spent > 0:
            total_time += t_spent
            timed_count += 1
        if t_spent > 1.5 * q.estimated_solving_time_sec:
            slow_items += 1

        sec_s = sec_stats.setdefault(
            q.section_id,
            {"section_id": q.section_id, "title": q.section_id, "qualifying": is_qual, "total": 0, "correct": 0, "wrong": 0, "unattempted": 0, "score": 0.0, "max_score": 0.0, "time_spent_sec": 0.0},
        )
        sec_s["total"] += 1
        sec_s["time_spent_sec"] = round(sec_s["time_spent_sec"] + t_spent, 2)

        t_key = f"{q.section_id}::{q.topic}"
        ts = topic_stats[t_key]
        ts["topic"] = q.topic
        ts["section_id"] = q.section_id
        ts["total"] += 1
        ts["time_spent_sec"] = round(ts["time_spent_sec"] + t_spent, 2)

        st_key = f"{q.topic}::{q.subtopic}"
        sts = subtopic_stats[st_key]
        sts["subtopic"] = q.subtopic
        sts["topic"] = q.topic
        sts["total"] += 1

        if sel is None:
            unattempted_count += 1
            sec_s["unattempted"] += 1
            ts["unattempted"] += 1
            sts["unattempted"] += 1
        elif sel == q.correct_answer:
            correct_count += 1
            sec_s["correct"] += 1
            ts["correct"] += 1
            sts["correct"] += 1
            sec_s["score"] = round(sec_s["score"] + pos_m, 2)
            total_score += pos_m
            if is_qual:
                qualifying_score += pos_m
            else:
                merit_score += pos_m
        else:
            wrong_count += 1
            sec_s["wrong"] += 1
            ts["wrong"] += 1
            sts["wrong"] += 1
            sec_s["score"] = round(sec_s["score"] - neg_m, 2)
            total_score -= neg_m
            negative_marks += neg_m
            if is_qual:
                qualifying_score -= neg_m
            else:
                merit_score -= neg_m
            if (0 < t_spent <= 8.0) or is_review:
                fast_guesses += 1
            wrong_by_topic[q.topic].append({
                "qno": q.qno,
                "section_id": q.section_id,
                "difficulty": q.difficulty,
                "time_spent_sec": t_spent,
                "estimated_sec": q.estimated_solving_time_sec,
            })

    topic_list = []
    for ts in topic_stats.values():
        att = ts["correct"] + ts["wrong"]
        ts["accuracy_pct"] = round((ts["correct"] / att) * 100, 1) if att > 0 else 0.0
        topic_list.append(ts)
    topic_list.sort(key=lambda x: (x["accuracy_pct"], -x["wrong"], -x["unattempted"]))

    subtopic_list = []
    for sts in subtopic_stats.values():
        att = sts["correct"] + sts["wrong"]
        sts["accuracy_pct"] = round((sts["correct"] / att) * 100, 1) if att > 0 else 0.0
        subtopic_list.append(sts)

    # Evidence-based weakness diagnosis (A–F) with confidence labels
    diagnoses: list[dict[str, Any]] = []
    for ts in topic_list:
        att = ts["correct"] + ts["wrong"]
        if ts["total"] >= 2 and (ts["accuracy_pct"] < 50.0 or ts["unattempted"] >= 2):
            wrongs = wrong_by_topic.get(ts["topic"], [])
            if ts["section_id"] in ("quantitative_aptitude", "mathematical_abilities") and wrongs:
                err_code = "B_calculation_or_method_error"
                err_label = "Probable Calculation / Method Error"
                conf = "medium" if len(wrongs) >= 2 else "low"
            elif att == 0 and ts["unattempted"] >= 2:
                err_code = "A_knowledge_gap"
                err_label = "Probable Knowledge Gap (High Skip Rate)"
                conf = "high"
            elif len(wrongs) >= 2:
                err_code = "E_repeated_incorrect_pattern"
                err_label = "Repeated Incorrect Pattern"
                conf = "high"
            else:
                err_code = "C_conceptual_misunderstanding"
                err_label = "Probable Conceptual Misunderstanding"
                conf = "medium"

            diagnoses.append({
                "topic": ts["topic"],
                "section_id": ts["section_id"],
                "classification": err_code,
                "label": err_label,
                "confidence": conf,
                "evidence": f"{ts['correct']}/{att} attempted correct ({ts['accuracy_pct']}%), {ts['unattempted']} unattempted.",
            })

    if slow_items >= 5 or unattempted_count >= int(0.25 * len(questions)):
        diagnoses.append({
            "topic": "Overall Pacing",
            "section_id": "all",
            "classification": "D_time_management",
            "label": "Time-Management Pressure",
            "confidence": "high" if slow_items >= 8 else "medium",
            "evidence": f"{slow_items} questions exceeded 1.5x estimated solving time; {unattempted_count} unattempted.",
        })

    if fast_guesses >= 3:
        diagnoses.append({
            "topic": "Response Discipline",
            "section_id": "all",
            "classification": "F_low_confidence_guessing",
            "label": "Low-Confidence / Fast Guessing Indicator",
            "confidence": "medium",
            "evidence": f"{fast_guesses} incorrect responses were answered in <=8s or left marked for review.",
        })

    return {
        "total_score": round(total_score, 2),
        "merit_score": round(merit_score, 2),
        "qualifying_score": round(qualifying_score, 2),
        "max_score": round(max_score, 2),
        "correct_count": correct_count,
        "wrong_count": wrong_count,
        "unattempted_count": unattempted_count,
        "negative_marks": round(negative_marks, 2),
        "avg_response_time_sec": round(total_time / timed_count, 2) if timed_count > 0 else 0.0,
        "section_breakdown": list(sec_stats.values()),
        "topic_breakdown": topic_list,
        "subtopic_breakdown": subtopic_list,
        "weakness_diagnosis": diagnoses,
    }
