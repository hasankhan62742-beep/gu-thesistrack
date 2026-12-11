/**
 * GU ThesisTrack — API client (typed contract for /api/v1), kept from the
 * repo stub and extended. The live FastAPI backend is used ONLY when
 * NEXT_PUBLIC_API_URL is set; otherwise the frontend runs in local demo mode
 * and says so in the UI. No backend URL is invented here.
 */
export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";
export const isLiveBackend = API_BASE.length > 0;

export interface TokenResponse { access_token: string; token_type: "bearer"; tenant_id: string; roles: string[]; }
export interface CaseOut { id: string; case_ref: string; student_id: string; title: string; current_stage_id: string | null; current_status: string; progress_percent: number; is_demo: boolean; }
export interface StageOut { order: number; name: string; sla_days: number; owner_role: string; escalation_role: string; required_documents: string[]; }
export interface ComplianceResult { rule_id: string; rule_description: string; result: "pass" | "warning" | "fail" | "not_applicable" | "not_configured"; evidence: string; explanation: string; recommendation: string; rule_version: number; }
export interface ComplianceReport { results: ComplianceResult[]; score_percent: number; passed: number; failed: number; warnings: number; not_configured: number; score_note: string; }

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (!isLiveBackend) throw new Error("Live backend not configured — set NEXT_PUBLIC_API_URL to connect to the FastAPI backend. Demo mode uses local data.");
  const token = typeof window !== "undefined" ? window.sessionStorage.getItem("tt_token") : null;
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(init.headers ?? {}) },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail ?? `API error ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  async login(email: string, password: string): Promise<TokenResponse> {
    const token = await request<TokenResponse>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
    window.sessionStorage.setItem("tt_token", token.access_token);
    return token;
  },
  logout(): void { window.sessionStorage.removeItem("tt_token"); },
  listCases(page = 1, pageSize = 20): Promise<CaseOut[]> { return request<CaseOut[]>(`/research-cases?page=${page}&page_size=${pageSize}`); },
  getCase(id: string): Promise<CaseOut> { return request<CaseOut>(`/research-cases/${id}`); },
  listStages(): Promise<StageOut[]> { return request<StageOut[]>("/workflows/default/stages"); },
  runCompliance(caseId: string, text: string, docMeta?: Record<string, unknown>): Promise<ComplianceReport> {
    return request<ComplianceReport>("/compliance/run", { method: "POST", body: JSON.stringify({ case_id: caseId, text, doc_meta: docMeta ?? null }) });
  },
  analyzeIntegrity(caseId: string, bodyText: string, referenceText: string) {
    return request("/integrity/analyze", { method: "POST", body: JSON.stringify({ case_id: caseId, body_text: bodyText, reference_text: referenceText }) });
  },
  analyticsOverview() { return request("/analytics/overview"); },
  async health(): Promise<{ ok: boolean; status: number }> {
    if (!isLiveBackend) return { ok: false, status: 0 };
    try { const r = await fetch(`${API_BASE.replace(/\/api\/v1$/, "")}/health`); return { ok: r.ok, status: r.status }; }
    catch { return { ok: false, status: 0 }; }
  },
};

export const API_ENDPOINT_GROUPS: { group: string; method: string; path: string; description: string }[] = [
  { group: "auth", method: "POST", path: "/api/v1/auth/login", description: "Login with email + password, returns a JWT bearer token." },
  { group: "auth", method: "GET", path: "/api/v1/auth/me", description: "Current user profile and roles." },
  { group: "research-cases", method: "GET", path: "/api/v1/research-cases", description: "List research cases (paginated, role- and tenant-scoped)." },
  { group: "research-cases", method: "GET", path: "/api/v1/research-cases/{case_id}", description: "One case by id." },
  { group: "research-cases", method: "POST", path: "/api/v1/research-cases", description: "Create a research case." },
  { group: "workflows", method: "GET", path: "/api/v1/workflows/default/stages", description: "The 28 default workflow stages." },
  { group: "workflows", method: "POST", path: "/api/v1/workflows/validate-transition", description: "Validate a stage transition (current stage, target stage, role)." },
  { group: "workflows", method: "GET", path: "/api/v1/workflows/cases/{case_ref}/timeline", description: "Stage timeline for a case." },
  { group: "compliance", method: "GET", path: "/api/v1/compliance/rules", description: "List configurable compliance rules (BASR-01..10)." },
  { group: "compliance", method: "POST", path: "/api/v1/compliance/run", description: "Run the compliance check on pasted text + optional document metadata." },
  { group: "integrity", method: "POST", path: "/api/v1/integrity/analyze", description: "Parse bibliography, flag duplicates / missing fields / uncited entries." },
  { group: "integrity", method: "POST", path: "/api/v1/integrity/similarity-reports", description: "Record an uploaded similarity report (provider, %, reviewer, decision)." },
  { group: "basr", method: "GET", path: "/api/v1/basr/queue", description: "BASR decision queue with days-pending." },
  { group: "basr", method: "POST", path: "/api/v1/basr/decisions", description: "Record a human BASR decision (no auto-approve path)." },
  { group: "basr", method: "GET", path: "/api/v1/basr/meetings", description: "List BASR meetings." },
  { group: "examiners", method: "POST", path: "/api/v1/examiners/nominations", description: "Nominate an external examiner." },
  { group: "examiners", method: "GET", path: "/api/v1/examiners/nominations", description: "List examiner nominations." },
  { group: "viva", method: "POST", path: "/api/v1/viva/schedules", description: "Schedule a viva voce." },
  { group: "viva", method: "GET", path: "/api/v1/viva/schedules", description: "List viva schedules." },
  { group: "notifications", method: "GET", path: "/api/v1/notifications/events", description: "List notification events." },
  { group: "notifications", method: "POST", path: "/api/v1/notifications/send-in-app", description: "Send an in-app notification." },
  { group: "notifications", method: "POST", path: "/api/v1/notifications/send-whatsapp", description: "Send a WhatsApp notification — DEMO stub in the backend; WhatsApp is NOT configured." },
  { group: "notifications", method: "POST", path: "/api/v1/notifications/whatsapp/webhook-verify", description: "Verify the WhatsApp webhook (Meta verification)." },
  { group: "analytics", method: "GET", path: "/api/v1/analytics/overview", description: "Pipeline overview metrics." },
  { group: "audit", method: "GET", path: "/api/v1/audit/logs", description: "List audit log entries." },
  { group: "admin", method: "POST", path: "/api/v1/admin/users", description: "Create a user." },
  { group: "admin", method: "GET", path: "/api/v1/admin/roles", description: "List roles." },
  { group: "admin", method: "GET", path: "/api/v1/admin/integrations", description: "List integration settings (WhatsApp / Email / Turnitin / DOI)." },
];
