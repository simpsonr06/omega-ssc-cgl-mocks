import React from "react";

const FOREST = "#143d2b";
const GOLD = "#b8860b";
const RED = "#dc2626";
const SLATE = "#64748b";
const BORDER = "#e2e8f0";

export function DonutChart({ correct, wrong, unattempted }: { correct: number; wrong: number; unattempted: number }) {
  const total = correct + wrong + unattempted;
  if (total === 0) {
    return <p style={{ color: SLATE, fontSize: 13 }}>No response data yet.</p>;
  }
  const r = 46;
  const c = 2 * Math.PI * r;
  const cLen = (correct / total) * c;
  const wLen = (wrong / total) * c;
  const uLen = (unattempted / total) * c;

  return (
    <div style={{ display: "flex", alignItems: "center", gap: 18, flexWrap: "wrap" }}>
      <svg width="130" height="130" viewBox="0 0 130 130" aria-label="Correct vs Incorrect vs Unattempted">
        <circle cx="65" cy="65" r={r} fill="none" stroke="#f1f5f9" strokeWidth="18" />
        <circle
          cx="65" cy="65" r={r} fill="none" stroke={FOREST} strokeWidth="18"
          strokeDasharray={`${cLen} ${c}`} transform="rotate(-90 65 65)"
        >
          <title>Correct: {correct}</title>
        </circle>
        <circle
          cx="65" cy="65" r={r} fill="none" stroke={RED} strokeWidth="18"
          strokeDasharray={`${wLen} ${c}`} strokeDashoffset={-cLen} transform="rotate(-90 65 65)"
        >
          <title>Incorrect: {wrong}</title>
        </circle>
        <circle
          cx="65" cy="65" r={r} fill="none" stroke={GOLD} strokeWidth="18"
          strokeDasharray={`${uLen} ${c}`} strokeDashoffset={-(cLen + wLen)} transform="rotate(-90 65 65)"
        >
          <title>Unattempted: {unattempted}</title>
        </circle>
        <text x="65" y="62" textAnchor="middle" fontSize="15" fontWeight="700" fill={FOREST}>{total}</text>
        <text x="65" y="77" textAnchor="middle" fontSize="10" fill={SLATE}>Questions</text>
      </svg>
      <div style={{ fontSize: 13, lineHeight: 1.7 }}>
        <div><span style={{ color: FOREST, fontWeight: 700 }}>■</span> Correct: <strong>{correct}</strong> ({Math.round((correct / total) * 100)}%)</div>
        <div><span style={{ color: RED, fontWeight: 700 }}>■</span> Incorrect: <strong>{wrong}</strong> ({Math.round((wrong / total) * 100)}%)</div>
        <div><span style={{ color: GOLD, fontWeight: 700 }}>■</span> Unattempted: <strong>{unattempted}</strong> ({Math.round((unattempted / total) * 100)}%)</div>
      </div>
    </div>
  );
}

export function SubjectBarChart({ items }: { items: Array<{ subject: string; accuracy_pct: number; correct: number; wrong: number; marks: number }> }) {
  if (!items || items.length === 0) return <p style={{ color: SLATE, fontSize: 13 }}>No subject data yet.</p>;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {items.map((s) => (
        <div key={s.subject}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 3 }}>
            <strong>{s.subject}</strong>
            <span>{s.accuracy_pct}% accuracy · {s.marks} marks</span>
          </div>
          <div style={{ height: 12, background: "#f1f5f9", borderRadius: 6, overflow: "hidden", border: `1px solid ${BORDER}` }}>
            <div
              title={`${s.subject}: ${s.accuracy_pct}% (${s.correct}✓ / ${s.wrong}✗)`}
              style={{
                width: `${Math.max(2, Math.min(100, s.accuracy_pct))}%`,
                height: "100%",
                background: s.accuracy_pct >= 70 ? FOREST : s.accuracy_pct >= 50 ? GOLD : RED,
                transition: "width 0.3s ease",
              }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

export function TrendLineChart({ points }: { points: Array<{ paper_title: string; accuracy_pct: number; total_score: number; max_score: number }> }) {
  if (!points || points.length === 0) return <p style={{ color: SLATE, fontSize: 13 }}>Complete at least one attempt to view trends.</p>;
  const w = 360;
  const h = 140;
  const pad = 24;
  const stepX = points.length > 1 ? (w - pad * 2) / (points.length - 1) : 0;
  const coords = points.map((p, idx) => {
    const x = points.length > 1 ? pad + idx * stepX : w / 2;
    const y = h - pad - ((Math.max(0, Math.min(100, p.accuracy_pct)) / 100) * (h - pad * 2));
    return { x, y, ...p };
  });
  const pathD = coords.map((pt, i) => `${i === 0 ? "M" : "L"}${pt.x.toFixed(1)},${pt.y.toFixed(1)}`).join(" ");

  return (
    <svg viewBox={`0 0 ${w} ${h}`} style={{ width: "100%", maxWidth: 420, height: "auto" }} aria-label="Attempt Accuracy Trend">
      <line x1={pad} y1={h - pad} x2={w - pad} y2={h - pad} stroke={BORDER} />
      <line x1={pad} y1={pad} x2={pad} y2={h - pad} stroke={BORDER} />
      <text x={4} y={pad + 4} fontSize="9" fill={SLATE}>100%</text>
      <text x={10} y={h - pad} fontSize="9" fill={SLATE}>0%</text>
      {coords.length > 1 && <path d={pathD} fill="none" stroke={FOREST} strokeWidth="2.5" />}
      {coords.map((pt, i) => (
        <g key={i}>
          <circle cx={pt.x} cy={pt.y} r="4.5" fill={GOLD} stroke={FOREST} strokeWidth="1.5">
            <title>{`${pt.paper_title}: ${pt.accuracy_pct}% (${pt.total_score}/${pt.max_score})`}</title>
          </circle>
          <text x={pt.x} y={pt.y - 8} textAnchor="middle" fontSize="9" fontWeight="700" fill={FOREST}>{pt.accuracy_pct}%</text>
          <text x={pt.x} y={h - 6} textAnchor="middle" fontSize="9" fill={SLATE}>#{i + 1}</text>
        </g>
      ))}
    </svg>
  );
}

export function TimeAccuracyScatter({ items }: { items: Array<{ topic: string; subject: string; avg_time_sec: number; accuracy_pct: number }> }) {
  if (!items || items.length === 0) return <p style={{ color: SLATE, fontSize: 13 }}>No timing data yet.</p>;
  const w = 360;
  const h = 150;
  const pad = 26;
  const maxT = Math.max(60, ...items.map((i) => i.avg_time_sec || 0));

  return (
    <svg viewBox={`0 0 ${w} ${h}`} style={{ width: "100%", maxWidth: 420, height: "auto" }} aria-label="Time vs Accuracy">
      <line x1={pad} y1={h - pad} x2={w - pad} y2={h - pad} stroke={BORDER} />
      <line x1={pad} y1={pad} x2={pad} y2={h - pad} stroke={BORDER} />
      <text x={w / 2} y={h - 5} textAnchor="middle" fontSize="9" fill={SLATE}>Avg Time (0s → {Math.round(maxT)}s)</text>
      <text x={4} y={pad + 4} fontSize="9" fill={SLATE}>100%</text>
      {items.slice(0, 20).map((it, idx) => {
        const x = pad + ((it.avg_time_sec / maxT) * (w - pad * 2));
        const y = h - pad - ((it.accuracy_pct / 100) * (h - pad * 2));
        const color = it.accuracy_pct >= 70 ? FOREST : it.accuracy_pct >= 50 ? GOLD : RED;
        return (
          <circle key={idx} cx={x} cy={y} r="4.5" fill={color} opacity="0.85">
            <title>{`${it.topic} (${it.subject}): ${it.accuracy_pct}% in ${it.avg_time_sec}s`}</title>
          </circle>
        );
      })}
    </svg>
  );
}

export function MasteryBadge({ status }: { status: string }) {
  const styles: Record<string, { bg: string; fg: string; label: string }> = {
    mastered: { bg: "#dcfce7", fg: "#166534", label: "Mastered" },
    proficient: { bg: "#e0f2fe", fg: "#075985", label: "Proficient" },
    improving: { bg: "#fef9c3", fg: "#854d0e", label: "Improving" },
    needs_more_practice: { bg: "#f1f5f9", fg: "#334155", label: "Needs Practice" },
    weak: { bg: "#fee2e2", fg: "#991b1b", label: "Weak" },
    not_assessed: { bg: "#f8fafc", fg: "#64748b", label: "Not Assessed" },
  };
  const s = styles[status] || styles.not_assessed;
  return (
    <span style={{ background: s.bg, color: s.fg, padding: "2px 8px", borderRadius: 999, fontSize: 11, fontWeight: 700 }}>
      {s.label}
    </span>
  );
}

