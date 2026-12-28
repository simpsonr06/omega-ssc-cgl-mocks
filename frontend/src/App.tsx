import { useEffect, useRef, useState } from "react";
import { api, getToken, setToken } from "./api";

type View = "auth" | "catalog" | "instructions" | "cbt" | "result";

function fmtTime(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  return h > 0
    ? `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`
    : `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}

export default function App() {
  const [view, setView] = useState<View>(getToken() ? "catalog" : "auth");
  const [user, setUser] = useState<any>(null);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [tenantSlug, setTenantSlug] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const [papers, setPapers] = useState<any[]>([]);
  const [history, setHistory] = useState<any[]>([]);
  const [tierFilter, setTierFilter] = useState<string>("");
  const [instrData, setInstrData] = useState<any>(null);

  const [cbt, setCbt] = useState<any>(null);
  const [curQno, setCurQno] = useState<number>(1);
  const [examRem, setExamRem] = useState<number>(0);
  const [secRem, setSecRem] = useState<number>(0);
  const [confirmSubmit, setConfirmSubmit] = useState(false);
  const [resultData, setResultData] = useState<any>(null);
  const qEnteredAt = useRef<number>(Date.now());

  useEffect(() => {
    if (!getToken()) return;
    api.me()
      .then((u) => {
        setUser(u);
        const activeAttempt = localStorage.getItem("omega_v3_active_attempt");
        if (activeAttempt) {
          return resumeAttempt(activeAttempt);
        }
        return loadCatalog();
      })
      .catch(() => {
        setToken(null);
        setView("auth");
      });
  }, []);

  async function loadCatalog(tier = tierFilter) {
    const [p, h] = await Promise.all([api.listPapers(tier || undefined), api.getHistory()]);
    setPapers(p);
    setHistory(h);
    setView("catalog");
  }

  async function resumeAttempt(attemptId: string) {
    try {
      const st = await api.getAttemptState(attemptId);
      if (st.status !== "in_progress") {
        localStorage.removeItem("omega_v3_active_attempt");
        const res = await api.getResult(attemptId);
        setResultData(res);
        setView("result");
        return;
      }
      applyCbtState(st);
      setView("cbt");
    } catch {
      localStorage.removeItem("omega_v3_active_attempt");
      await loadCatalog();
    }
  }

  function applyCbtState(st: any) {
    setCbt(st);
    setExamRem(st.remaining_exam_sec);
    setSecRem(st.remaining_section_sec);
    localStorage.setItem("omega_v3_active_attempt", st.attempt_id);
    const activeSec = st.sections[st.current_section_idx];
    if (activeSec) {
      const [startQ, endQ] = activeSec.question_range;
      setCurQno((prev) => (prev >= startQ && prev <= endQ ? prev : startQ));
    }
    qEnteredAt.current = Date.now();
  }

  // Server-authoritative countdown & sync
  useEffect(() => {
    if (view !== "cbt" || !cbt) return;
    const t = setInterval(() => {
      setExamRem((v) => Math.max(0, v - 1));
      setSecRem((v) => {
        if (v <= 1) {
          api.getAttemptState(cbt.attempt_id).then((st) => {
            if (st.status !== "in_progress") {
              localStorage.removeItem("omega_v3_active_attempt");
              api.getResult(cbt.attempt_id).then((res) => {
                setResultData(res);
                setView("result");
              });
            } else {
              applyCbtState(st);
            }
          });
          return 0;
        }
        return v - 1;
      });
    }, 1000);
    return () => clearInterval(t);
  }, [view, cbt?.attempt_id]);

  async function handleAuth(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      const res =
        authMode === "register"
          ? await api.register({ email, full_name: fullName, password, tenant_slug: tenantSlug || undefined })
          : await api.login({ email, password });
      setToken(res.access_token);
      setUser(res.user);
      await loadCatalog();
    } catch (ex: any) {
      setErr(ex.message);
    }
  }

  async function openInstructions(paperId: string) {
    setErr(null);
    const data = await api.getInstructions(paperId);
    setInstrData(data);
    setView("instructions");
  }

  async function beginExam(paperId: string) {
    setErr(null);
    const st = await api.startAttempt(paperId);
    applyCbtState(st);
    setView("cbt");
    document.documentElement.requestFullscreen?.().catch(() => {});
  }

  async function saveCurrent(option: "A" | "B" | "C" | "D" | null, markReview: boolean, moveDelta = 0) {
    if (!cbt) return;
    const deltaSec = Math.round((Date.now() - qEnteredAt.current) / 1000);
    qEnteredAt.current = Date.now();
    const saved = await api.saveResponse(cbt.attempt_id, curQno, {
      selected_option: option,
      is_marked_for_review: markReview,
      time_spent_delta_sec: deltaSec,
    });
    const nextResps = { ...cbt.responses, [curQno]: saved };
    setCbt({ ...cbt, responses: nextResps });

    if (moveDelta !== 0) {
      const activeSec = cbt.sections[cbt.current_section_idx];
      const [sQ, eQ] = activeSec.question_range;
      const nxt = curQno + moveDelta;
      if (nxt >= sQ && nxt <= eQ) setCurQno(nxt);
    }
  }

  async function handleNextSection() {
    if (!cbt) return;
    const st = await api.nextSection(cbt.attempt_id);
    applyCbtState(st);
  }

  async function handleSubmit() {
    if (!cbt) return;
    setConfirmSubmit(false);
    await api.submitAttempt(cbt.attempt_id);
    localStorage.removeItem("omega_v3_active_attempt");
    if (document.fullscreenElement) document.exitFullscreen?.().catch(() => {});
    const res = await api.getResult(cbt.attempt_id);
    setResultData(res);
    setView("result");
  }

  if (view === "auth") {
    return (
      <>
        <div className="topbar">
          <div className="brand">OMEGA SRI <span>V3</span> · Adaptive SSC CGL Platform</div>
        </div>
        <div className="container" style={{ maxWidth: 440 }}>
          <div className="card">
            <h2 style={{ marginTop: 0 }}>{authMode === "login" ? "Candidate Sign In" : "Create Candidate Account"}</h2>
            {err && <div style={{ color: "var(--bad)", marginBottom: 10 }}>{err}</div>}
            <form onSubmit={handleAuth}>
              {authMode === "register" && (
                <>
                  <label>Full Name</label>
                  <input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
                </>
              )}
              <label>Email</label>
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
              <label>Password</label>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={6} />
              {authMode === "register" && (
                <>
                  <label>Institute Code (Optional for B2B)</label>
                  <input value={tenantSlug} onChange={(e) => setTenantSlug(e.target.value)} placeholder="Leave blank for individual B2C" />
                </>
              )}
              <button className="btn btn-primary" style={{ width: "100%", marginTop: 6 }} type="submit">
                {authMode === "login" ? "Sign In" : "Register & Enter"}
              </button>
            </form>
            <p style={{ fontSize: 13, marginBottom: 0 }}>
              {authMode === "login" ? "New candidate? " : "Already registered? "}
              <a href="#toggle" onClick={(e) => { e.preventDefault(); setAuthMode(authMode === "login" ? "register" : "login"); }}>
                {authMode === "login" ? "Create an account" : "Sign in"}
              </a>
            </p>
          </div>
        </div>
      </>
    );
  }

  if (view === "cbt" && cbt) {
    const activeSec = cbt.sections[cbt.current_section_idx];
    const [sQ, eQ] = activeSec.question_range;
    const secQs = cbt.questions.filter((q: any) => q.qno >= sQ && q.qno <= eQ);
    const curQ = cbt.questions.find((q: any) => q.qno === curQno) || secQs[0];
    const curResp = cbt.responses[curQ.qno] || { selected_option: null, is_marked_for_review: false };

    return (
      <div className="cbt-shell">
        <div className="cbt-header">
          <div className="brand">OMEGA SRI <span>CBT</span> · {cbt.paper_id.toUpperCase()}</div>
          <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
            <div className="timer-pill">Section: {fmtTime(secRem)}</div>
            <div className="timer-pill">Total: {fmtTime(examRem)}</div>
            <button className="btn btn-danger" onClick={() => setConfirmSubmit(true)}>Submit Exam</button>
          </div>
        </div>

        <div className="cbt-sections">
          {cbt.sections.map((s: any, idx: number) => {
            const locked = cbt.locked_sections.includes(s.id);
            const active = idx === cbt.current_section_idx;
            return (
              <div key={s.id} className={`sec-tab ${active ? "active" : ""} ${locked ? "locked" : ""}`}>
                {locked ? "🔒 " : ""}{s.title}
              </div>
            );
          })}
          {cbt.current_section_idx + 1 < cbt.sections.length && (
            <button className="btn btn-accent" style={{ marginLeft: "auto" }} onClick={handleNextSection}>
              Lock &amp; Next Section →
            </button>
          )}
        </div>

        <div className="cbt-main">
          <div className="cbt-qpane">
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10 }}>
                <strong>Question {curQ.qno} of {cbt.questions.length}</strong>
                <span style={{ fontSize: 12, color: "var(--slate)" }}>{curQ.topic}</span>
              </div>
              {curQ.passage_text && <div className="passage-box">{curQ.passage_text}</div>}
              {curQ.diagram_svg && <div style={{ marginBottom: 12 }} dangerouslySetInnerHTML={{ __html: curQ.diagram_svg }} />}
              {curQ.table_data && Array.isArray(curQ.table_data.rows) && (
                <table style={{ marginBottom: 12 }}>
                  <thead><tr>{(curQ.table_data.headers || []).map((h: string, i: number) => <th key={i}>{h}</th>)}</tr></thead>
                  <tbody>{curQ.table_data.rows.map((r: any[], i: number) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
                </table>
              )}
              <p style={{ fontSize: 15, fontWeight: 600, whiteSpace: "pre-line" }}>{curQ.question_text}</p>
              <div>
                {(["A", "B", "C", "D"] as const).map((opt) => (
                  <div
                    key={opt}
                    className={`opt-card ${curResp.selected_option === opt ? "selected" : ""}`}
                    onClick={() => saveCurrent(opt, curResp.is_marked_for_review, 0)}
                  >
                    <strong>{opt}.</strong>
                    <span>{curQ.options[opt]}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="cbt-footer">
              <div style={{ display: "flex", gap: 8 }}>
                <button className="btn" disabled={curQ.qno <= sQ} onClick={() => setCurQno(curQ.qno - 1)}>← Previous</button>
                <button className="btn" onClick={() => saveCurrent(null, false, 0)}>Clear Response</button>
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button className="btn" style={{ borderColor: "var(--review)", color: "var(--review)" }} onClick={() => saveCurrent(curResp.selected_option, true, 1)}>
                  Mark for Review &amp; Next
                </button>
                <button className="btn btn-primary" onClick={() => saveCurrent(curResp.selected_option, false, 1)}>
                  Save &amp; Next →
                </button>
              </div>
            </div>
          </div>

          <div className="cbt-palette">
            <strong>Section Palette ({activeSec.question_count} Qs)</strong>
            <div className="palette-grid">
              {secQs.map((q: any) => {
                const r = cbt.responses[q.qno];
                let cls = "p-btn";
                if (r?.selected_option && r?.is_marked_for_review) cls += " ans-review";
                else if (r?.is_marked_for_review) cls += " review";
                else if (r?.selected_option) cls += " answered";
                if (q.qno === curQ.qno) cls += " current";
                return (
                  <button key={q.qno} className={cls} onClick={() => { qEnteredAt.current = Date.now(); setCurQno(q.qno); }}>
                    {q.qno}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {confirmSubmit && (
          <div className="modal-backdrop">
            <div className="modal">
              <h3 style={{ marginTop: 0 }}>Confirm Final Submission</h3>
              <p>Once submitted, you cannot modify any responses. Your scorecard and topic-level weakness diagnosis will be generated immediately.</p>
              <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                <button className="btn" onClick={() => setConfirmSubmit(false)}>Cancel</button>
                <button className="btn btn-danger" onClick={handleSubmit}>Yes, Submit Exam</button>
              </div>
            </div>
          </div>
        )}
      </div>
    );
  }

  if (view === "result" && resultData) {
    const s = resultData.summary;
    return (
      <>
        <div className="topbar">
          <div className="brand">OMEGA SRI <span>RESULTS</span></div>
          <button className="btn" onClick={() => loadCatalog()}>← Back to Exam Library</button>
        </div>
        <div className="container">
          <div className="grid-4" style={{ marginBottom: 16 }}>
            <div className="stat-box"><div className="stat-val">{s.total_score} / {s.max_score}</div><div className="stat-lbl">Total Score (Merit {s.merit_score})</div></div>
            <div className="stat-box"><div className="stat-val">{s.correct_count} / {s.wrong_count}</div><div className="stat-lbl">Correct / Wrong (−{s.negative_marks})</div></div>
            <div className="stat-box"><div className="stat-val">{s.unattempted_count}</div><div className="stat-lbl">Unattempted</div></div>
            <div className="stat-box"><div className="stat-val">{s.avg_response_time_sec}s</div><div className="stat-lbl">Avg Response Time</div></div>
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Section-Wise Performance</h3>
            <table>
              <thead><tr><th>Section</th><th>Correct</th><th>Wrong</th><th>Unattempted</th><th>Score</th><th>Time</th></tr></thead>
              <tbody>
                {resultData.section_breakdown.map((sec: any) => (
                  <tr key={sec.section_id}>
                    <td>{sec.title} {sec.qualifying ? "(Qualifying)" : ""}</td>
                    <td>{sec.correct}</td><td>{sec.wrong}</td><td>{sec.unattempted}</td>
                    <td><strong>{sec.score} / {sec.max_score}</strong></td>
                    <td>{sec.time_spent_sec}s</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Weakness Diagnosis (Evidence-Based)</h3>
            {resultData.weakness_diagnosis.length === 0 ? <p>No major weakness flags detected.</p> : (
              <div className="grid-2">
                {resultData.weakness_diagnosis.map((w: any, i: number) => (
                  <div key={i} className="stat-box">
                    <strong>{w.topic} — {w.label}</strong>
                    <div style={{ fontSize: 12, color: "var(--slate)", marginTop: 4 }}>Confidence: {w.confidence} · {w.evidence}</div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Topic-Wise Accuracy</h3>
            <table>
              <thead><tr><th>Topic</th><th>Section</th><th>Correct</th><th>Wrong</th><th>Unattempted</th><th>Accuracy</th></tr></thead>
              <tbody>
                {resultData.topic_breakdown.map((t: any, i: number) => (
                  <tr key={i}>
                    <td>{t.topic}</td><td>{t.section_id}</td><td>{t.correct}</td><td>{t.wrong}</td><td>{t.unattempted}</td><td><strong>{t.accuracy_pct}%</strong></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </>
    );
  }

  if (view === "instructions" && instrData) {
    const cfg = instrData.config;
    return (
      <>
        <div className="topbar">
          <div className="brand">OMEGA SRI <span>INSTRUCTIONS</span></div>
          <button className="btn" onClick={() => loadCatalog()}>← Back</button>
        </div>
        <div className="container">
          <div className="card">
            <h2 style={{ marginTop: 0 }}>{instrData.paper.title}</h2>
            <p>Duration: <strong>{cfg.duration_minutes} minutes</strong> · Total Marks: <strong>{cfg.total_marks}</strong> · Sectional Auto-Lock: <strong>{cfg.sectional_timer_enforced ? "Enabled" : "Off"}</strong></p>
            <table>
              <thead><tr><th>Section</th><th>Questions</th><th>+Marks</th><th>−Negative</th><th>Timer</th></tr></thead>
              <tbody>
                {cfg.sections.map((s: any) => (
                  <tr key={s.id}><td>{s.title}</td><td>{s.question_count}</td><td>+{s.marks_per_correct}</td><td>−{s.negative_marks}</td><td>{s.duration_minutes} min</td></tr>
                ))}
              </tbody>
            </table>
            <div style={{ marginTop: 16 }}>
              <button className="btn btn-primary" onClick={() => beginExam(instrData.paper.id)}>I am ready to begin →</button>
            </div>
          </div>
        </div>
      </>
    );
  }

  return (
    <>
      <div className="topbar">
        <div className="brand">OMEGA SRI <span>V3</span> · {user?.full_name}</div>
        <button className="btn" onClick={() => { setToken(null); localStorage.removeItem("omega_v3_active_attempt"); setView("auth"); }}>Sign Out</button>
      </div>
      <div className="container">
        <div className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h2 style={{ margin: 0 }}>Examination Library</h2>
          <select style={{ width: 200, margin: 0 }} value={tierFilter} onChange={(e) => { setTierFilter(e.target.value); loadCatalog(e.target.value); }}>
            <option value="">All Tiers</option>
            <option value="Tier-I">SSC CGL Tier-I</option>
            <option value="Tier-II">SSC CGL Tier-II</option>
          </select>
        </div>
        <div className="grid-2">
          {papers.map((p) => (
            <div key={p.id} className="card">
              <div style={{ fontSize: 12, color: "var(--accent)", fontWeight: 700 }}>{p.tier} · {p.paper_code}</div>
              <h3 style={{ margin: "6px 0" }}>{p.title}</h3>
              <p style={{ fontSize: 13, color: "var(--slate)" }}>{p.total_questions} Questions · {p.total_marks} Marks</p>
              <button className="btn btn-primary" onClick={() => openInstructions(p.id)}>View Instructions &amp; Start</button>
            </div>
          ))}
        </div>
        {history.length > 0 && (
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Attempt History</h3>
            <table>
              <thead><tr><th>Paper</th><th>Status</th><th>Score</th><th>Action</th></tr></thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.attempt_id}>
                    <td>{h.paper_id}</td><td>{h.status}</td>
                    <td>{h.total_score !== null ? `${h.total_score} / ${h.max_score}` : "In Progress"}</td>
                    <td>
                      {h.status === "in_progress"
                        ? <button className="btn btn-accent" onClick={() => resumeAttempt(h.attempt_id)}>Resume</button>
                        : <button className="btn" onClick={() => api.getResult(h.attempt_id).then((r) => { setResultData(r); setView("result"); })}>View Analytics</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
