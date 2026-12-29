const API_BASE = "";

export function getToken(): string | null {
  return localStorage.getItem("omega_v3_token");
}

export function setToken(t: string | null): void {
  if (t) localStorage.setItem("omega_v3_token", t);
  else localStorage.removeItem("omega_v3_token");
}

export async function downloadAuthedPdf(path: string, filename: string): Promise<void> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`${API_BASE}${path}`, { headers });
  if (!res.ok) throw new Error(`PDF download failed (HTTP ${res.status})`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string> | undefined),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  register: (body: { email: string; full_name: string; password: string; tenant_slug?: string }) =>
    req<{ access_token: string; user: any }>("/api/v1/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (body: { email: string; password: string }) =>
    req<{ access_token: string; user: any }>("/api/v1/auth/login", { method: "POST", body: JSON.stringify(body) }),
  me: () => req<any>("/api/v1/auth/me"),
  listPapers: (tier?: string) => req<any[]>(`/api/v1/exams/papers${tier ? `?tier=${encodeURIComponent(tier)}` : ""}`),
  getInstructions: (paperId: string) => req<any>(`/api/v1/exams/papers/${paperId}/instructions`),
  startAttempt: (paperId: string) =>
    req<any>("/api/v1/cbt/attempts/start", { method: "POST", body: JSON.stringify({ paper_id: paperId }) }),
  getAttemptState: (attemptId: string) => req<any>(`/api/v1/cbt/attempts/${attemptId}/state`),
  saveResponse: (
    attemptId: string,
    qno: number,
    body: { selected_option: "A" | "B" | "C" | "D" | null; is_marked_for_review: boolean; time_spent_delta_sec: number }
  ) => req<any>(`/api/v1/cbt/attempts/${attemptId}/responses/${qno}`, { method: "PUT", body: JSON.stringify(body) }),
  nextSection: (attemptId: string) => req<any>(`/api/v1/cbt/attempts/${attemptId}/next-section`, { method: "POST" }),
  submitAttempt: (attemptId: string) => req<any>(`/api/v1/cbt/attempts/${attemptId}/submit`, { method: "POST" }),
  getResult: (attemptId: string) => req<any>(`/api/v1/cbt/attempts/${attemptId}/result`),
  getHistory: () => req<any[]>("/api/v1/cbt/attempts/history"),

  // Stage 2: Personalized Study & Targeted Adaptive Practice
  generateStudyFromAttempt: (attemptId: string) =>
    req<any[]>(`/api/v1/study/generate-from-attempt/${attemptId}`, { method: "POST" }),
  listStudyPackages: () => req<any[]>("/api/v1/study/packages"),
  getStudyPackage: (pkgId: string) => req<any>(`/api/v1/study/packages/${pkgId}`),
  completeStudyPackage: (pkgId: string) => req<any>(`/api/v1/study/packages/${pkgId}/complete`, { method: "POST" }),
  studyPdfUrl: (pkgId: string) => `/api/v1/study/packages/${pkgId}/pdf`,
  startPractice: (body: { mode: string; topic?: string; source_attempt_id?: string; study_package_id?: string; count?: number }) =>
    req<any>("/api/v1/practice/sessions/start", { method: "POST", body: JSON.stringify(body) }),
  submitPractice: (sessionId: string, answers: Array<{ qno: number; selected_option: "A" | "B" | "C" | "D" | null; time_spent_sec: number }>) =>
    req<any>(`/api/v1/practice/sessions/${sessionId}/submit`, { method: "POST", body: JSON.stringify({ answers }) }),
  getLearningDashboard: () => req<any>("/api/v1/practice/dashboard"),

  // Stage 3: Institute B2B, Faculty, Student Assignments & Super-Admin
  onboardInstitute: (body: { institute_name: string; slug: string; admin_email: string; admin_name: string; admin_password: string }) =>
    req<any>("/api/v1/portal/institutes/onboard", { method: "POST", body: JSON.stringify(body) }),
  portalDashboard: () => req<any>("/api/v1/portal/dashboard"),
  portalUsers: (role?: string) => req<any[]>(`/api/v1/portal/users${role ? `?role=${role}` : ""}`),
  createPortalUser: (body: { email: string; full_name: string; password: string; role: "faculty" | "student" }) =>
    req<any>("/api/v1/portal/users", { method: "POST", body: JSON.stringify(body) }),
  listBatches: () => req<any[]>("/api/v1/portal/batches"),
  createBatch: (body: { name: string; code: string; faculty_user_id?: number | null }) =>
    req<any>("/api/v1/portal/batches", { method: "POST", body: JSON.stringify(body) }),
  updateBatch: (batchId: string, body: { name?: string; is_archived?: boolean }) =>
    req<any>(`/api/v1/portal/batches/${batchId}`, { method: "PATCH", body: JSON.stringify(body) }),
  enrollStudents: (batchId: string, studentIds: number[]) =>
    req<any>(`/api/v1/portal/batches/${batchId}/enroll`, { method: "POST", body: JSON.stringify({ student_ids: studentIds }) }),
  assignToBatch: (batchId: string, body: { assignment_type: "exam" | "study_topic"; paper_id?: string; study_topic?: string; due_at?: string | null }) =>
    req<any>(`/api/v1/portal/batches/${batchId}/assignments`, { method: "POST", body: JSON.stringify(body) }),
  batchPerformance: (batchId: string) => req<any>(`/api/v1/portal/batches/${batchId}/performance`),
  triggerBatchReportAsync: (batchId: string) => req<any>(`/api/v1/portal/batches/${batchId}/report-async`, { method: "POST" }),
  studentAssignments: () => req<any[]>("/api/v1/portal/student/assignments"),
  adminOverview: () => req<any>("/api/v1/admin/overview"),
  adminTenants: () => req<any[]>("/api/v1/admin/tenants"),
  adminAuditLogs: () => req<any[]>("/api/v1/admin/audit-logs"),
  analyticsOverview: (params?: { exam_id?: string; subject?: string; date_from?: string; date_to?: string; attempt_id?: string }) => {
    const qs = new URLSearchParams();
    if (params?.exam_id) qs.set("exam_id", params.exam_id);
    if (params?.subject) qs.set("subject", params.subject);
    if (params?.date_from) qs.set("date_from", params.date_from);
    if (params?.date_to) qs.set("date_to", params.date_to);
    if (params?.attempt_id) qs.set("attempt_id", params.attempt_id);
    const qstr = qs.toString();
    return req<any>(`/api/v1/analytics/overview${qstr ? `?${qstr}` : ""}`);
  },
  analyticsResources: (topic?: string) => req<any[]>(`/api/v1/analytics/resources${topic ? `?topic=${encodeURIComponent(topic)}` : ""}`),
  updateRecommendationStatus: (recId: string, status: "recommended" | "viewed" | "completed") =>
    req<any>(`/api/v1/analytics/recommendations/${recId}/status?status=${status}`, { method: "POST" }),
  unclassifiedQuestions: (limit = 10) => req<any>(`/api/v1/analytics/unclassified?limit=${limit}`),
  classifyQuestion: (body: { paper_id: string; qno: number; section_id: string; subject: string; topic: string; subtopic: string; difficulty?: string }) =>
    req<any>("/api/v1/analytics/classify-question", { method: "POST", body: JSON.stringify(body) }),
};

