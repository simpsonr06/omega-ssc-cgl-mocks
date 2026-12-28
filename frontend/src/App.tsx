import { useEffect, useRef, useState } from "react";
import { api, downloadAuthedPdf, getToken, setToken } from "./api";

type View = "auth" | "catalog" | "instructions" | "cbt" | "result" | "learning" | "study_view" | "practice" | "institute" | "admin";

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
  const [dashboard, setDashboard] = useState<any>(null);
  const [studyPkg, setStudyPkg] = useState<any>(null);
  const [practiceSess, setPracticeSess] = useState<any>(null);
  const [practiceAns, setPracticeAns] = useState<Record<number, "A" | "B" | "C" | "D" | null>>({});
  const [assigned, setAssigned] = useState<any[]>([]);
  const [instDash, setInstDash] = useState<any>(null);
  const [batches, setBatches] = useState<any[]>([]);
  const [instStudents, setInstStudents] = useState<any[]>([]);
  const [batchPerf, setBatchPerf] = useState<any>(null);
  const [newBatchName, setNewBatchName] = useState("");
  const [newBatchCode, setNewBatchCode] = useState("");
  const [newBatchFaculty, setNewBatchFaculty] = useState<string>("");
  const [instFaculty, setInstFaculty] = useState<any[]>([]);
  const [newUserEmail, setNewUserEmail] = useState("");
  const [newUserName, setNewUserName] = useState("");
  const [newUserPw, setNewUserPw] = useState("");
  const [newUserRole, setNewUserRole] = useState<"student" | "faculty">("student");
  const [enrollSel, setEnrollSel] = useState<Record<string, string>>({});
  const [assignPaperSel, setAssignPaperSel] = useState<Record<string, string>>({});
  const [assignDueSel, setAssignDueSel] = useState<Record<string, string>>({});
  const [portalMsg, setPortalMsg] = useState<string | null>(null);
  const [adminData, setAdminData] = useState<any>(null);
  const qEnteredAt = useRef<number>(Date.now());

  async function routeByRole(u: any) {
    if (u?.role === "super_admin") {
      await openAdminPortal();
    } else if (u?.role === "institute_admin" || u?.role === "faculty") {
      await openInstitutePortal();
    } else {
      const activeAttempt = localStorage.getItem("omega_v3_active_attempt");
      if (activeAttempt) {
        await resumeAttempt(activeAttempt);
      } else {
        await loadCatalog();
      }
    }
  }

  useEffect(() => {
    if (!getToken()) return;
    api.me()
      .then((u) => {
        setUser(u);
        return routeByRole(u);
      })
      .catch(() => {
        setToken(null);
        setView("auth");
      });
  }, []);

  async function loadCatalog(tier = tierFilter) {
    const [p, h, a] = await Promise.all([
      api.listPapers(tier || undefined),
      api.getHistory(),
      api.studentAssignments().catch(() => []),
    ]);
    setPapers(p);
    setHistory(h);
    setAssigned(a);
    setView("catalog");
  }

  async function openInstitutePortal() {
    setErr(null);
    const [d, b, st, fac, p] = await Promise.all([
      api.portalDashboard(),
      api.listBatches(),
      api.portalUsers("student"),
      api.portalUsers("faculty"),
      api.listPapers(),
    ]);
    setInstDash(d);
    setBatches(b);
    setInstStudents(st);
    setInstFaculty(fac);
    setPapers(p);
    setBatchPerf(null);
    setView("institute");
  }

  async function openAdminPortal() {
    const [ov, tn, lg] = await Promise.all([api.adminOverview(), api.adminTenants(), api.adminAuditLogs()]);
    setAdminData({ ov, tn, lg });
    setView("admin");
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
      await routeByRole(res.user);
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

  async function openLearningDashboard() {
    setErr(null);
    const d = await api.getLearningDashboard();
    setDashboard(d);
    setView("learning");
  }

  async function handleGenerateStudy(attemptId: string) {
    setErr(null);
    try {
      await api.generateStudyFromAttempt(attemptId);
      await openLearningDashboard();
    } catch (ex: any) {
      setErr(ex.message);
    }
  }

  async function openStudyPackage(pkgId: string) {
    const p = await api.getStudyPackage(pkgId);
    setStudyPkg(p);
    setView("study_view");
  }

  async function launchPractice(mode: string, topic?: string, sourceAttemptId?: string, studyPackageId?: string) {
    const s = await api.startPractice({ mode, topic, source_attempt_id: sourceAttemptId, study_package_id: studyPackageId, count: 6 });
    setPracticeSess(s);
    setPracticeAns({});
    setView("practice");
  }

  async function finishPractice() {
    if (!practiceSess) return;
    const answers = practiceSess.questions.map((q: any) => ({
      qno: q.qno,
      selected_option: practiceAns[q.qno] || null,
      time_spent_sec: 20,
    }));
    const done = await api.submitPractice(practiceSess.session_id, answers);
    setPracticeSess(done);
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
          <div style={{ display: "flex", gap: 8 }}>
            <button className="btn btn-accent" onClick={() => handleGenerateStudy(resultData.attempt_id)}>Generate Study Packages</button>
            <button className="btn" onClick={openLearningDashboard}>Learning Dashboard</button>
            <button className="btn" onClick={() => loadCatalog()}>← Exam Library</button>
          </div>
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

  if (view === "learning" && dashboard) {
    return (
      <>
        <div className="topbar">
          <div className="brand">OMEGA SRI <span>LEARNING</span></div>
          <button className="btn" onClick={() => loadCatalog()}>← Exam Library</button>
        </div>
        <div className="container">
          <div className="card">
            <h2 style={{ marginTop: 0 }}>Personalized Learning Dashboard</h2>
            {dashboard.weak_topics.length === 0 ? <p>Complete a timed mock exam to generate weakness diagnoses.</p> : (
              <div className="grid-2">
                {dashboard.weak_topics.map((w: any, i: number) => (
                  <div key={i} className="stat-box">
                    <strong>{w.topic} — {w.label}</strong>
                    <div style={{ fontSize: 12, color: "var(--slate)", margin: "4px 0 8px" }}>Confidence: {w.confidence} · {w.evidence}</div>
                    {w.section_id !== "all" && (
                      <button className="btn btn-primary" onClick={() => launchPractice("topic", w.topic, dashboard.latest_attempt_id)}>
                        Practice {w.topic}
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Study Packages</h3>
            {dashboard.study_packages.length === 0 ? <p>No study packages generated yet.</p> : (
              <table>
                <thead><tr><th>Topic</th><th>Version</th><th>Diagnosis</th><th>Status</th><th>Action</th></tr></thead>
                <tbody>
                  {dashboard.study_packages.map((p: any) => (
                    <tr key={p.id}>
                      <td>{p.topic}</td><td>v{p.version}</td><td>{p.diagnosis_label}</td>
                      <td>{p.is_completed ? "Completed" : "Pending"}</td>
                      <td style={{ display: "flex", gap: 6 }}>
                        <button className="btn btn-primary" onClick={() => openStudyPackage(p.id)}>Open</button>
                        <button className="btn btn-accent" onClick={() => launchPractice("retest", p.topic, dashboard.latest_attempt_id, p.id)}>Retest</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Practice &amp; Retest History</h3>
            <table>
              <thead><tr><th>Mode</th><th>Topic</th><th>Status</th><th>Accuracy</th><th>Improvement</th></tr></thead>
              <tbody>
                {dashboard.practice_sessions.map((s: any) => (
                  <tr key={s.session_id}>
                    <td>{s.mode}</td><td>{s.topic_filter || "Mixed"}</td><td>{s.status}</td>
                    <td>{s.accuracy_pct}%</td>
                    <td>{s.improvement_delta_pct !== null ? `${s.improvement_delta_pct >= 0 ? "+" : ""}${s.improvement_delta_pct}%` : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </>
    );
  }

  if (view === "study_view" && studyPkg) {
    const c = studyPkg.content;
    return (
      <>
        <div className="topbar">
          <div className="brand">OMEGA SRI <span>STUDY</span> · {c.topic} (v{c.version})</div>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="btn btn-primary" onClick={() => downloadAuthedPdf(api.studyPdfUrl(studyPkg.id), `OMEGA_STUDY_${c.topic}_v${c.version}.pdf`)}>
              Download PDF
            </button>
            <button className="btn btn-accent" onClick={async () => { await api.completeStudyPackage(studyPkg.id); openLearningDashboard(); }}>
              {studyPkg.is_completed ? "Completed ✓" : "Mark Completed"}
            </button>
            <button className="btn" onClick={openLearningDashboard}>← Dashboard</button>
          </div>
        </div>
        <div className="container">
          <div className="card">
            <h2 style={{ marginTop: 0 }}>{c.topic} — Mastery Guide</h2>
            <p>{c.topic_overview}</p>
            <h4>Shortcuts &amp; Common Mistakes</h4>
            {c.shortcuts.map((s: string, i: number) => <p key={i}><strong>Shortcut:</strong> {s}</p>)}
            {c.common_mistakes.map((m: string, i: number) => <p key={i}><strong>Watch out:</strong> {m}</p>)}
          </div>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Verified Solved Examples</h3>
            {c.solved_examples.map((ex: any, i: number) => (
              <div key={i} style={{ marginBottom: 14, paddingBottom: 10, borderBottom: "1px solid var(--border)" }}>
                <div style={{ fontSize: 12, color: "var(--slate)" }}>{ex.provenance} · {ex.difficulty}</div>
                <p><strong>{ex.question_text}</strong></p>
                <p style={{ fontSize: 13 }}><strong>Ans: ({ex.correct_answer})</strong> — {ex.detailed_explanation}</p>
              </div>
            ))}
          </div>
        </div>
      </>
    );
  }

  if (view === "practice" && practiceSess) {
    return (
      <>
        <div className="topbar">
          <div className="brand">OMEGA SRI <span>PRACTICE</span> · {practiceSess.topic_filter || "Mixed"} ({practiceSess.target_difficulty})</div>
          <button className="btn" onClick={openLearningDashboard}>← Dashboard</button>
        </div>
        <div className="container">
          {practiceSess.status === "submitted" && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Practice Result: {practiceSess.correct_count}/{practiceSess.total_questions} ({practiceSess.accuracy_pct}%)</h3>
              {practiceSess.improvement_delta_pct !== null && (
                <p><strong>Improvement vs CBT Baseline ({practiceSess.baseline_accuracy_pct}%):</strong> {practiceSess.improvement_delta_pct >= 0 ? "+" : ""}{practiceSess.improvement_delta_pct}%</p>
              )}
            </div>
          )}
          {practiceSess.questions.map((q: any) => (
            <div key={q.qno} className="card">
              <div style={{ fontSize: 12, color: "var(--slate)" }}>Q.{q.qno} · {q.topic} · {q.difficulty} · {q.source_type}</div>
              <p><strong>{q.question_text}</strong></p>
              {(["A", "B", "C", "D"] as const).map((opt) => (
                <div
                  key={opt}
                  className={`opt-card ${(practiceSess.status === "submitted" ? q.selected_option : practiceAns[q.qno]) === opt ? "selected" : ""}`}
                  onClick={() => practiceSess.status === "in_progress" && setPracticeAns({ ...practiceAns, [q.qno]: opt })}
                >
                  <strong>{opt}.</strong><span>{q.options[opt]}</span>
                </div>
              ))}
              {practiceSess.status === "submitted" && (
                <p style={{ fontSize: 13, color: q.is_correct ? "var(--ok)" : "var(--bad)" }}>
                  <strong>Ans: ({q.correct_answer})</strong> — {q.detailed_explanation}
                </p>
              )}
            </div>
          ))}
          {practiceSess.status === "in_progress" && (
            <button className="btn btn-primary" onClick={finishPractice}>Submit Practice Set</button>
          )}
        </div>
      </>
    );
  }

  if (view === "institute" && instDash) {
    const isAdmin = user?.role === "institute_admin";
    return (
      <>
        <div className="topbar">
          <div className="brand">
            OMEGA SRI <span>{isAdmin ? "INSTITUTE ADMIN" : "FACULTY PORTAL"}</span> · {user?.full_name}
          </div>
          <button className="btn" onClick={() => { setToken(null); setUser(null); setView("auth"); }}>Sign Out</button>
        </div>
        <div className="container">
          {err && <div className="card" style={{ borderColor: "var(--bad)", color: "var(--bad)" }}>{err}</div>}
          {portalMsg && <div className="card" style={{ borderColor: "var(--ok)", color: "var(--ok)" }}>{portalMsg}</div>}
          <div className="grid-4" style={{ marginBottom: 16 }}>
            <div className="stat-box"><div className="stat-val">{instDash.students_count}</div><div className="stat-lbl">Students</div></div>
            <div className="stat-box"><div className="stat-val">{instDash.faculty_count}</div><div className="stat-lbl">Faculty</div></div>
            <div className="stat-box"><div className="stat-val">{instDash.active_batches_count}</div><div className="stat-lbl">Active Batches</div></div>
            <div className="stat-box"><div className="stat-val">{instDash.completed_attempts_count}</div><div className="stat-lbl">Completed Attempts</div></div>
          </div>

          {isAdmin && (
            <div className="grid-2">
              <div className="card">
                <h3 style={{ marginTop: 0 }}>Create Faculty / Student Account</h3>
                <input placeholder="Full Name" value={newUserName} onChange={(e) => setNewUserName(e.target.value)} />
                <input type="email" placeholder="Email" value={newUserEmail} onChange={(e) => setNewUserEmail(e.target.value)} />
                <input type="password" placeholder="Temporary Password (>= 6 chars)" value={newUserPw} onChange={(e) => setNewUserPw(e.target.value)} />
                <select value={newUserRole} onChange={(e) => setNewUserRole(e.target.value as "student" | "faculty")}>
                  <option value="student">Student</option>
                  <option value="faculty">Faculty</option>
                </select>
                <button className="btn btn-primary" onClick={async () => {
                  setErr(null); setPortalMsg(null);
                  try {
                    const created = await api.createPortalUser({ email: newUserEmail, full_name: newUserName, password: newUserPw, role: newUserRole });
                    setPortalMsg(`Created ${created.role}: ${created.email}`);
                    setNewUserEmail(""); setNewUserName(""); setNewUserPw("");
                    await openInstitutePortal();
                  } catch (ex: any) { setErr(ex.message); }
                }}>Create Account</button>
              </div>

              <div className="card">
                <h3 style={{ marginTop: 0 }}>Create Batch</h3>
                <input placeholder="Batch Name" value={newBatchName} onChange={(e) => setNewBatchName(e.target.value)} />
                <input placeholder="Code (e.g. CGL26-A)" value={newBatchCode} onChange={(e) => setNewBatchCode(e.target.value)} />
                <select value={newBatchFaculty} onChange={(e) => setNewBatchFaculty(e.target.value)}>
                  <option value="">Assign Faculty (Optional)</option>
                  {instFaculty.map((f) => <option key={f.id} value={f.id}>{f.full_name} ({f.email})</option>)}
                </select>
                <button className="btn btn-primary" onClick={async () => {
                  if (!newBatchName || !newBatchCode) return;
                  setErr(null); setPortalMsg(null);
                  try {
                    const b = await api.createBatch({ name: newBatchName, code: newBatchCode, faculty_user_id: newBatchFaculty ? Number(newBatchFaculty) : null });
                    setPortalMsg(`Created batch ${b.code}`);
                    setNewBatchName(""); setNewBatchCode(""); setNewBatchFaculty("");
                    await openInstitutePortal();
                  } catch (ex: any) { setErr(ex.message); }
                }}>Create Batch</button>
              </div>
            </div>
          )}

          <div className="card">
            <h3 style={{ marginTop: 0 }}>{isAdmin ? `All Batches (${batches.length})` : `My Assigned Batches (${batches.length})`}</h3>
            {batches.length === 0 ? <p>No batches available.</p> : (
              <table>
                <thead><tr><th>Batch</th><th>Enroll Student</th><th>Assign Exam &amp; Due Date</th><th>Actions</th></tr></thead>
                <tbody>
                  {batches.map((b) => (
                    <tr key={b.id}>
                      <td>
                        <strong>{b.name}</strong> ({b.code})
                        {b.is_archived && <div style={{ fontSize: 11, color: "var(--bad)" }}>Archived</div>}
                      </td>
                      <td>
                        <select value={enrollSel[b.id] || ""} onChange={(e) => setEnrollSel({ ...enrollSel, [b.id]: e.target.value })}>
                          <option value="">Select Student...</option>
                          {instStudents.map((s) => <option key={s.id} value={s.id}>{s.full_name} ({s.email})</option>)}
                        </select>
                        <button className="btn" onClick={async () => {
                          const sid = Number(enrollSel[b.id]);
                          if (!sid) return;
                          setErr(null); setPortalMsg(null);
                          try {
                            const res = await api.enrollStudents(b.id, [sid]);
                            setPortalMsg(`Batch ${b.code}: enrolled=${res.enrolled}, already_enrolled=${res.already_enrolled}`);
                          } catch (ex: any) { setErr(ex.message); }
                        }}>Enroll</button>
                      </td>
                      <td>
                        <select value={assignPaperSel[b.id] || (papers[0]?.id || "")} onChange={(e) => setAssignPaperSel({ ...assignPaperSel, [b.id]: e.target.value })}>
                          {papers.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
                        </select>
                        <input type="date" value={assignDueSel[b.id] || ""} onChange={(e) => setAssignDueSel({ ...assignDueSel, [b.id]: e.target.value })} />
                        <button className="btn btn-accent" onClick={async () => {
                          const pid = assignPaperSel[b.id] || papers[0]?.id;
                          if (!pid) return;
                          setErr(null); setPortalMsg(null);
                          try {
                            const dueIso = assignDueSel[b.id] ? `${assignDueSel[b.id]}T23:59:00Z` : null;
                            await api.assignToBatch(b.id, { assignment_type: "exam", paper_id: pid, due_at: dueIso });
                            setPortalMsg(`Assigned ${pid} to ${b.code}`);
                          } catch (ex: any) { setErr(ex.message); }
                        }}>Assign Exam</button>
                      </td>
                      <td style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        <button className="btn btn-primary" onClick={() => api.batchPerformance(b.id).then(setBatchPerf)}>Performance</button>
                        <button className="btn" onClick={() => downloadAuthedPdf(`/api/v1/portal/batches/${b.id}/report.pdf`, `BATCH_REPORT_${b.code}.pdf`)}>Report PDF</button>
                        <button className="btn" onClick={async () => {
                          const j = await api.triggerBatchReportAsync(b.id);
                          setPortalMsg(`Async report job ${j.job_id}: ${j.status}`);
                        }}>Async Report</button>
                        {isAdmin && (
                          <button className="btn btn-danger" onClick={async () => {
                            await api.updateBatch(b.id, { is_archived: !b.is_archived });
                            await openInstitutePortal();
                          }}>{b.is_archived ? "Restore" : "Archive"}</button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
          {batchPerf && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Batch Performance: {batchPerf.batch_name}</h3>
              <p>Enrolled: {batchPerf.enrolled_students} · Completed Attempts: {batchPerf.total_completed_attempts}</p>
              <table>
                <thead><tr><th>Student</th><th>Attempts</th><th>Latest Score</th></tr></thead>
                <tbody>
                  {batchPerf.students.map((s: any) => (
                    <tr key={s.user_id}><td>{s.full_name}</td><td>{s.attempts_count}</td><td>{s.latest_score !== null ? `${s.latest_score}/${s.latest_max}` : "—"}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </>
    );
  }

  if (view === "admin" && adminData) {
    return (
      <>
        <div className="topbar">
          <div className="brand">OMEGA SRI <span>SUPER ADMIN</span> · {user?.full_name}</div>
          <button className="btn" onClick={() => { setToken(null); setUser(null); setView("auth"); }}>Sign Out</button>
        </div>
        <div className="container">
          <div className="grid-4" style={{ marginBottom: 16 }}>
            <div className="stat-box"><div className="stat-val">{adminData.ov.tenants_count}</div><div className="stat-lbl">Tenants</div></div>
            <div className="stat-box"><div className="stat-val">{adminData.ov.users_count}</div><div className="stat-lbl">Users</div></div>
            <div className="stat-box"><div className="stat-val">{adminData.ov.completed_cbt_attempts}</div><div className="stat-lbl">CBT Attempts</div></div>
            <div className="stat-box"><div className="stat-val">{adminData.ov.study_packages_generated}</div><div className="stat-lbl">Study Packages</div></div>
          </div>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Institutes &amp; Subscriptions</h3>
            <table>
              <thead><tr><th>Name</th><th>Slug</th><th>Plan</th><th>Max Students</th><th>Active</th></tr></thead>
              <tbody>
                {adminData.tn.map((t: any) => (
                  <tr key={t.id}><td>{t.name}</td><td>{t.slug}</td><td>{t.plan}</td><td>{t.max_students ?? "—"}</td><td>{t.is_active ? "Yes" : "No"}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </>
    );
  }

  return (
    <>
      <div className="topbar">
        <div className="brand">OMEGA SRI <span>STUDENT</span> · {user?.full_name}</div>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="btn btn-accent" onClick={openLearningDashboard}>Learning Dashboard</button>
          <button className="btn" onClick={() => { setToken(null); localStorage.removeItem("omega_v3_active_attempt"); setUser(null); setView("auth"); }}>Sign Out</button>
        </div>
      </div>
      <div className="container">
        {assigned.length > 0 && (
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Assigned by Your Institute</h3>
            <div className="grid-2">
              {assigned.map((a) => (
                <div key={a.id} className="stat-box">
                  <strong>{a.paper_id || a.study_topic}</strong>
                  <div style={{ fontSize: 12, color: "var(--slate)", margin: "4px 0 8px" }}>Type: {a.assignment_type}</div>
                  {a.paper_id && <button className="btn btn-primary" onClick={() => openInstructions(a.paper_id)}>Start Assigned Exam</button>}
                </div>
              ))}
            </div>
          </div>
        )}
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

