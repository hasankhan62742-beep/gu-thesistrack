/**
 * GU ThesisTrack — API client (typed contract for /api/v1), kept from the
 * repo stub and extended. The live FastAPI backend is used ONLY when
 * NEXT_PUBLIC_API_URL is set; otherwise the frontend runs in local demo mode
 * and says so in the UI. No backend URL is invented here.
 */
export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";
export const isLiveBackend = API_BASE.length > 0;
/** Explicit local-dev demo opt-in. Production never sets this, so demo
 *  accounts/data/UI are unreachable there even if the API URL is missing. */
export const isDemoMode = !isLiveBackend && process.env.NEXT_PUBLIC_DEMO_MODE === "1";

export interface TokenResponse { access_token: string; token_type: "bearer"; tenant_id: string; roles: string[]; refresh_token?: string; mfa_setup_required?: boolean; }

/** Thrown by api.login when the server challenges for a second factor.
 *  Carries the short-lived mfa_token for POST /auth/mfa/verify. No
 *  access/refresh token is issued on this path. */
export class MfaRequiredError extends Error {
  readonly mfaToken: string;
  constructor(mfaToken: string) {
    super("Two-factor authentication required.");
    this.name = "MfaRequiredError";
    this.mfaToken = mfaToken;
  }
}

/** Thrown by api.login when the password is correct but the account's
 *  email was never verified (self-signup). The caller shows the
 *  code-entry / resend path. */
export class EmailNotVerifiedError extends Error {
  constructor() {
    super("Please verify your email first. Enter the 6-digit code we sent you, or request a new one.");
    this.name = "EmailNotVerifiedError";
  }
}

export interface MessageResponse { message: string; email: string; }

/** Self-built profile; fields are null until the user fills them in. */
export interface UserProfile {
  faculty_id: string | null; faculty_name: string | null;
  department_id: string | null; department_name: string | null;
  semester: number | null; designation: string | null;
  registration_number: string | null; avatar_data_url: string | null;
}

export interface AdminUser {
  id: string; full_name: string; email: string; roles: string[];
  is_active: boolean; is_verified: boolean; created_at: string | null;
  profile: UserProfile;
}

export interface FacultyWithDepartments {
  id: string; name: string; code: string;
  departments: { id: string; name: string; code: string }[];
}

export interface UpdateProfileBody {
  full_name?: string;
  faculty_id?: string | null;
  department_id?: string | null;
  semester?: number | null;
  designation?: string | null;
  registration_number?: string | null;
  avatar_data_url?: string | null;
}

export const ALL_ROLE_NAMES = [
  "super_admin", "university_admin", "basr_director", "oric_admin", "dean",
  "hod", "coordinator", "supervisor", "co_supervisor", "external_examiner",
  "student", "coe_staff",
] as const;

export const ROLE_LABELS: Record<string, string> = {
  super_admin: "Platform Super Admin",
  university_admin: "University Admin",
  basr_director: "BASR Director",
  oric_admin: "ORIC Administrator",
  dean: "Dean",
  hod: "Head of Department",
  coordinator: "Research Coordinator",
  supervisor: "Supervisor",
  co_supervisor: "Co-Supervisor",
  external_examiner: "External Examiner",
  student: "Student / Research Scholar",
  coe_staff: "Controller of Examinations Staff",
};

/** API error that keeps the server's structured detail (FastAPI renders
 *  {"detail": ...} where detail may be a string or an object). */
export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;
  constructor(status: number, detail: unknown) {
    super(typeof detail === "string" ? detail : `API error ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}
export interface CaseOut { id: string; case_ref: string; student_id: string; title: string; current_stage_id: string | null; current_stage_order: number; current_stage_name: string | null; stage_entered_at: string | null; current_status: string; progress_percent: number; is_demo: boolean; supervisor_id: string | null; co_supervisor_id: string | null; research_area: string | null; program_level: string | null; student_name: string | null; student_email?: string | null; registration_no: string | null; supervisor_name: string | null; co_supervisor_name: string | null; department_id: string | null; department_name: string | null; basr_ref: string | null; }
export interface CaseTransitionOut { case: CaseOut; from_stage_order: number; to_stage_order: number; action: string; message: string; }
export interface CaseCommentOut { id: string; case_id: string; author_id: string; author_name: string | null; author_role: string | null; body: string; created_at: string | null; }
export interface BasrDecisionOut { id: string; case_id: string; case_ref: string | null; meeting_id: string | null; meeting_ref: string | null; agenda_item_id: string | null; decision_type: string; decision_date: string; approval_ref: string | null; decision_maker: string; remarks: string | null; conditions: string | null; current_stage_order: number | null; current_status: string | null; seal_configured?: boolean; sealed?: boolean; seal?: string | null; sealed_at?: string | null; }
export interface StageOut { order: number; name: string; sla_days: number; owner_role: string; escalation_role: string; required_documents: string[]; }
export interface ComplianceResult { rule_id: string; rule_description: string; result: "pass" | "warning" | "fail" | "not_applicable" | "not_configured"; evidence: string; explanation: string; recommendation: string; rule_version: number; }
export interface ComplianceReport { results: ComplianceResult[]; score_percent: number; passed: number; failed: number; warnings: number; not_configured: number; score_note: string; }

export interface UserMe { id: string; email: string; full_name: string; tenant_id: string; roles: string[]; is_active?: boolean; mfa_enabled?: boolean; mfa_setup_required?: boolean; profile: UserProfile; intake?: IntakeStatus | null; }
export interface StudentIntake { profile_complete: boolean; missing_fields: string[]; record_id: string | null; registration_no: string | null; department_id: string | null; department_name: string | null; semester: number | null; active_case_id: string | null; active_case_ref: string | null; }
export interface SupervisorIntake { profile_complete: boolean; missing_fields: string[]; record_id: string | null; kind: string | null; designation: string | null; department_id: string | null; department_name: string | null; }
export interface IntakeStatus { roles: string[]; student: StudentIntake | null; supervisor: SupervisorIntake | null; }
export interface StudentRecord { id: string; user_id: string; name: string | null; email: string | null; registration_no: string; department_id: string | null; department_name: string | null; faculty_id: string | null; faculty_name: string | null; semester: number | null; program_level: string | null; status: string | null; case_id: string | null; case_ref: string | null; case_stage_order: number | null; case_stage_name: string | null; case_status: string | null; supervisor_name: string | null; }
export interface SupervisorDirectoryEntry { id: string; user_id: string; name: string | null; kind: "supervisor" | "co_supervisor"; designation: string | null; department_id: string | null; department_name: string | null; }
export interface CreateCaseBody { student_id?: string | null; title: string; research_area?: string | null; program_level?: string | null; supervisor_id?: string | null; co_supervisor_id?: string | null; override_duplicate_active?: boolean; }
export interface ProgressReportOut { id: string; case_id: string; period_label: string; submitted_by: string; content: string; supervisor_feedback: string | null; status: string; submitted_at: string; }
export interface MeetingOut { id: string; case_id: string; supervisor_id: string; meeting_date: string; mode: string; notes: string | null; next_action: string | null; }
export interface TicketOut { id: string; ticket_ref: string; user_id: string; user_name?: string | null; created_at?: string | null; case_id: string | null; subject: string; description: string; status: string; priority: string; assigned_to: string | null; }
export interface NotificationRow { id: string; user_id: string; case_id: string | null; event_type: string; channel: string; title: string; body: string; status: string; read_at: string | null; created_at: string | null; }
export interface DocumentOut { id: string; case_id: string; category: string; file_name: string; mime_type: string; file_size_bytes: number; status: string; version: number; uploaded_by: string; uploaded_by_name?: string | null; uploaded_at: string; }
export interface UploadSessionOut { id: string; case_id: string; category: string; file_name: string; declared_size_bytes: number; declared_sha256: string; declared_mime_type: string; status: string; received_size_bytes: number | null; received_sha256: string | null; received_mime_type: string | null; verification_errors: string | null; document_id: string | null; expires_at: string; created_at: string; }
export interface CapabilityAction { action: string; allowed: boolean; reason: string | null; }
export interface CaseCapabilities { case_id: string; case_ref: string; current_status: string; current_stage_order: number; current_stage_name: string | null; allowedActions: string[]; blockedActions: { action: string; reason: string | null }[]; actions: CapabilityAction[]; }
export interface BasrDecisionCapabilities { decision_id: string; case_id: string; decision_type: string; allowedActions: string[]; blockedActions: { action: string; reason: string | null }[]; actions: CapabilityAction[]; }
export interface BasrQueueItem { id: string; case_ref: string; title: string; status: string; current_stage_order: number; current_stage_name: string; student_name: string | null; registration_no: string | null; supervisor_name: string | null; department_name: string | null; stage_entered_at: string | null; days_pending: number; previous_decisions: number; }

export interface ExaminerDirectoryEntry { user_id: string; name: string | null; email: string | null; designation: string | null; department_id: string | null; department_name: string | null; profile_complete: boolean; }
export interface ExaminerAssignment { id: string; case_id: string; case_ref: string | null; case_title: string | null; student_name: string | null; registration_no: string | null; department_name: string | null; current_stage_order: number | null; current_stage_name: string | null; examiner_user_id: string | null; examiner_name: string; examiner_type: string; status: string; assigned_at: string | null; evaluation_due_date: string | null; evaluation_status: string | null; }
export interface EvaluationOut { id: string; assignment_id: string; case_id: string; case_ref: string | null; recommendation: string | null; comments: string | null; document_id: string | null; status: string; submitted_at: string | null; released: boolean; released_at: string | null; examiner_name: string | null; examiner_user_id: string | null; }
export interface VivaPanelMember { user_id: string | null; name: string; role: string | null; }
export interface VivaResult { id: string; viva_id: string; case_id: string; case_ref: string | null; outcome: string; remarks: string | null; corrections_required: string | null; decided_at: string | null; recorded_by: string | null; current_stage_order: number | null; current_status: string | null; seal_configured: boolean; sealed: boolean; seal: string | null; sealed_at: string | null; }
export interface VivaSchedule { id: string; case_id: string; case_ref: string | null; case_title: string | null; student_name: string | null; registration_no: string | null; scheduled_at: string; venue: string | null; mode: string; panel: VivaPanelMember[]; status: string; result: VivaResult | null; }
export interface SealVerify { configured: boolean; sealed: boolean; valid: boolean | null; seal: string | null; sealed_at: string | null; note: string; }
export interface SubmissionOut { id: string; case_id: string; case_ref: string | null; kind: string; document_id: string | null; file_name: string | null; version: number; status: string; submitted_at: string | null; submitted_by_name: string | null; reviewed_by_name: string | null; review_comment: string | null; reviewed_at: string | null; }
export interface OutboxMessage { id: string; channel: string; event_type: string; recipient: string; title: string; status: string; attempt_count: number; max_attempts: number; last_error: string | null; created_at: string; }

/** Read claims from a JWT without verifying it (verification is the
 *  backend's job on every request). Used only to pick the role label and
 *  the student id for client-side scoping. */
export function decodeJwtPayload(token: string): Record<string, unknown> {
  try {
    const part = token.split(".")[1];
    return JSON.parse(atob(part.replace(/-/g, "+").replace(/_/g, "/")));
  } catch { return {}; }
}

// Tokens persist in localStorage so a page refresh, a new tab, or a
// browser restart keeps the session (owner request 16 Dec 2026: refresh
// must stay on the same page, never bounce to /login). Sessions created
// before this change kept tokens in sessionStorage — migrate on read.
const ACCESS_KEY = "tt_token";
const REFRESH_KEY = "tt_refresh_token";
function readToken(key: string): string | null {
  if (typeof window === "undefined") return null;
  const v = window.localStorage.getItem(key);
  if (v) return v;
  const legacy = window.sessionStorage.getItem(key);
  if (legacy) {
    window.localStorage.setItem(key, legacy);
    window.sessionStorage.removeItem(key);
  }
  return legacy;
}
function writeToken(key: string, value: string): void {
  window.localStorage.setItem(key, value);
  window.sessionStorage.removeItem(key);
}
function removeToken(key: string): void {
  window.localStorage.removeItem(key);
  window.sessionStorage.removeItem(key);
}
/** True when any stored credential can restore the session on reload. */
export function hasStoredSession(): boolean {
  return hasValidAccessToken() || Boolean(readToken(REFRESH_KEY));
}

let refreshing: Promise<boolean> | null = null;

/** Audit Round 2: access tokens live 15 minutes. On a 401 (outside the
 *  auth endpoints themselves) rotate the refresh token once and retry,
 *  instead of leaving a signed-in-looking shell with dead data. */
async function tryRefresh(): Promise<boolean> {
  if (refreshing) return refreshing;
  refreshing = (async () => {
    try {
      const refreshToken = readToken(REFRESH_KEY);
      if (!refreshToken) return false;
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!res.ok) { clearTokens(); return false; }
      storeTokens((await res.json()) as TokenResponse);
      return true;
    } catch { return false; } finally { refreshing = null; }
  })();
  return refreshing;
}

async function request<T>(path: string, init: RequestInit = {}, retried = false): Promise<T> {
  if (!isLiveBackend) throw new Error("Live backend not configured — set NEXT_PUBLIC_API_URL to connect to the FastAPI backend. Demo mode uses local data.");
  const token = typeof window !== "undefined" ? readToken(ACCESS_KEY) : null;
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(init.headers ?? {}) },
  });
  if (res.status === 401 && !retried && !path.startsWith("/auth/")
      && typeof window !== "undefined" && readToken(REFRESH_KEY)) {
    if (await tryRefresh()) return request<T>(path, init, true);
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(res.status, body.detail ?? res.statusText);
  }
  return res.json() as Promise<T>;
}

/** True when the stored access token exists and has not expired. */
export function hasValidAccessToken(): boolean {
  if (typeof window === "undefined") return false;
  const token = readToken(ACCESS_KEY);
  if (!token) return false;
  const exp = decodeJwtPayload(token).exp;
  return typeof exp === "number" && exp * 1000 > Date.now();
}

function storeTokens(token: TokenResponse): void {
  writeToken(ACCESS_KEY, token.access_token);
  if (token.refresh_token) writeToken(REFRESH_KEY, token.refresh_token);
}

function clearTokens(): void {
  removeToken(ACCESS_KEY);
  removeToken(REFRESH_KEY);
}

export const api = {
  /** Login. Throws MfaRequiredError when the account has TOTP MFA
   *  enabled and no second factor was supplied — the caller must then
   *  prompt for the 6-digit code and call verifyMfa. */
  async login(email: string, password: string, totpCode?: string): Promise<TokenResponse> {
    try {
      const token = await request<TokenResponse>("/auth/login", { method: "POST", body: JSON.stringify({ email, password, totp_code: totpCode ?? null }) });
      storeTokens(token);
      return token;
    } catch (e) {
      if (e instanceof ApiError && e.status === 401 && typeof e.detail === "object" && e.detail !== null
        && (e.detail as Record<string, unknown>).code === "mfa_required") {
        throw new MfaRequiredError(String((e.detail as Record<string, unknown>).mfa_token ?? ""));
      }
      if (e instanceof ApiError && e.status === 403 && typeof e.detail === "object" && e.detail !== null
        && (e.detail as Record<string, unknown>).code === "email_not_verified") {
        throw new EmailNotVerifiedError();
      }
      throw e;
    }
  },
  /** Self-signup (student role only). The server emails a 6-digit
   *  verification code; the account cannot log in until it is confirmed. */
  register(fullName: string, email: string, password: string): Promise<MessageResponse> {
    return request<MessageResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ full_name: fullName, email, password }),
    });
  },
  /** Confirm the emailed 6-digit verification code. */
  verifyEmail(email: string, code: string): Promise<MessageResponse> {
    return request<MessageResponse>("/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ email, code }),
    });
  },
  /** Ask the server to email a fresh verification code (60s cooldown
   *  server-side; the response is the same either way). */
  resendVerification(email: string): Promise<MessageResponse> {
    return request<MessageResponse>("/auth/resend-verification", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },
  /** Request a password-reset code by email. The response is the same
   *  whether or not the account exists (no enumeration). */
  forgotPassword(email: string): Promise<MessageResponse> {
    return request<MessageResponse>("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },
  /** Set a new password with the emailed 6-digit reset code. */
  resetPassword(email: string, code: string, newPassword: string): Promise<MessageResponse> {
    return request<MessageResponse>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ email, code, new_password: newPassword }),
    });
  },
  /** Complete an MFA-challenged login with the 6-digit authenticator code. */
  async verifyMfa(mfaToken: string, totpCode: string): Promise<TokenResponse> {
    const token = await request<TokenResponse>("/auth/mfa/verify", { method: "POST", body: JSON.stringify({ mfa_token: mfaToken, totp_code: totpCode }) });
    storeTokens(token);
    return token;
  },
  /** Rotate the refresh token (access tokens live 15 minutes). */
  async refreshTokens(): Promise<TokenResponse> {
    const refreshToken = typeof window !== "undefined" ? readToken(REFRESH_KEY) : null;
    if (!refreshToken) throw new Error("No refresh token stored — sign in again.");
    const token = await request<TokenResponse>("/auth/refresh", { method: "POST", body: JSON.stringify({ refresh_token: refreshToken }) });
    storeTokens(token);
    return token;
  },
  /** Server-side logout: revokes the refresh token, then clears storage. */
  async logout(): Promise<void> {
    const refreshToken = typeof window !== "undefined" ? readToken(REFRESH_KEY) : null;
    try {
      if (refreshToken) await request("/auth/logout", { method: "POST", body: JSON.stringify({ refresh_token: refreshToken }) });
    } catch { /* already logged out server-side; still clear local tokens */ }
    clearTokens();
  },
  me(): Promise<UserMe> { return request<UserMe>("/auth/me"); },
  /** Save your own profile (name, faculty, department, semester /
   *  designation, registration number, profile picture). */
  updateProfile(body: UpdateProfileBody): Promise<UserMe> {
    return request<UserMe>("/auth/me/profile", {
      method: "PATCH", body: JSON.stringify(body),
    });
  },
  /** Live faculties with their departments, for profile dropdowns. */
  listDepartments(): Promise<FacultyWithDepartments[]> {
    return request<FacultyWithDepartments[]>("/departments");
  },
  /** Change the signed-in user's password. The backend revokes ALL
   *  refresh tokens, so every session (including this one) must sign
   *  in again with the new password afterwards. */
  changePassword(currentPassword: string, newPassword: string): Promise<{ detail: string }> {
    return request<{ detail: string }>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
  },
  /** Admin only: tenant-scoped user list for Users & Roles. */
  listUsers(): Promise<AdminUser[]> { return request<AdminUser[]>("/admin/users"); },
  /** Admin only: replace a user's role set (how BASR/supervisor/etc.
   *  roles are granted to self-signed-up accounts). */
  updateUserRoles(userId: string, roles: string[]): Promise<AdminUser> {
    return request<AdminUser>(`/admin/users/${userId}/roles`, {
      method: "PATCH", body: JSON.stringify({ roles }),
    });
  },
  /** Admin only: disable / re-enable an account. */
  setUserActive(userId: string, isActive: boolean): Promise<AdminUser> {
    return request<AdminUser>(`/admin/users/${userId}`, {
      method: "PATCH", body: JSON.stringify({ is_active: isActive }),
    });
  },
  listCases(page = 1, pageSize = 20): Promise<CaseOut[]> { return request<CaseOut[]>(`/research-cases?page=${page}&page_size=${pageSize}`); },
  /** Intake status: profile completeness (missing fields named),
   *  research record, active case. Syncs records server-side. */
  intakeMe(): Promise<IntakeStatus> { return request<IntakeStatus>("/intake/me"); },
  /** Live student records, role-scoped by the server. */
  listStudents(): Promise<StudentRecord[]> { return request<StudentRecord[]>("/students"); },
  /** Supervisor + co-supervisor directory for assignment dropdowns. */
  listSupervisors(): Promise<SupervisorDirectoryEntry[]> { return request<SupervisorDirectoryEntry[]>("/supervisors"); },
  /** Start a research case (student: own case; coordinator/admin:
   *  any student record). Server enforces one active case. */
  createCase(body: CreateCaseBody): Promise<CaseOut> {
    return request<CaseOut>("/research-cases", { method: "POST", body: JSON.stringify(body) });
  },
  /** Assign/change supervisor and/or co-supervisor (coordinator/HoD/
   *  Dean/admin; omitted = unchanged, null = clear). */
  assignSupervisor(caseId: string, body: { supervisor_id?: string | null; co_supervisor_id?: string | null }): Promise<CaseOut> {
    return request<CaseOut>(`/research-cases/${caseId}/assign-supervisor`, { method: "POST", body: JSON.stringify(body) });
  },
  getCase(id: string): Promise<CaseOut> { return request<CaseOut>(`/research-cases/${id}`); },
  listStages(): Promise<StageOut[]> { return request<StageOut[]>("/workflows/default/stages"); },
  listBasrQueue(): Promise<BasrQueueItem[]> { return request<BasrQueueItem[]>("/basr/queue"); },
  /** Advance one stage / return to an earlier stage (server-enforced:
   *  owner role + relationship + required documents + BASR gate). */
  transitionCase(caseId: string, action: "advance" | "return", targetStageOrder?: number, reason?: string, override = false): Promise<CaseTransitionOut> {
    return request<CaseTransitionOut>(`/research-cases/${caseId}/transition`, {
      method: "POST",
      body: JSON.stringify({ action, target_stage_order: targetStageOrder ?? null, reason: reason ?? null, override }),
    });
  },
  listCaseComments(caseId: string): Promise<CaseCommentOut[]> {
    return request<CaseCommentOut[]>(`/research-cases/${caseId}/comments`);
  },
  addCaseComment(caseId: string, body: string): Promise<CaseCommentOut> {
    return request<CaseCommentOut>(`/research-cases/${caseId}/comments`, {
      method: "POST", body: JSON.stringify({ body }),
    });
  },
  /** Record a human BASR decision. Reference number is generated by
   *  the server; decision_maker comes from the JWT. */
  recordBasrDecision(caseId: string, decisionType: string, remarks?: string, conditions?: string): Promise<BasrDecisionOut> {
    return request<BasrDecisionOut>("/basr/decisions", {
      method: "POST",
      body: JSON.stringify({ case_id: caseId, decision_type: decisionType, remarks: remarks || null, conditions: conditions || null }),
    });
  },
  listBasrDecisions(): Promise<BasrDecisionOut[]> { return request<BasrDecisionOut[]>("/basr/decisions"); },
  markNotificationRead(id: string): Promise<{ id: string; read_at: string }> {
    return request(`/notifications/${id}/read`, { method: "POST" });
  },
  markAllNotificationsRead(): Promise<{ updated: number; read_at: string }> {
    return request("/notifications/read-all", { method: "POST" });
  },
  listNotifications(): Promise<NotificationRow[]> { return request<NotificationRow[]>("/notifications"); },
  listProgressReports(caseId?: string): Promise<ProgressReportOut[]> {
    return request<ProgressReportOut[]>(caseId ? `/progress-reports?case_id=${caseId}` : "/progress-reports");
  },
  createProgressReport(caseId: string, periodLabel: string, content: string): Promise<ProgressReportOut> {
    return request<ProgressReportOut>("/progress-reports", { method: "POST", body: JSON.stringify({ case_id: caseId, period_label: periodLabel, content }) });
  },
  listMeetings(caseId?: string): Promise<MeetingOut[]> {
    return request<MeetingOut[]>(caseId ? `/supervision-meetings?case_id=${caseId}` : "/supervision-meetings");
  },
  createMeeting(caseId: string, meetingDate: string, notes?: string, nextAction?: string): Promise<MeetingOut> {
    return request<MeetingOut>("/supervision-meetings", { method: "POST", body: JSON.stringify({ case_id: caseId, meeting_date: meetingDate, mode: "in_person", notes: notes ?? null, next_action: nextAction ?? null }) });
  },
  listTickets(): Promise<TicketOut[]> { return request<TicketOut[]>("/support-tickets"); },
  createTicket(subject: string, description: string, caseId?: string, priority = "normal"): Promise<TicketOut> {
    return request<TicketOut>("/support-tickets", { method: "POST", body: JSON.stringify({ subject, description, case_id: caseId ?? null, priority }) });
  },
  /** Whether private document storage is configured on the server. */
  storageStatus(): Promise<{ configured: boolean; bucket: string | null }> {
    return request<{ configured: boolean; bucket: string | null }>("/documents/storage-status");
  },
  listDocuments(caseId?: string): Promise<DocumentOut[]> {
    return request<DocumentOut[]>(caseId ? `/documents?case_id=${caseId}` : "/documents");
  },
  async uploadDocument(caseId: string, category: string, file: File, changeNote?: string): Promise<DocumentOut> {
    // Staged upload (borrow #1): create a session with the declared
    // size / SHA-256 / MIME, upload the bytes, then ask the server to
    // verify the bytes actually in storage before it creates the
    // document record. No metadata exists before verification passes.
    if (!isLiveBackend) throw new Error("Live backend not configured.");
    const token = typeof window !== "undefined" ? readToken(ACCESS_KEY) : null;
    const auth: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};
    const buf = await file.arrayBuffer();
    const hashBuf = await crypto.subtle.digest("SHA-256", buf);
    const sha256 = [...new Uint8Array(hashBuf)].map((b) => b.toString(16).padStart(2, "0")).join("");
    const session = await request<UploadSessionOut>("/documents/upload-sessions", {
      method: "POST",
      body: JSON.stringify({ case_id: caseId, category, file_name: file.name, declared_size_bytes: file.size, declared_sha256: sha256, declared_mime_type: file.type }),
    });
    const form = new FormData();
    form.append("file", file);
    const up = await fetch(`${API_BASE}/documents/upload-sessions/${session.id}/upload`, {
      method: "POST", headers: auth, body: form,
    });
    if (!up.ok) {
      const body = await up.json().catch(() => ({ detail: up.statusText }));
      throw new Error(typeof body.detail === "string" ? body.detail : `Upload failed (${up.status})`);
    }
    const verifyUrl = `${API_BASE}/documents/upload-sessions/${session.id}/verify${changeNote ? `?change_note=${encodeURIComponent(changeNote)}` : ""}`;
    const res = await fetch(verifyUrl, {
      method: "POST", headers: auth,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({ detail: res.statusText }));
      const detail = body.detail;
      if (detail && typeof detail === "object" && Array.isArray(detail.errors)) {
        throw new Error(`${detail.message ?? "Verification failed"}: ${detail.errors.join("; ")}`);
      }
      throw new Error(typeof detail === "string" ? detail : `Verification failed (${res.status})`);
    }
    return res.json() as Promise<DocumentOut>;
  },
  getCaseCapabilities(caseId: string): Promise<CaseCapabilities> {
    return request<CaseCapabilities>(`/research-cases/${caseId}/capabilities`);
  },
  getBasrDecisionCapabilities(decisionId: string): Promise<BasrDecisionCapabilities> {
    return request<BasrDecisionCapabilities>(`/basr/decisions/${decisionId}/capabilities`);
  },
  async downloadDocument(id: string): Promise<{ download_url: string; expires_in_seconds: number; file_name: string }> {
    return request<{ download_url: string; expires_in_seconds: number; file_name: string }>(`/documents/${id}/download`);
  },
  runCompliance(caseId: string, text: string, docMeta?: Record<string, unknown>): Promise<ComplianceReport> {
    return request<ComplianceReport>("/compliance/run", { method: "POST", body: JSON.stringify({ case_id: caseId, text, doc_meta: docMeta ?? null }) });
  },
  verifyCompliance(caseId: string): Promise<{ recorded: boolean; case_ref: string }> {
    return request("/compliance/verify", { method: "POST", body: JSON.stringify({ case_id: caseId }) });
  },
  analyzeIntegrity(caseId: string, bodyText: string, referenceText: string) {
    return request("/integrity/analyze", { method: "POST", body: JSON.stringify({ case_id: caseId, body_text: bodyText, reference_text: referenceText }) });
  },
  analyticsOverview(): Promise<{ tenant_id: string; total_cases: number; total_scholars: number; cases_by_status: Record<string, number>; note: string }> { return request("/analytics/overview"); },
  getStageHistory(caseId: string): Promise<{ id: string; action: string; from_stage_order: number | null; to_stage_order: number | null; reason: string | null; actor_email: string | null; created_at: string | null }[]> {
    return request(`/research-cases/${caseId}/stage-history`);
  },
  listAuditLogs(page = 1, pageSize = 100): Promise<{ id: string; actor_email: string; action: string; resource_type: string; resource_id: string; details: string; created_at: string }[]> {
    return request(`/audit/logs?page=${page}&page_size=${pageSize}`);
  },

  // --- examiner / viva / submissions (wired live 12 Dec 2026) ---
  listExaminerDirectory(): Promise<ExaminerDirectoryEntry[]> { return request<ExaminerDirectoryEntry[]>("/examiners/directory"); },
  listExaminerAssignments(caseId?: string): Promise<ExaminerAssignment[]> {
    return request<ExaminerAssignment[]>(caseId ? `/examiners/assignments?case_id=${caseId}` : "/examiners/assignments");
  },
  assignExaminer(caseId: string, examinerUserId: string, dueDate?: string): Promise<ExaminerAssignment> {
    return request<ExaminerAssignment>(`/examiners/assignments?case_id=${caseId}`, {
      method: "POST", body: JSON.stringify({ examiner_user_id: examinerUserId, evaluation_due_date: dueDate || null }),
    });
  },
  unassignExaminer(assignmentId: string, reason: string): Promise<ExaminerAssignment> {
    return request<ExaminerAssignment>(`/examiners/assignments/${assignmentId}/unassign`, {
      method: "POST", body: JSON.stringify({ reason }),
    });
  },
  submitEvaluation(assignmentId: string, recommendation: string, comments: string, final: boolean): Promise<EvaluationOut> {
    return request<EvaluationOut>(`/examiners/assignments/${assignmentId}/evaluation`, {
      method: "POST", body: JSON.stringify({ recommendation, comments: comments || null, final }),
    });
  },
  listEvaluations(caseId?: string): Promise<EvaluationOut[]> {
    return request<EvaluationOut[]>(caseId ? `/examiners/evaluations?case_id=${caseId}` : "/examiners/evaluations");
  },
  releaseEvaluation(evaluationId: string): Promise<EvaluationOut> {
    return request<EvaluationOut>(`/examiners/evaluations/${evaluationId}/release`, { method: "POST" });
  },
  reopenEvaluation(evaluationId: string, reason: string): Promise<EvaluationOut> {
    return request<EvaluationOut>(`/examiners/evaluations/${evaluationId}/reopen`, {
      method: "POST", body: JSON.stringify({ reason }),
    });
  },
  listVivas(caseId?: string): Promise<VivaSchedule[]> {
    return request<VivaSchedule[]>(caseId ? `/viva/schedules?case_id=${caseId}` : "/viva/schedules");
  },
  scheduleViva(body: { case_id: string; scheduled_at: string; venue?: string | null; mode: string; panel_user_ids: string[]; panel_names: string[] }): Promise<VivaSchedule> {
    return request<VivaSchedule>("/viva/schedules", { method: "POST", body: JSON.stringify(body) });
  },
  rescheduleViva(vivaId: string, scheduledAt: string, reason: string, venue?: string): Promise<VivaSchedule> {
    return request<VivaSchedule>(`/viva/schedules/${vivaId}/reschedule`, {
      method: "POST", body: JSON.stringify({ scheduled_at: scheduledAt, venue: venue || null, reason }),
    });
  },
  cancelViva(vivaId: string, reason: string): Promise<VivaSchedule> {
    return request<VivaSchedule>(`/viva/schedules/${vivaId}/cancel`, {
      method: "POST", body: JSON.stringify({ reason }),
    });
  },
  recordVivaResult(vivaId: string, outcome: string, remarks: string, corrections: string): Promise<VivaResult> {
    return request<VivaResult>(`/viva/schedules/${vivaId}/result`, {
      method: "POST",
      body: JSON.stringify({ outcome, remarks: remarks || null, corrections_required: corrections || null }),
    });
  },
  verifyVivaSeal(resultId: string): Promise<SealVerify> {
    return request<SealVerify>(`/viva/results/${resultId}/verify-seal`);
  },
  verifyBasrSeal(decisionId: string): Promise<SealVerify> {
    return request<SealVerify>(`/basr/decisions/${decisionId}/verify-seal`);
  },
  listSubmissions(caseId?: string): Promise<SubmissionOut[]> {
    return request<SubmissionOut[]>(caseId ? `/submissions?case_id=${caseId}` : "/submissions");
  },
  createSubmission(caseId: string, kind: string, documentId: string): Promise<SubmissionOut> {
    return request<SubmissionOut>("/submissions", {
      method: "POST", body: JSON.stringify({ case_id: caseId, kind, document_id: documentId }),
    });
  },
  reviewSubmission(submissionId: string, decision: "accept" | "return", comment: string): Promise<SubmissionOut> {
    return request<SubmissionOut>(`/submissions/${submissionId}/review`, {
      method: "POST", body: JSON.stringify({ decision, comment: comment || null }),
    });
  },
  // --- sweep wiring: tickets / progress / integrity / admin / MFA ---
  updateTicketStatus(ticketId: string, status: string): Promise<TicketOut> {
    return request<TicketOut>(`/support-tickets/${ticketId}`, {
      method: "PATCH", body: JSON.stringify({ status }),
    });
  },
  reviewProgressReport(reportId: string, feedback: string, status: string): Promise<ProgressReportOut> {
    return request<ProgressReportOut>(`/progress-reports/${reportId}`, {
      method: "PATCH", body: JSON.stringify({ supervisor_feedback: feedback || null, status }),
    });
  },
  recordSimilarityReport(caseId: string, provider: string, percent: number, reportDate: string) {
    return request("/integrity/similarity-reports", {
      method: "POST",
      body: JSON.stringify({ case_id: caseId, provider, similarity_percent: percent, report_date: reportDate }),
    });
  },
  listOutbox(): Promise<OutboxMessage[]> { return request<OutboxMessage[]>("/admin/outbox"); },
  drainOutbox(limit = 20): Promise<Record<string, unknown>> {
    return request<Record<string, unknown>>(`/admin/outbox/drain?limit=${limit}`, { method: "POST" });
  },
  retryOutbox(messageId: string): Promise<OutboxMessage> {
    return request<OutboxMessage>(`/admin/outbox/${messageId}/retry`, { method: "POST" });
  },
  createUser(body: { email: string; full_name: string; password: string; roles: string[]; tenant_id: string }): Promise<AdminUser> {
    return request<AdminUser>("/admin/users", { method: "POST", body: JSON.stringify(body) });
  },
  mfaSetup(currentPassword: string): Promise<{ secret: string; otpauth_url: string; recovery_codes: string[] }> {
    return request("/auth/mfa/setup", { method: "POST", body: JSON.stringify({ password: currentPassword }) });
  },
  mfaVerifySetup(totpCode: string): Promise<{ detail: string }> {
    return request("/auth/mfa/verify-setup", { method: "POST", body: JSON.stringify({ totp_code: totpCode }) });
  },
  mfaDisable(currentPassword: string, totpCode: string): Promise<{ detail: string }> {
    return request("/auth/mfa/disable", { method: "POST", body: JSON.stringify({ password: currentPassword, totp_code: totpCode }) });
  },

  listTicketReplies(ticketId: string): Promise<{ id: string; author_name: string | null; body: string; created_at: string | null }[]> {
    return request(`/support-tickets/${ticketId}/replies`);
  },
  addTicketReply(ticketId: string, body: string): Promise<{ id: string; author_name: string | null; body: string; created_at: string | null }> {
    return request(`/support-tickets/${ticketId}/replies`, { method: "POST", body: JSON.stringify({ body }) });
  },
  listPolicies(): Promise<{ id: string; title: string; ref_no: string | null; issued_date: string | null; is_approved: boolean; approved_by: string | null; version: number }[]> {
    return request("/admin/policies");
  },
  createPolicy(title: string, refNo: string): Promise<{ id: string; title: string; is_approved: boolean; version: number }> {
    return request("/admin/policies", { method: "POST", body: JSON.stringify({ title, ref_no: refNo || null }) });
  },
  updatePolicy(policyId: string, body: { is_approved?: boolean; bump_version?: boolean }): Promise<{ id: string; is_approved: boolean; version: number }> {
    return request(`/admin/policies/${policyId}`, { method: "PATCH", body: JSON.stringify(body) });
  },
  listBasrMeetings(): Promise<{ id: string; meeting_ref: string; meeting_date: string; venue: string | null; chairperson: string | null; status: string; agenda: { id: string; case_id: string; case_ref: string | null; case_title: string | null; agenda_no: number; item_type: string; status: string }[] }[]> {
    return request("/basr/meetings/full");
  },
  createBasrMeeting(meetingDate: string, venue: string, chairperson: string) {
    return request("/basr/meetings", { method: "POST", body: JSON.stringify({ meeting_date: meetingDate, venue: venue || null, chairperson: chairperson || null }) });
  },
  addBasrAgenda(meetingId: string, caseId: string, itemType: string) {
    return request(`/basr/meetings/${meetingId}/agenda`, { method: "POST", body: JSON.stringify({ case_id: caseId, item_type: itemType }) });
  },
  setBasrMeetingStatus(meetingId: string, status: string) {
    return request(`/basr/meetings/${meetingId}?status=${encodeURIComponent(status)}`, { method: "PATCH" });
  },
  listSimilarityReports(): Promise<{ id: string; case_ref: string | null; provider: string; similarity_percent: number; report_date: string | null; reviewing_officer: string | null; review_decision: string; created_at: string | null }[]> {
    return request("/integrity/similarity-reports");
  },
  reviewSimilarityReport(id: string, decision: string) {
    return request(`/integrity/similarity-reports/${id}`, { method: "PATCH", body: JSON.stringify({ review_decision: decision }) });
  },
  getEscalation(): Promise<Record<string, number>> { return request("/admin/escalation"); },
  updateEscalation(body: Record<string, number>): Promise<Record<string, number>> {
    return request("/admin/escalation", { method: "PATCH", body: JSON.stringify(body) });
  },
  listComplianceRules(): Promise<{ rule_id: string; description: string; version: number; source_ref: string; is_active: boolean; is_approved: boolean }[]> {
    return request("/compliance/rules");
  },
  toggleComplianceRule(ruleId: string, isActive: boolean): Promise<{ rule_id: string; is_active: boolean }> {
    return request(`/compliance/rules/${ruleId}`, { method: "PATCH", body: JSON.stringify({ is_active: isActive }) });
  },
  async health(): Promise<{ ok: boolean; status: number }> {
    if (!isLiveBackend) return { ok: false, status: 0 };
    try { const r = await fetch(`${API_BASE.replace(/\/api\/v1$/, "")}/health`); return { ok: r.ok, status: r.status }; }
    catch { return { ok: false, status: 0 }; }
  },
};

export const API_ENDPOINT_GROUPS: { group: string; method: string; path: string; description: string }[] = [
  { group: "auth", method: "POST", path: "/api/v1/auth/login", description: "Login with email + password, returns a JWT bearer token. Unverified self-signup accounts get 403 email_not_verified." },
  { group: "auth", method: "POST", path: "/api/v1/auth/register", description: "Self-signup (student role only); emails a 6-digit verification code. Account cannot log in until verified." },
  { group: "auth", method: "POST", path: "/api/v1/auth/verify-email", description: "Confirm the emailed 6-digit verification code (15-min expiry, max 5 tries)." },
  { group: "auth", method: "POST", path: "/api/v1/auth/resend-verification", description: "Re-issue a verification code by email (60s cooldown, no account enumeration)." },
  { group: "auth", method: "POST", path: "/api/v1/auth/forgot-password", description: "Request a 6-digit password-reset code by email (60s cooldown, no account enumeration)." },
  { group: "auth", method: "POST", path: "/api/v1/auth/reset-password", description: "Set a new password with the emailed reset code (15-min expiry, max 5 tries; all sessions revoked)." },
  { group: "auth", method: "GET", path: "/api/v1/auth/me", description: "Current user profile and roles." },
  { group: "research-cases", method: "GET", path: "/api/v1/research-cases", description: "List research cases (paginated, role- and tenant-scoped)." },
  { group: "research-cases", method: "GET", path: "/api/v1/research-cases/{case_id}/capabilities", description: "Per-record capabilities: allowedActions + blockedActions with reasons for this case and caller." },
  { group: "basr", method: "GET", path: "/api/v1/basr/decisions/{decision_id}", description: "One BASR decision, with its capability response embedded." },
  { group: "basr", method: "GET", path: "/api/v1/basr/decisions/{decision_id}/capabilities", description: "Per-record capabilities for one BASR decision." },
  { group: "documents", method: "GET", path: "/api/v1/documents/storage-status", description: "Whether private document storage is configured on the server (boolean + bucket name only, never credentials)." },
  { group: "documents", method: "POST", path: "/api/v1/documents/upload-sessions", description: "Staged upload step 1: create an upload session with declared size / SHA-256 / MIME (no document record yet)." },
  { group: "documents", method: "POST", path: "/api/v1/documents/upload-sessions/{id}/upload", description: "Staged upload step 2: upload the bytes into the session's storage key." },
  { group: "documents", method: "POST", path: "/api/v1/documents/upload-sessions/{id}/verify", description: "Staged upload step 3: server re-reads the stored bytes and verifies size / checksum / type / ZIP safety before creating the document record." },
  { group: "notifications", method: "POST", path: "/api/v1/notifications/send-email", description: "Enqueue an email in the transactional outbox (deduped); delivery happens in the drain worker, never here." },
  { group: "admin", method: "GET", path: "/api/v1/admin/outbox", description: "List transactional outbox messages (admin only)." },
  { group: "admin", method: "POST", path: "/api/v1/admin/outbox/drain", description: "Drain the outbox: deliver due messages via Resend (admin only; refuses while email is not live)." },
  { group: "admin", method: "POST", path: "/api/v1/admin/outbox/{id}/retry", description: "Re-queue a failed or dead-lettered outbox message (admin only)." },
  { group: "admin", method: "POST", path: "/api/v1/admin/upload-sessions/cleanup", description: "Expire stale staged-upload sessions (admin only)." },
  { group: "intake", method: "GET", path: "/api/v1/intake/me", description: "Your intake status: profile completeness with missing fields named, research record, active case. Syncs records from a complete profile." },
  { group: "intake", method: "GET", path: "/api/v1/students", description: "Live student records (role-scoped: admin/coordinator tenant-wide, HoD own department, Dean own faculty, supervisor own supervisees, student only self)." },
  { group: "intake", method: "GET", path: "/api/v1/supervisors", description: "Supervisor + co-supervisor directory for assignment (authenticated, own tenant)." },
  { group: "research-cases", method: "POST", path: "/api/v1/research-cases", description: "Start a research case at stage 1. Students create their own case from a complete profile; coordinator/admin create for any student record and may assign supervisors. One active case per student." },
  { group: "research-cases", method: "POST", path: "/api/v1/research-cases/{case_id}/assign-supervisor", description: "Assign/change supervisor and co-supervisor (coordinator/HoD/Dean/admin; HoD department-scoped, Dean faculty-scoped). Audit-logged, parties notified in-app." },
  { group: "workflows", method: "GET", path: "/api/v1/workflows/default/stages", description: "The 28 default workflow stages." },
  { group: "workflows", method: "POST", path: "/api/v1/workflows/validate-transition", description: "Validate a stage transition (current stage, target stage, role)." },
  { group: "workflows", method: "GET", path: "/api/v1/workflows/cases/{case_ref}/timeline", description: "Stage timeline for a case." },
  { group: "compliance", method: "GET", path: "/api/v1/compliance/rules", description: "List configurable compliance rules (BASR-01..10)." },
  { group: "compliance", method: "POST", path: "/api/v1/compliance/run", description: "Run the compliance check on pasted text + optional document metadata." },
  { group: "integrity", method: "POST", path: "/api/v1/integrity/analyze", description: "Parse bibliography, flag duplicates / missing fields / uncited entries." },
  { group: "integrity", method: "POST", path: "/api/v1/integrity/similarity-reports", description: "Record an uploaded similarity report (provider, %, reviewer, decision)." },
  { group: "basr", method: "GET", path: "/api/v1/basr/queue", description: "BASR decision queue with days-pending." },
  { group: "basr", method: "POST", path: "/api/v1/basr/decisions", description: "Record a human BASR decision (no auto-approve path). Reference generated server-side; case moves per outcome." },
  { group: "basr", method: "GET", path: "/api/v1/basr/decisions", description: "BASR decisions on record (role- and case-scoped)." },
  { group: "research-cases", method: "POST", path: "/api/v1/research-cases/{case_id}/transition", description: "Advance one stage or return with a reason. Owner role + relationship + required documents enforced; BASR gate needs a recorded decision." },
  { group: "research-cases", method: "GET", path: "/api/v1/research-cases/{case_id}/comments", description: "Case comments (case-access scoped)." },
  { group: "research-cases", method: "POST", path: "/api/v1/research-cases/{case_id}/comments", description: "Add a case comment; author from JWT, audit-logged." },
  { group: "notifications", method: "POST", path: "/api/v1/notifications/{id}/read", description: "Mark one of your notifications read (persisted)." },
  { group: "notifications", method: "POST", path: "/api/v1/notifications/read-all", description: "Mark all your notifications read." },
  { group: "basr", method: "GET", path: "/api/v1/basr/meetings", description: "List BASR meetings." },
  { group: "examiners", method: "POST", path: "/api/v1/examiners/nominations", description: "Nominate an external examiner." },
  { group: "examiners", method: "GET", path: "/api/v1/examiners/nominations", description: "List examiner nominations." },
  { group: "viva", method: "POST", path: "/api/v1/viva/schedules", description: "Schedule a viva voce." },
  { group: "viva", method: "GET", path: "/api/v1/viva/schedules", description: "List viva schedules." },
  { group: "notifications", method: "GET", path: "/api/v1/notifications", description: "List stored in-app notifications (tenant-scoped; students see their own)." },
  { group: "notifications", method: "GET", path: "/api/v1/notifications/events", description: "List notification events." },
  { group: "documents", method: "POST", path: "/api/v1/documents/upload", description: "Upload a PDF/DOCX (max 25 MB, content-verified) to private Supabase Storage; returns version info." },
  { group: "documents", method: "GET", path: "/api/v1/documents", description: "List documents (tenant-scoped; students see their own cases')." },
  { group: "documents", method: "GET", path: "/api/v1/documents/{id}/download", description: "Short-lived signed download URL for a document." },
  { group: "progress", method: "GET", path: "/api/v1/progress-reports", description: "List progress reports (tenant- and role-scoped)." },
  { group: "progress", method: "POST", path: "/api/v1/progress-reports", description: "Submit a progress report for a case." },
  { group: "meetings", method: "GET", path: "/api/v1/supervision-meetings", description: "List supervision meetings (tenant- and role-scoped)." },
  { group: "meetings", method: "POST", path: "/api/v1/supervision-meetings", description: "Record a supervision meeting." },
  { group: "tickets", method: "GET", path: "/api/v1/support-tickets", description: "List support tickets (tenant-scoped; students see their own)." },
  { group: "tickets", method: "POST", path: "/api/v1/support-tickets", description: "Open a support ticket." },
  { group: "notifications", method: "POST", path: "/api/v1/notifications/send-in-app", description: "Send an in-app notification." },
  { group: "notifications", method: "POST", path: "/api/v1/notifications/send-whatsapp", description: "Send a WhatsApp notification — WhatsApp is not configured yet; nothing is sent." },
  { group: "notifications", method: "POST", path: "/api/v1/notifications/whatsapp/webhook-verify", description: "Verify the WhatsApp webhook (Meta verification)." },
  { group: "analytics", method: "GET", path: "/api/v1/analytics/overview", description: "Pipeline overview metrics." },
  { group: "audit", method: "GET", path: "/api/v1/audit/logs", description: "List audit log entries." },
  { group: "admin", method: "POST", path: "/api/v1/admin/users", description: "Create a user (admin-created accounts are verified immediately)." },
  { group: "admin", method: "GET", path: "/api/v1/admin/users", description: "List tenant users with roles and verified/active status (admin only)." },
  { group: "admin", method: "PATCH", path: "/api/v1/admin/users/{user_id}/roles", description: "Replace a user's role set (admin only; cannot remove own University Admin role)." },
  { group: "admin", method: "PATCH", path: "/api/v1/admin/users/{user_id}", description: "Disable / re-enable an account (admin only; cannot disable self)." },
  { group: "admin", method: "GET", path: "/api/v1/admin/roles", description: "List roles." },
  { group: "examiners", method: "GET", path: "/api/v1/examiners/directory", description: "External examiner directory (role holders with profile status)." },
  { group: "examiners", method: "POST", path: "/api/v1/examiners/assignments", description: "Assign an external examiner to a case at stages 17–23 (coordinator/HoD/Dean/BASR/admin). Audit-logged, parties notified." },
  { group: "examiners", method: "POST", path: "/api/v1/examiners/assignments/{id}/evaluation", description: "Examiner saves a draft or submits a final evaluation (locked once final)." },
  { group: "examiners", method: "POST", path: "/api/v1/examiners/evaluations/{id}/release", description: "Release an evaluation outcome to the student (identity never shown)." },
  { group: "viva", method: "POST", path: "/api/v1/viva/schedules/{id}/result", description: "Record a human viva result; moves the case and seals the record (tamper-evidence)." },
  { group: "submissions", method: "POST", path: "/api/v1/submissions", description: "Submit an uploaded document as a new version for review." },
  { group: "submissions", method: "POST", path: "/api/v1/submissions/{id}/review", description: "Accept or return a submission with remarks (supervisor/coordinator)." },
  { group: "basr", method: "GET", path: "/api/v1/basr/decisions/{id}/verify-seal", description: "Verify the HMAC seal on a BASR decision (staff; tamper-evidence, not a legal signature)." },
  { group: "basr", method: "POST", path: "/api/v1/basr/meetings", description: "Schedule a BASR meeting and build its agenda." },
  { group: "tickets", method: "POST", path: "/api/v1/support-tickets/{id}/replies", description: "Reply on a support ticket; the other party is notified in-app." },
  { group: "compliance", method: "PATCH", path: "/api/v1/compliance/rules/{rule_id}", description: "Activate/deactivate a BASR compliance rule (admin; saved and audit-logged)." },
  { group: "admin", method: "GET", path: "/api/v1/admin/policies", description: "Policy documents with approval state and version." },
  { group: "admin", method: "PATCH", path: "/api/v1/admin/escalation", description: "Escalation SLA thresholds in days (admin; saved and audit-logged)." },
  { group: "admin", method: "GET", path: "/api/v1/admin/integrations", description: "List integration settings (WhatsApp / Email / Turnitin / DOI)." },
];
