// GU ThesisTrack — client store. Live mode: data comes from the API and
// is kept in memory only (never persisted, never mixed with demo data).
// Demo mode (explicit NEXT_PUBLIC_DEMO_MODE=1, no live backend): the
// fictional seed is dynamically imported and persisted locally.
"use client";
import React, { createContext, useContext, useEffect, useMemo, useRef, useState } from "react";
import { pushToast } from "./toast";
import { playNotificationChime } from "./notification-sound";
import { api as apiClient, isLiveBackend, isDemoMode, decodeJwtPayload, hasStoredSession, MfaRequiredError, EmailNotVerifiedError, ROLE_LABELS, type TokenResponse, type UserMe } from "./api-client";
import { STAGES, COMPLIANCE_RULES, type ResearchCase, type RoleId, type WorkflowStage, type ComplianceRule } from "./catalog";
export interface DemoAccount { username: string; role: RoleId; roleLabel: string; name: string; email: string; studentId?: string; supervisorId?: string }

export const STORE_KEY = "gu-thesistrack-v1";

export interface SessionUser { username: string; role: RoleId; roles?: string[]; tenantId?: string; roleLabel: string; name: string; email: string; studentId?: string; supervisorId?: string;
  /** Profile picture data URL from /auth/me. undefined = not fetched yet
   *  (e.g. after a page reload — it is never persisted to localStorage);
   *  null = fetched, user has no picture (initials fallback shows). */
  avatarUrl?: string | null;
  /** Teacher/staff designation (ohda) from the profile, if set. */
  designation?: string; }
export interface AppDocument { id: string; caseId: string; caseRef: string; name: string; category: string; fileType: string; sizeKb: number; version: number; status: "pending_review" | "approved" | "revision_requested"; uploadedBy: string; uploadedAt: string; }
export interface Submission { id: string; caseId: string; caseRef: string; kind: "synopsis" | "thesis_draft" | "final_thesis"; title: string; submittedBy: string; submittedAt: string; status: "submitted" | "under_review" | "approved" | "revision_requested"; reviewer?: string; reviewNote?: string; reviewedAt?: string; documentVersion?: number; }
export interface ProgressReport { id: string; caseId: string; caseRef: string; period: string; literature: number; methodology: number; data: number; analysis: number; writing: number; supervisorFeedback?: string; meetingDate?: string; createdBy: string; createdAt: string; content?: string; }
export interface MeetingRecord { id: string; caseId: string; caseRef: string; date: string; notes: string; recordedBy: string; }
export interface Viva { id: string; caseId: string; caseRef: string; date: string; time: string; venue: string; committee: string; outcome?: string; corrections?: string; recordedBy?: string; }
export interface BasrDecision { id: string; caseId: string; caseRef: string; meetingRef: string; decision: string; approvalRef: string; decisionMaker: string; remarks: string; conditions?: string; date: string; sealConfigured?: boolean; sealed?: boolean; }
export interface AppNotification { id: string; userId: string; caseId: string; caseRef?: string; eventType: string; channel: string; title: string; body: string; status: string; read: boolean; createdAt: string; simulated?: boolean; }
export interface Ticket { id: string; subject: string; category: string; status: "open" | "in_progress" | "resolved"; createdBy: string; createdAt: string; messages: { by: string; text: string; at: string }[]; }
export interface AuditEntry { id: string; at: string; actor: string; role: string; action: string; caseRef?: string; detail: string; }
export interface ExaminerEvaluation { id: string; caseId: string; caseRef: string; examiner: string; recommendation: string; originality: number; methodology: number; presentation: number; comments: string; submittedAt: string; }
export interface SimilarityReport { id: string; caseId: string; caseRef: string; provider: string; percent: number; date: string; officer: string; decision: string; uploadedAt: string; }
export interface CaseComment { id: string; caseId: string; by: string; text: string; at: string; }

export interface EscalationSettings { supervisorReviewDays: number; basrQueueDays: number; vivaSchedulingDays: number; deadlineWarningDays: number; }

export interface StoreState {
  user: SessionUser | null;
  tenantId: string;
  /** True when signed in against the real API (NEXT_PUBLIC_API_URL set).
   *  Demo-only features (role/tenant switchers, demo login) are disabled. */
  live: boolean;
  /** True once the user explicitly chose "Load demo data" (demo mode only). */
  demoLoaded: boolean;
  /** Case refs from the real GET /basr/queue endpoint (live mode only). */
  liveBasrQueueRefs: string[];
  /** Demo-mode examiner assignment case ids (empty in live mode). */
  examinerCaseIds: string[];
  cases: ResearchCase[];
  stages: WorkflowStage[];
  rules: ComplianceRule[];
  documents: AppDocument[];
  submissions: Submission[];
  progressReports: ProgressReport[];
  meetings: MeetingRecord[];
  vivas: Viva[];
  basrDecisions: BasrDecision[];
  notifications: AppNotification[];
  tickets: Ticket[];
  audit: AuditEntry[];
  evaluations: ExaminerEvaluation[];
  similarityReports: SimilarityReport[];
  comments: CaseComment[];
  escalation: EscalationSettings;
  basrCounter: number;
  deniedAttempts: number;
  syncing: boolean;
  liveSubmissions: import("./api-client").SubmissionOut[];
  liveVivas: import("./api-client").VivaSchedule[];
  liveEvaluations: import("./api-client").EvaluationOut[];
}

function initialState(): StoreState {
  // Always starts EMPTY: no cases, no notifications, no tickets.
  // Live data is synced from the API; fictional demo data loads only via
  // explicit demo mode. Stages/rules are configuration from the catalogue.
  return {
    user: null, tenantId: "gu-tenant-001", live: false, demoLoaded: false,
    liveBasrQueueRefs: [], examinerCaseIds: [],
    cases: [], stages: STAGES, rules: COMPLIANCE_RULES,
    documents: [], submissions: [], progressReports: [], meetings: [], vivas: [],
    basrDecisions: [], notifications: [], tickets: [], audit: [],
    evaluations: [], similarityReports: [], comments: [],
    escalation: { supervisorReviewDays: 14, basrQueueDays: 21, vivaSchedulingDays: 21, deadlineWarningDays: 3 },
    basrCounter: 1, deniedAttempts: 0, syncing: false,
    liveSubmissions: [], liveVivas: [], liveEvaluations: [],
  };
}

export function visibleCases(state: StoreState): ResearchCase[] {
  // Live mode: the backend already scopes by tenant + role, so no
  // client-side tenant-prefix filtering (live tenant ids are UUIDs, and
  // live case refs must not be filtered by demo prefixes).
  const tenantCases = state.live ? state.cases : state.cases.filter((c) =>
    state.tenantId === "gu-tenant-001" ? c.caseRef.startsWith("TT-GU-") : c.caseRef.startsWith("TT-DU-"));
  const u = state.user;
  if (!u) return [];
  if (u.role === "student" && u.studentId) return tenantCases.filter((c) => c.studentId === u.studentId);
  if (u.role === "supervisor" && u.supervisorId) return tenantCases.filter((c) => c.supervisorId === u.supervisorId);
  if (u.role === "external_examiner" && !state.live) {
    return tenantCases.filter((c) => state.examinerCaseIds.includes(c.id));
  }
  return tenantCases;
}

export function stageOf(state: StoreState, id: string): WorkflowStage | undefined {
  return state.stages.find((s) => s.id === id);
}

export function can(state: StoreState, action: string): boolean {
  const roles = state.user?.roles?.length ? state.user.roles : (state.user?.role ? [state.user.role] : []);
  if (!roles.length) return false;
  if (roles.includes("super_admin") || roles.includes("university_admin")) return true;
  const perms: Record<string, RoleId[]> = {
    basr_decide: ["basr_director"],
    supervisor_review: ["supervisor", "co_supervisor"],
    schedule_viva: ["coordinator", "coe_staff", "basr_director"],
    examiner_evaluate: ["external_examiner"],
    admin_settings: ["super_admin", "university_admin"],
    submit_case: ["student"],
    manage_rules: ["super_admin", "university_admin", "basr_director"],
  };
  return (perms[action] ?? []).some((r) => roles.includes(r));
}

interface StoreApi extends StoreState {
  /** False until the persisted session has been restored on first load.
   *  Route guards must wait for this before redirecting to /login,
   *  otherwise every refresh bounces through the login page. */
  hydrated: boolean;
  login: (username: string, password: string, accounts?: DemoAccount[]) => { ok: boolean; error?: string };
  /** Real JWT login against the API (live mode only). */
  loginLive: (email: string, password: string) => Promise<{ ok: boolean; error?: string; mfaRequired?: boolean; mfaToken?: string; emailNotVerified?: boolean }>;
  /** Complete an MFA-challenged live login with the 6-digit TOTP code. */
  verifyMfaLive: (mfaToken: string, totpCode: string, email: string) => Promise<{ ok: boolean; error?: string }>;
  /** Pull cases/notifications/progress/meetings/tickets/documents from the API. */
  syncLiveData: () => Promise<void>;
  /** Lightweight notifications-only refresh (polled while the app is
   *  open so a new notification chimes without a manual refresh). */
  pollNotifications: () => Promise<void>;
  /** Refresh top-bar identity (name, avatar, designation) from /auth/me.
   *  Pass the payload returned by a profile save to update instantly. */
  refreshIdentity: (me?: UserMe) => Promise<void>;
  /** Rotate the refresh token so a role granted since login (roles live
   *  in the JWT) takes effect without logout/login, then reload identity
   *  + roles from /auth/me. Throttled; pass force after editing own roles. */
  refreshSession: (force?: boolean) => Promise<void>;
  /** Upload a real file to the API (live mode only). Returns the server verdict. */
  uploadDocumentLive: (file: File, caseId: string, category: string) => Promise<{ ok: boolean; error?: string }>;
  /** Explicit opt-in (demo mode only): load the fictional seed. Never automatic. */
  loadDemoData: () => Promise<void>;
  logout: () => void;
  switchRole: (username: string, accounts?: DemoAccount[]) => void;
  switchTenant: (tenantId: string) => void;
  resetDemo: () => void;
  logAudit: (action: string, detail: string, caseRef?: string) => void;
  deny: (action: string, detail: string, caseRef?: string) => void;
  addNotification: (n: Omit<AppNotification, "id" | "read" | "createdAt" | "status"> & { status?: string }) => void;
  markNotificationRead: (id: string) => Promise<void>;
  markAllNotificationsRead: () => Promise<void>;
  recordDecision: (caseId: string, decision: string, remarks: string) => BasrDecision | null;
  /** Live BASR decision via the API (server-generated reference). */
  recordDecisionLive: (caseId: string, decision: string, remarks: string, conditions?: string) => Promise<{ ok: boolean; error?: string; decision?: BasrDecision }>;
  /** Live stage advance/return via the API (server-enforced rules). */
  moveCaseStageLive: (caseId: string, action: "advance" | "return", targetOrder?: number, reason?: string) => Promise<{ ok: boolean; error?: string; message?: string }>;
  /** Load persisted comments for one case (live mode). */
  loadCaseComments: (caseId: string) => Promise<void>;
  reviewSubmission: (id: string, status: "approved" | "revision_requested", note: string) => void;
  scheduleViva: (v: Omit<Viva, "id">) => void;
  recordVivaOutcome: (id: string, outcome: string, corrections: string) => void;
  submitDocument: (d: Omit<AppDocument, "id" | "uploadedAt" | "version" | "status">) => void;
  createSubmission: (s: Omit<Submission, "id" | "submittedAt" | "status">) => void;
  addProgress: (p: Omit<ProgressReport, "id" | "createdAt">) => Promise<{ ok: boolean; error?: string }>;
  addMeeting: (m: Omit<MeetingRecord, "id">) => Promise<{ ok: boolean; error?: string }>;
  addTicket: (subject: string, category: string, text: string) => Promise<{ ok: boolean; error?: string }>;
  respondTicket: (id: string, text: string) => void;
  setTicketStatus: (id: string, status: Ticket["status"]) => void;
  addComment: (caseId: string, text: string) => Promise<{ ok: boolean; error?: string }>;
  addEvaluation: (e: Omit<ExaminerEvaluation, "id" | "submittedAt">) => void;
  addSimilarityReport: (r: Omit<SimilarityReport, "id" | "uploadedAt">) => void;
  updateStage: (stageId: string, patch: Partial<WorkflowStage>) => void;
  updateRule: (code: string, patch: Partial<ComplianceRule>) => void;
  updateEscalation: (patch: Partial<EscalationSettings>) => void;
  moveCaseStage: (caseId: string, targetStageId: string) => { ok: boolean; error?: string };
}

const StoreContext = createContext<StoreApi | null>(null);

// Session-refresh throttle (module-level so every store instance shares
// it): token rotation is rate-limited server-side (30/min), and focus /
// navigation events can fire in bursts.
let lastSessionRefreshAt = 0;
let sessionRefreshInFlight: Promise<void> | null = null;

// Notification chime bookkeeping: remember which notification ids the
// signed-in user has already seen this session. The first load after
// login/reload only sets the baseline (no chime for old unread items);
// a later load containing a brand-new unread id plays the chime once.
let notifBaselineUser: string | null = null;
let knownNotifIds = new Set<string>();

function resetNotificationBaseline(): void {
  notifBaselineUser = null;
  knownNotifIds = new Set();
}

function noteNotifications(userEmail: string | undefined, mapped: AppNotification[]): void {
  if (!userEmail) return;
  if (notifBaselineUser !== userEmail) {
    notifBaselineUser = userEmail;
    knownNotifIds = new Set(mapped.map((n) => n.id));
    return;
  }
  const fresh = mapped.filter((n) => !n.read && !knownNotifIds.has(n.id));
  knownNotifIds = new Set(mapped.map((n) => n.id));
  if (fresh.length > 0) playNotificationChime();
}

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<StoreState>(initialState);
  const [hydrated, setHydrated] = useState(false);
  const apiRef = useRef<StoreApi | null>(null);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as StoreState;
        if (isLiveBackend) {
          // Live mode: restore ONLY the session identity (and only with a
          // JWT present). Collections always start empty and are refilled
          // from the API — demo/local rows can never leak into live mode.
          // Audit Round 2: an expired access token with no refresh
          // token must not restore a signed-in-looking shell.
          const hasSession = hasStoredSession();
          if (hasSession && parsed.user) {
            setState({ ...initialState(), user: parsed.user, tenantId: parsed.tenantId, live: true });
            void apiRef.current?.syncLiveData();
          }
        } else if (isDemoMode) {
          setState({ ...initialState(), ...parsed, stages: parsed.stages?.length ? parsed.stages : STAGES, rules: parsed.rules?.length ? parsed.rules : COMPLIANCE_RULES });
        }
      }
    } catch { /* corrupted local state: start fresh */ }
    setHydrated(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    try {
      if (isLiveBackend) {
        // Persist only who is signed in; live records stay in memory.
        // Avatar data URLs can be ~400 KB — never persist them; the
        // Shell refetches identity from /auth/me on mount instead.
        const persistedUser = state.user ? { ...state.user, avatarUrl: undefined } : null;
        localStorage.setItem(STORE_KEY, JSON.stringify({ user: persistedUser, tenantId: state.tenantId, live: state.live }));
      } else if (isDemoMode) {
        localStorage.setItem(STORE_KEY, JSON.stringify(state));
      }
    } catch { /* storage full/blocked */ }
  }, [state, hydrated]);

  const api = useMemo<StoreApi>(() => {
    const now = () => new Date().toISOString();
    const uid = (p: string) => `${p}-${Date.now().toString(36)}-${Math.floor(Math.random() * 1000)}`;
    const pushAudit = (s: StoreState, action: string, detail: string, caseRef?: string): StoreState => ({
      ...s, audit: [{ id: uid("aud"), at: now(), actor: s.user?.name ?? "Anonymous", role: s.user?.role ?? "none", action, caseRef, detail }, ...s.audit],
    });
    /** Shared tail of a successful live login (password-only or after MFA):
     *  builds the session user from the JWT claims + /auth/me and records
     *  the login in the local audit trail. */
    const completeLiveLogin = async (tok: TokenResponse, email: string) => {
      resetNotificationBaseline();
      const claims = decodeJwtPayload(tok.access_token);
      const me = await apiClient.me().catch(() => null);
      const roles = (Array.isArray(claims.roles) ? claims.roles : tok.roles) as string[];
      const role = (roles[0] ?? "student") as RoleId;
      const name = (me?.full_name && me.full_name !== me.email ? me.full_name : null)
        ?? email.split("@")[0].replace(/[._-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
      const user: SessionUser = {
        username: email.trim(), role, roles, tenantId: (claims.tenant_id as string) ?? tok.tenant_id, roleLabel: ROLE_LABELS[role] ?? role.replace(/_/g, " "),
        name, email: email.trim(),
        studentId: typeof claims.student_id === "string" ? claims.student_id : undefined,
        avatarUrl: me?.profile?.avatar_data_url ?? null,
        designation: me?.profile?.designation ?? undefined,
      };
      setState(() => pushAudit({ ...initialState(), user, tenantId: tok.tenant_id, live: true, demoLoaded: false },
        "login", `Live login as ${user.roleLabel} (${email.trim()}). Real JWT auth.`));
    };
    const built: StoreApi = {
      ...state,
      hydrated,
      login: (username, password, accounts) => {
        if (!isDemoMode) return { ok: false, error: "Sign in with your university email and password." };
        const acc = (accounts ?? []).find((a) => a.username === username.trim().toLowerCase());
        if (!acc) return { ok: false, error: "Unknown demo account. Pick one from the list on the login page." };
        if (password !== "demo123") return { ok: false, error: "Wrong demo password. All demo accounts use demo123." };
        const user: SessionUser = { username: acc.username, role: acc.role, roleLabel: acc.roleLabel, name: acc.name, email: acc.email, studentId: acc.studentId, supervisorId: acc.supervisorId };
        setState((s) => pushAudit({ ...s, user }, "login", `Demo login as ${acc.roleLabel} (${acc.username}). DEMO AUTH — not real authentication.`));
        return { ok: true };
      },
      loginLive: async (email, password) => {
        if (!isLiveBackend) return { ok: false, error: "Live backend not configured — set NEXT_PUBLIC_API_URL." };
        try {
          const tok = await apiClient.login(email.trim(), password);
          await completeLiveLogin(tok, email.trim());
          return { ok: true };
        } catch (e) {
          if (e instanceof MfaRequiredError) return { ok: false, mfaRequired: true, mfaToken: e.mfaToken };
          if (e instanceof EmailNotVerifiedError) return { ok: false, emailNotVerified: true, error: e.message };
          return { ok: false, error: e instanceof Error ? e.message : "Login failed." };
        }
      },
      verifyMfaLive: async (mfaToken, totpCode, email) => {
        if (!isLiveBackend) return { ok: false, error: "Live backend not configured — set NEXT_PUBLIC_API_URL." };
        try {
          const tok = await apiClient.verifyMfa(mfaToken, totpCode);
          await completeLiveLogin(tok, email.trim());
          return { ok: true };
        } catch (e) {
          return { ok: false, error: e instanceof Error ? e.message : "Two-factor verification failed." };
        }
      },
      refreshIdentity: async (me) => {
        if (!isLiveBackend) return;
        try {
          const data = me ?? await apiClient.me();
          setState((s) => {
            if (!s.user) return s;
            // Keep the current primary role if still held (stable menus);
            // roles themselves always come from the server payload.
            const roles = data.roles?.length ? data.roles : (s.user.roles ?? [s.user.role]);
            const role = (roles.includes(s.user.role) ? s.user.role : roles[0]) as RoleId;
            return {
              ...s,
              user: {
                ...s.user, role, roles,
                roleLabel: ROLE_LABELS[role] ?? role.replace(/_/g, " "),
                name: data.full_name && data.full_name !== data.email ? data.full_name : s.user.name,
                avatarUrl: data.profile?.avatar_data_url ?? null,
                designation: data.profile?.designation ?? undefined,
              },
            };
          });
        } catch { /* best-effort: initials fallback stays */ }
      },
      refreshSession: async (force = false) => {
        if (!isLiveBackend || !state.user) return;
        if (sessionRefreshInFlight) return sessionRefreshInFlight;
        if (!force && Date.now() - lastSessionRefreshAt < 15000) return;
        lastSessionRefreshAt = Date.now();
        sessionRefreshInFlight = (async () => {
          try {
            // Roles are embedded in the access JWT; /auth/refresh
            // re-reads them from the DB, so rotating picks up grants
            // made since login — no logout/login or page refresh.
            await apiClient.refreshTokens();
            await built.refreshIdentity();
          } catch { /* keep current session; next focus/navigation retries */ }
          finally { sessionRefreshInFlight = null; }
        })();
        return sessionRefreshInFlight;
      },
      syncLiveData: async () => {
        if (!isLiveBackend) return;
        // Pick up roles granted since login first (throttled inside),
        // so the refetched data/buttons are scoped by current roles.
        await built.refreshSession();
        setState((s) => ({ ...s, syncing: true }));
        try {
          const [cases, notifications, reports, meetings, tickets, docs, queue, decisions, submissions, vivas, evaluations] = await Promise.all([
            apiClient.listCases(1, 100), apiClient.listNotifications().catch(() => []),
            apiClient.listProgressReports().catch(() => []), apiClient.listMeetings().catch(() => []),
            apiClient.listTickets().catch(() => []), apiClient.listDocuments().catch(() => []),
            apiClient.listBasrQueue().catch(() => []),
            apiClient.listBasrDecisions().catch(() => []),
            apiClient.listSubmissions().catch(() => []),
            apiClient.listVivas().catch(() => []),
            apiClient.listEvaluations().catch(() => []),
          ]);
          // Stored stage order (migration 0009) is the source of truth
          // for the Research Journey. The progress-derived fallback only
          // covers an older API that does not send the stored order yet.
          const stageIdFor = (c: { current_stage_order?: number; progress_percent: number }) => {
            const order = c.current_stage_order && c.current_stage_order >= 1
              ? Math.min(28, c.current_stage_order)
              : Math.min(28, Math.max(1, Math.round((c.progress_percent / 100) * 28) + 1));
            return `stage-${String(order).padStart(2, "0")}`;
          };
          const mappedCases: ResearchCase[] = cases.map((c) => ({
            id: c.id, caseRef: c.case_ref, studentId: c.student_id,
            studentName: c.student_name ?? `Scholar ${c.student_id.slice(0, 8)}`, studentEmail: c.student_email ?? null,
            registrationNo: c.registration_no ?? "",
            supervisorId: c.supervisor_id ?? "", supervisorName: c.supervisor_name ?? "",
            coSupervisorId: c.co_supervisor_id ?? "", coSupervisorName: c.co_supervisor_name ?? "",
            programLevel: c.program_level,
            title: c.title, researchArea: c.research_area ?? "",
            currentStageId: stageIdFor(c), status: c.current_status,
            progressPercent: c.progress_percent,
            departmentId: c.department_id ?? "", departmentName: c.department_name ?? undefined,
            programId: "", stageEnteredAt: c.stage_entered_at, basrRef: c.basr_ref,
          }));
          const refOf = (caseId: string) => mappedCases.find((x) => x.id === caseId)?.caseRef ?? "";
          const pct = (content: string, label: string) => {
            const m = content.match(new RegExp(`${label} (\\d+)%`));
            return m ? Number(m[1]) : 0;
          };
          const mappedNotifications: AppNotification[] = notifications.map((n) => ({
            id: n.id, userId: n.user_id, caseId: n.case_id ?? "", caseRef: refOf(n.case_id ?? ""),
            eventType: n.event_type, channel: n.channel, title: n.title, body: n.body,
            status: n.status, read: n.read_at !== null, createdAt: n.created_at ?? "", simulated: false,
          }));
          noteNotifications(state.user?.email, mappedNotifications);
          setState((s) => ({
            ...s,
            cases: mappedCases, syncing: false,
            liveSubmissions: submissions, liveVivas: vivas, liveEvaluations: evaluations,
            liveBasrQueueRefs: queue.map((q) => q.case_ref),
            basrDecisions: decisions.map((d) => ({
              id: d.id, caseId: d.case_id, caseRef: d.case_ref ?? "",
              meetingRef: d.meeting_ref ?? "—", decision: d.decision_type,
              approvalRef: d.approval_ref ?? "", decisionMaker: d.decision_maker,
              remarks: d.remarks ?? "", conditions: d.conditions ?? undefined,
              date: d.decision_date, sealConfigured: d.seal_configured, sealed: d.sealed,
            })),
            notifications: mappedNotifications,
            progressReports: reports.map((r) => ({
              id: r.id, caseId: r.case_id, caseRef: refOf(r.case_id), period: r.period_label,
              literature: pct(r.content, "Literature"), methodology: pct(r.content, "Methodology"),
              data: pct(r.content, "Data"), analysis: pct(r.content, "Analysis"), writing: pct(r.content, "Writing"),
              supervisorFeedback: r.supervisor_feedback ?? undefined, createdBy: r.submitted_by,
              createdAt: r.submitted_at, content: r.content,
            })),
            meetings: meetings.map((m) => ({
              id: m.id, caseId: m.case_id, caseRef: refOf(m.case_id),
              date: (m.meeting_date ?? "").slice(0, 10), notes: m.notes ?? "", recordedBy: m.supervisor_id,
            })),
            tickets: tickets.map((t) => ({
              id: t.id, subject: `${t.ticket_ref} — ${t.subject}`,
              category: `Priority: ${t.priority}`,
              status: t.status === "closed" ? "resolved" : (t.status as "open" | "in_progress" | "resolved"),
              createdBy: t.user_name ?? "Account holder",
              createdAt: t.created_at ?? "",
              messages: [{ by: t.user_name ?? "Account holder", text: t.description, at: t.created_at ?? "" }],
            })),
            documents: docs.map((d) => ({
              id: d.id, caseId: d.case_id, caseRef: refOf(d.case_id), name: d.file_name,
              category: d.category, fileType: d.mime_type.includes("pdf") ? "PDF" : "DOCX",
              sizeKb: Math.round(d.file_size_bytes / 1024), version: d.version,
              status: (["pending_review","approved","revision_requested"].includes(d.status) ? d.status : "pending_review") as "pending_review" | "approved" | "revision_requested", uploadedBy: d.uploaded_by_name ?? "Account holder", uploadedAt: d.uploaded_at,
            })),
          }));
        } catch (e) {
          setState((s) => ({ ...s, syncing: false }));
          pushToast(`Could not load live data: ${e instanceof Error ? e.message : "API error"}`, "error");
        }
      },
      pollNotifications: async () => {
        if (!isLiveBackend || !state.user) return;
        try {
          const rows = await apiClient.listNotifications();
          const refOf = (caseId: string) => state.cases.find((x) => x.id === caseId)?.caseRef ?? "";
          const mapped: AppNotification[] = rows.map((n) => ({
            id: n.id, userId: n.user_id, caseId: n.case_id ?? "", caseRef: refOf(n.case_id ?? ""),
            eventType: n.event_type, channel: n.channel, title: n.title, body: n.body,
            status: n.status, read: n.read_at !== null, createdAt: n.created_at ?? "", simulated: false,
          }));
          noteNotifications(state.user.email, mapped);
          setState((s) => ({ ...s, notifications: mapped }));
        } catch { /* transient poll failure: next poll retries silently */ }
      },
      uploadDocumentLive: async (file, caseId, category) => {
        if (!isLiveBackend) return { ok: false, error: "Live backend not configured." };
        const c = state.cases.find((x) => x.id === caseId);
        if (!c) return { ok: false, error: "Case not found." };
        try {
          const doc = await apiClient.uploadDocument(caseId, category, file);
          pushToast(`“${doc.file_name}” uploaded (v${doc.version}) — stored in private storage.`, "success");
          return { ok: true };
        } catch (e) {
          return { ok: false, error: e instanceof Error ? e.message : "Upload failed." };
        }
      },
      loadDemoData: async () => {
        if (!isDemoMode) { pushToast("Demo data is only available in explicit demo mode.", "error"); return; }
        const seed = await import("./seed");
        const seeded: StoreState = {
          ...initialState(), demoLoaded: true,
          cases: [...seed.CASES, ...seed.SECOND_TENANT_CASES],
          examinerCaseIds: seed.EXAMINER_ASSIGNMENTS.map((a) => a.caseId),
          basrDecisions: [{
            id: "basr-dec-001", caseId: "case-06", caseRef: "TT-GU-DEMO-006", meetingRef: seed.BASR_MEETING.meetingRef,
            decision: "approved_with_conditions", approvalRef: "GU-BASR/DEMO/2026/01",
            decisionMaker: "Director BASR (demo)", remarks: "Demo decision on fictional case — not a real university approval.", date: "2026-11-19",
          }],
          notifications: seed.SEED_NOTIFICATIONS.map((n, i) => ({
            id: n.id, userId: n.userId, caseId: n.caseId, caseRef: seed.CASES.find((c) => c.id === n.caseId)?.caseRef,
            eventType: n.eventType, channel: n.channel, title: n.title, body: n.body,
            status: n.status, read: false, createdAt: `2026-11-${10 + i}T09:00:00`, simulated: false,
          })),
          tickets: [{ id: "tkt-001", subject: "Demo: synopsis upload guidance", category: "Documents", status: "open", createdBy: "Sara Demo (fictional)", createdAt: "2026-11-20T10:00:00", messages: [{ by: "Sara Demo (fictional)", text: "Demo ticket: where do I upload my synopsis?", at: "2026-11-20T10:00:00" }] }],
          audit: [{ id: "aud-seed", at: "2026-11-19T09:00:00", actor: "System (demo seed)", role: "system", action: "seed_loaded", detail: "Demo seed loaded: 15 GU cases, 25 scholars, 8 supervisors, 10 compliance rules." }],
          basrCounter: 2,
        };
        setState((s) => pushAudit({ ...seeded, user: s.user },
          "demo_data_loaded", "Demo data loaded by explicit user choice (Load demo data). Fictional data — DEMO, not real records."));
        pushToast("Demo data loaded — 15 fictional GU cases, 25 scholars, 8 supervisors. Clearly labelled DEMO.", "success");
      },
      logout: () => { resetNotificationBaseline(); try { apiClient.logout(); } catch { /* ignore */ } try { localStorage.removeItem(STORE_KEY); } catch { /* ignore */ } setState(initialState()); },
      switchRole: (username, accounts) => {
        if (!isDemoMode) { pushToast("Your role comes from your account.", "error"); return; }
        const acc = (accounts ?? []).find((a) => a.username === username);
        if (!acc) return;
        const user: SessionUser = { username: acc.username, role: acc.role, roleLabel: acc.roleLabel, name: acc.name, email: acc.email, studentId: acc.studentId, supervisorId: acc.supervisorId };
        setState((s) => pushAudit({ ...s, user }, "role_switch", `Switched demo role to ${acc.roleLabel} (${acc.username}).`));
      },
      switchTenant: (tenantId) => {
        if (!isDemoMode) { pushToast("Your university comes from your account.", "error"); return; }
        setState((s) => pushAudit({ ...s, tenantId }, "tenant_switch", `Switched tenant to ${tenantId === "gu-tenant-001" ? "Ghazi University" : "Demo University — North Campus (fictional)"}. Visible cases and analytics change with the tenant.`)); },
      resetDemo: () => { try { localStorage.removeItem(STORE_KEY); } catch { /* ignore */ } setState(initialState()); },
      logAudit: (action, detail, caseRef) => setState((s) => pushAudit(s, action, detail, caseRef)),
      deny: (action, detail, caseRef) => { pushToast(`Permission denied: ${action}. The attempt was written to the audit log.`, "error"); setState((s) => pushAudit({ ...s, deniedAttempts: s.deniedAttempts + 1 }, "permission_denied", `Denied: ${action} — ${detail}`, caseRef)); },
      addNotification: (n) => setState((s) => ({ ...s, notifications: [{ ...n, id: uid("notif"), read: false, createdAt: now(), status: n.status ?? "sent" }, ...s.notifications] })),
      markNotificationRead: async (id) => {
        if (state.live) {
          try { await apiClient.markNotificationRead(id); }
          catch (e) { pushToast(e instanceof Error ? e.message : "Could not mark the notification read.", "error"); return; }
        }
        setState((s) => ({ ...s, notifications: s.notifications.map((x) => x.id === id ? { ...x, read: true } : x) }));
      },
      markAllNotificationsRead: async () => {
        if (state.live) {
          try { await apiClient.markAllNotificationsRead(); }
          catch (e) { pushToast(e instanceof Error ? e.message : "Could not mark notifications read.", "error"); return; }
        }
        setState((s) => ({ ...s, notifications: s.notifications.map((x) => ({ ...x, read: true })) }));
      },
      recordDecisionLive: async (caseId, decision, remarks, conditions) => {
        if (!state.live) return { ok: false, error: "Live backend not configured." };
        try {
          const d = await apiClient.recordBasrDecision(caseId, decision, remarks, conditions);
          await built.syncLiveData();
          const mapped: BasrDecision = {
            id: d.id, caseId: d.case_id, caseRef: d.case_ref ?? "",
            meetingRef: d.meeting_ref ?? "—", decision: d.decision_type,
            approvalRef: d.approval_ref ?? "", decisionMaker: d.decision_maker,
            remarks: d.remarks ?? "", conditions: d.conditions ?? undefined,
            date: d.decision_date,
          };
          pushToast(`BASR decision recorded for ${mapped.caseRef}: ${decision.replace(/_/g, " ")} (${mapped.approvalRef}).`, "success");
          return { ok: true, decision: mapped };
        } catch (e) {
          return { ok: false, error: e instanceof Error ? e.message : "Could not record the BASR decision." };
        }
      },
      moveCaseStageLive: async (caseId, action, targetOrder, reason) => {
        if (!state.live) return { ok: false, error: "Live backend not configured." };
        try {
          const r = await apiClient.transitionCase(caseId, action, targetOrder, reason);
          await built.syncLiveData();
          return { ok: true, message: r.message };
        } catch (e) {
          return { ok: false, error: e instanceof Error ? e.message : "Transition failed." };
        }
      },
      loadCaseComments: async (caseId) => {
        if (!state.live) return;
        try {
          const rows = await apiClient.listCaseComments(caseId);
          setState((s) => ({
            ...s,
            comments: [
              ...rows.map((r) => ({
                id: r.id, caseId: r.case_id,
                by: r.author_name ?? "User", text: r.body,
                at: r.created_at ?? "",
              })),
              ...s.comments.filter((x) => x.caseId !== caseId),
            ],
          }));
        } catch (e) {
          pushToast(e instanceof Error ? e.message : "Could not load comments.", "error");
        }
      },
      recordDecision: (caseId, decision, remarks) => {
        if (state.live) {
          pushToast("Use the BASR workspace decision panel — it records to the live API.", "error");
          return null;
        }
        const c = state.cases.find((x) => x.id === caseId);
        if (!c) return null;
        const ref = `GU-BASR/DEMO/2026/${String(state.basrCounter).padStart(3, "0")}`;
        const d: BasrDecision = { id: uid("basr-dec"), caseId, caseRef: c.caseRef, meetingRef: "BASR-DEMO-2026-01", decision, approvalRef: ref, decisionMaker: state.user?.name ?? "BASR Director (demo)", remarks, date: new Date().toISOString().slice(0, 10) };
        pushToast(`BASR decision recorded for ${c.caseRef}: ${decision.replace(/_/g, " ")} (${ref}).`, "success");
        setState((s) => {
          let ns = { ...s, basrDecisions: [d, ...s.basrDecisions], basrCounter: s.basrCounter + 1 };
          const target = decision === "approved" || decision === "approved_with_conditions" ? "stage-11" : decision === "revision_required" ? "stage-04" : decision === "rejected" ? "stage-02" : null;
          if (target) {
            const st = ns.stages.find((x) => x.id === target);
            ns = { ...ns, cases: ns.cases.map((x) => x.id === caseId ? { ...x, currentStageId: target, progressPercent: Math.round(((st?.order ?? 1) - 1) / 28 * 100) } : x) };
          }
          ns = pushAudit(ns, "basr_decision", `BASR decision ${decision} on ${c.caseRef} (${ref}). Human decision by ${d.decisionMaker}.`, c.caseRef);
          ns = { ...ns, notifications: [{ id: uid("notif"), userId: "", caseId, caseRef: c.caseRef, eventType: "basr_decision", channel: "in_app", title: `BASR decision: ${decision.replace(/_/g, " ")}`, body: `Demo notification: ${c.caseRef} was decided ${decision.replace(/_/g, " ")} (${ref}). Not sent by WhatsApp/Email — DEMO, not sent.`, status: "sent", read: false, createdAt: now(), simulated: true }, ...ns.notifications] };
          return ns;
        });
        return d;
      },
      reviewSubmission: (id, status, note) => setState((s) => {
        const sub = s.submissions.find((x) => x.id === id);
        let ns: StoreState = { ...s, submissions: s.submissions.map((x) => x.id === id ? { ...x, status, reviewNote: note, reviewer: s.user?.name, reviewedAt: now() } : x) };
        if (sub) {
          ns = pushAudit(ns, "submission_review", `Submission ${sub.kind} for ${sub.caseRef} marked ${status} by ${s.user?.name ?? "reviewer"}${note ? `: ${note}` : ""}.`, sub.caseRef);
          if (status === "approved") {
            const st = ns.stages.find((x) => x.id === "stage-13");
            ns = { ...ns, cases: ns.cases.map((x) => x.id === sub.caseId ? { ...x, currentStageId: "stage-13", progressPercent: Math.round(((st?.order ?? 13) - 1) / 28 * 100) } : x) };
          }
        }
        return ns;
      }),
      scheduleViva: (v) => setState((s) => {
        const viva = { ...v, id: uid("viva") };
        let ns: StoreState = { ...s, vivas: [viva, ...s.vivas] };
        ns = pushAudit(ns, "viva_scheduled", `Viva scheduled for ${v.caseRef} on ${v.date} ${v.time} at ${v.venue}. Committee: ${v.committee}.`, v.caseRef);
        return ns;
      }),
      recordVivaOutcome: (id, outcome, corrections) => setState((s) => {
        const viva = s.vivas.find((x) => x.id === id);
        let ns: StoreState = { ...s, vivas: s.vivas.map((x) => x.id === id ? { ...x, outcome, corrections, recordedBy: s.user?.name } : x) };
        if (viva) {
          ns = pushAudit(ns, "viva_outcome", `Viva outcome for ${viva.caseRef}: ${outcome}. Corrections: ${corrections || "none recorded"}.`, viva.caseRef);
          if (outcome === "passed") ns = { ...ns, cases: ns.cases.map((x) => x.id === viva.caseId ? { ...x, currentStageId: "stage-24", progressPercent: 82 } : x) };
        }
        return ns;
      }),
      submitDocument: (d) => {
        if (state.live) { pushToast("In live mode, upload the file with the Document Center form — metadata-only saves are disabled.", "error"); return; }
        setState((s) => {
        const existing = s.documents.filter((x) => x.caseId === d.caseId && x.name === d.name);
        const doc: AppDocument = { ...d, id: uid("doc"), version: existing.length + 1, status: "pending_review", uploadedAt: now() };
        pushToast(`Document metadata saved for ${d.caseRef} (v${doc.version}). Files are not stored in demo mode.`, "success");
        let ns: StoreState = { ...s, documents: [doc, ...s.documents] };
        ns = pushAudit(ns, "document_upload", `Document "${d.name}" (v${doc.version}, ${d.fileType}, ${d.sizeKb} KB) uploaded for ${d.caseRef} as metadata only — files are not stored in demo mode.`, d.caseRef);
        return ns;
        });
      },
      createSubmission: (s2) => setState((s) => {
        const sub: Submission = { ...s2, id: uid("sub"), submittedAt: now(), status: "submitted" };
        pushToast(`${s2.kind.replace("_", " ")} submitted for ${s2.caseRef}. The supervisor was notified in-app (DEMO — NOT SENT).`, "success");
        let ns: StoreState = { ...s, submissions: [sub, ...s.submissions] };
        const target = s2.kind === "synopsis" ? "stage-05" : s2.kind === "thesis_draft" ? "stage-14" : "stage-17";
        const st = ns.stages.find((x) => x.id === target);
        ns = { ...ns, cases: ns.cases.map((x) => x.id === s2.caseId ? { ...x, currentStageId: target, progressPercent: Math.round(((st?.order ?? 1) - 1) / 28 * 100) } : x) };
        ns = pushAudit(ns, "submission_created", `${s2.kind.replace("_", " ")} submitted for ${s2.caseRef} by ${s2.submittedBy}; case moved to ${st?.name ?? target}.`, s2.caseRef);
        const c = ns.cases.find((x) => x.id === s2.caseId);
        if (c) ns = { ...ns, notifications: [{ id: uid("notif"), userId: "", caseId: c.id, caseRef: c.caseRef, eventType: "submission_received", channel: "in_app", title: `${s2.kind.replace("_", " ")} received`, body: `Demo notification: ${s2.kind.replace("_", " ")} for ${c.caseRef} was submitted and the supervisor was notified in-app. DEMO — NOT SENT by WhatsApp/Email.`, status: "sent", read: false, createdAt: now(), simulated: true }, ...ns.notifications] };
        return ns;
      }),
      addProgress: async (p) => {
        if (state.live) {
          const content = `Literature ${p.literature}%, Methodology ${p.methodology}%, Data ${p.data}%, Analysis ${p.analysis}%, Writing ${p.writing}%.${p.supervisorFeedback ? ` Supervisor feedback: ${p.supervisorFeedback}` : ""}`;
          try {
            await apiClient.createProgressReport(p.caseId, p.period, content);
            await built.syncLiveData();
            return { ok: true };
          } catch (e) {
            return { ok: false, error: e instanceof Error ? e.message : "Could not save the progress report." };
          }
        }
        setState((s) => {
          const rep: ProgressReport = { ...p, id: uid("prog"), createdAt: now() };
          let ns: StoreState = { ...s, progressReports: [rep, ...s.progressReports] };
          ns = pushAudit(ns, "progress_report", `Progress report for ${p.caseRef} (${p.period}): Lit ${p.literature}%, Meth ${p.methodology}%, Data ${p.data}%, Analysis ${p.analysis}%, Writing ${p.writing}%.`, p.caseRef);
          return ns;
        });
        return { ok: true };
      },
      addMeeting: async (m) => {
        if (state.live) {
          try {
            await apiClient.createMeeting(m.caseId, `${m.date}T10:00:00Z`, m.notes);
            await built.syncLiveData();
            return { ok: true };
          } catch (e) {
            return { ok: false, error: e instanceof Error ? e.message : "Could not record the meeting." };
          }
        }
        setState((s) => {
          const rec: MeetingRecord = { ...m, id: uid("mtg") };
          let ns: StoreState = { ...s, meetings: [rec, ...s.meetings] };
          ns = pushAudit(ns, "meeting_recorded", `Supervision meeting recorded for ${m.caseRef} on ${m.date}.`, m.caseRef);
          return ns;
        });
        return { ok: true };
      },
      addTicket: async (subject, category, text) => {
        if (state.live) {
          try {
            await apiClient.createTicket(subject, text, undefined, ["low","normal","high","urgent"].includes(category) ? category : "normal");
            await built.syncLiveData();
            return { ok: true };
          } catch (e) {
            return { ok: false, error: e instanceof Error ? e.message : "Could not create the ticket." };
          }
        }
        setState((s) => {
          const t: Ticket = { id: uid("tkt"), subject, category, status: "open", createdBy: s.user?.name ?? "Demo user", createdAt: now(), messages: [{ by: s.user?.name ?? "Demo user", text, at: now() }] };
          let ns: StoreState = { ...s, tickets: [t, ...s.tickets] };
          ns = pushAudit(ns, "ticket_created", `Support ticket created: "${subject}" (${category}).`);
          return ns;
        });
        return { ok: true };
      },
      respondTicket: (id, text) => setState((s) => ({ ...s, tickets: s.tickets.map((t) => t.id === id ? { ...t, messages: [...t.messages, { by: s.user?.name ?? "Support (demo)", text, at: now() }] } : t) })),
      setTicketStatus: (id, status) => setState((s) => ({ ...s, tickets: s.tickets.map((t) => t.id === id ? { ...t, status } : t) })),
      addComment: async (caseId, text) => {
        if (state.live) {
          try {
            const r = await apiClient.addCaseComment(caseId, text);
            setState((s) => ({
              ...s,
              comments: [{ id: r.id, caseId: r.case_id, by: r.author_name ?? s.user?.name ?? "User", text: r.body, at: r.created_at ?? now() }, ...s.comments],
            }));
            return { ok: true };
          } catch (e) {
            return { ok: false, error: e instanceof Error ? e.message : "Could not post the comment." };
          }
        }
        setState((s) => {
          const c = s.cases.find((x) => x.id === caseId);
          const cm: CaseComment = { id: uid("cmt"), caseId, by: s.user?.name ?? "Demo user", text, at: now() };
          let ns: StoreState = { ...s, comments: [cm, ...s.comments] };
          ns = pushAudit(ns, "comment_added", `Comment on ${c?.caseRef ?? caseId}: ${text.slice(0, 120)}.`, c?.caseRef);
          return ns;
        });
        return { ok: true };
      },
      addEvaluation: (e) => setState((s) => {
        const ev: ExaminerEvaluation = { ...e, id: uid("eval"), submittedAt: now() };
        let ns: StoreState = { ...s, evaluations: [ev, ...s.evaluations] };
        ns = pushAudit(ns, "examiner_evaluation", `Examiner evaluation for ${e.caseRef}: ${e.recommendation} (originality ${e.originality}/10, methodology ${e.methodology}/10, presentation ${e.presentation}/10).`, e.caseRef);
        return ns;
      }),
      addSimilarityReport: (r) => setState((s) => {
        const rep: SimilarityReport = { ...r, id: uid("sim"), uploadedAt: now() };
        let ns: StoreState = { ...s, similarityReports: [rep, ...s.similarityReports] };
        ns = pushAudit(ns, "similarity_report_uploaded", `Similarity report uploaded for ${r.caseRef}: ${r.provider}, ${r.percent}%, ${r.date}, reviewed by ${r.officer}, decision ${r.decision}. Uploaded report only — NOT a Turnitin run.`, r.caseRef);
        return ns;
      }),
      updateStage: (stageId, patch) => setState((s) => {
        const ns: StoreState = { ...s, stages: s.stages.map((x) => x.id === stageId ? { ...x, ...patch } : x) };
        return pushAudit(ns, "workflow_stage_updated", `Stage ${stageId} updated: ${JSON.stringify(patch)}.`);
      }),
      updateRule: (code, patch) => setState((s) => {
        const ns: StoreState = { ...s, rules: s.rules.map((x) => x.code === code ? { ...x, ...patch } : x) };
        return pushAudit(ns, "rule_updated", `Compliance rule ${code} updated: ${JSON.stringify(patch)}.`);
      }),
      updateEscalation: (patch) => setState((s) => {
        const ns: StoreState = { ...s, escalation: { ...s.escalation, ...patch } };
        return pushAudit(ns, "escalation_settings_updated", `Escalation thresholds updated: ${JSON.stringify(patch)}.`);
      }),
      moveCaseStage: (caseId, targetStageId) => {
        if (state.live) return { ok: false, error: "Use the Advance/Return controls — they call the live transition API." };
        const c = state.cases.find((x) => x.id === caseId);
        const cur = state.stages.find((x) => x.id === c?.currentStageId);
        const tgt = state.stages.find((x) => x.id === targetStageId);
        if (!c || !cur || !tgt) return { ok: false, error: "Case or stage not found." };
        if (tgt.order < cur.order) return { ok: false, error: `Cannot move backwards from stage ${cur.order} (${cur.name}) to stage ${tgt.order} (${tgt.name}). Transitions move forward only.` };
        if (tgt.order > cur.order + 1) return { ok: false, error: `Cannot skip stages: move from stage ${cur.order} to stage ${cur.order + 1} first.` };
        setState((s) => {
          let ns: StoreState = { ...s, cases: s.cases.map((x) => x.id === caseId ? { ...x, currentStageId: targetStageId, progressPercent: Math.round(((tgt.order - 1) / 28) * 100) } : x) };
          ns = pushAudit(ns, "stage_transition", `Case ${c.caseRef} moved from stage ${cur.order} (${cur.name}) to stage ${tgt.order} (${tgt.name}).`, c.caseRef);
          return ns;
        });
        return { ok: true };
      },
    };
    return built;
  }, [state, hydrated]);

  apiRef.current = api;
  return <StoreContext.Provider value={api}>{children}</StoreContext.Provider>;
}

export function useStore(): StoreApi {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error("useStore must be used inside StoreProvider");
  return ctx;
}

export function downloadCsv(filename: string, header: string[], rows: (string | number)[][]) {
  const esc = (v: string | number) => `"${String(v).replace(/"/g, '""')}"`;
  const csv = [header.map(esc).join(","), ...rows.map((r) => r.map(esc).join(","))].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}
