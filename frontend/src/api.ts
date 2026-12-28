const API_BASE = "";

export function getToken(): string | null {
  return localStorage.getItem("omega_v3_token");
}

export function setToken(t: string | null): void {
  if (t) localStorage.setItem("omega_v3_token", t);
  else localStorage.removeItem("omega_v3_token");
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
};

