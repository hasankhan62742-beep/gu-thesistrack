// GU ThesisTrack — client-side demo store.
// React context + localStorage persistence under key gu-thesistrack-v1.
// All demo state lives here; every page reads from this store, not from
// separate hard-coded copies. Demo only — no real auth, no real sends.
"use client";
import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import { pushToast } from "./toast";
import {
  CASES, SECOND_TENANT_CASES, STAGES, COMPLIANCE_RULES, SEED_NOTIFICATIONS,
  BASR_MEETING, DEMO_ACCOUNTS, EXAMINER_ASSIGNMENTS,
  type ResearchCase, type RoleId, type WorkflowStage, type ComplianceRule,
} from "./seed";

export const STORE_KEY = "gu-thesistrack-v1";

export interface SessionUser { username: string; role: RoleId; roleLabel: string; name: string; email: string; studentId?: string; supervisorId?: string; }
export interface AppDocument { id: string; caseId: string; caseRef: string; name: string; category: string; fileType: string; sizeKb: number; version: number; status: "pending_review" | "approved" | "revision_requested"; uploadedBy: string; uploadedAt: string; }
export interface Submission { id: string; caseId: string; caseRef: string; kind: "synopsis" | "thesis_draft" | "final_thesis"; title: string; submittedBy: string; submittedAt: string; status: "submitted" | "under_review" | "approved" | "revision_requested"; reviewer?: string; reviewNote?: string; reviewedAt?: string; documentVersion?: number; }
export interface ProgressReport { id: string; caseId: string; caseRef: string; period: string; literature: number; methodology: number; data: number; analysis: number; writing: number; supervisorFeedback?: string; meetingDate?: string; createdBy: string; createdAt: string; }
export interface MeetingRecord { id: string; caseId: string; caseRef: string; date: string; notes: string; recordedBy: string; }
export interface Viva { id: string; caseId: string; caseRef: string; date: string; time: string; venue: string; committee: string; outcome?: string; corrections?: string; recordedBy?: string; }
export interface BasrDecision { id: string; caseId: string; caseRef: string; meetingRef: string; decision: string; approvalRef: string; decisionMaker: string; remarks: string; date: string; }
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
}

const seedNotifications: AppNotification[] = SEED_NOTIFICATIONS.map((n, i) => ({
  id: n.id, userId: n.userId, caseId: n.caseId, caseRef: CASES.find((c) => c.id === n.caseId)?.caseRef,
  eventType: n.eventType, channel: n.channel, title: n.title, body: n.body,
  status: n.status, read: false, createdAt: `2026-11-${10 + i}T09:00:00`, simulated: false,
}));

function initialState(): StoreState {
  return {
    user: null, tenantId: "gu-tenant-001",
    cases: [...CASES, ...SECOND_TENANT_CASES],
    stages: STAGES, rules: COMPLIANCE_RULES,
    documents: [], submissions: [], progressReports: [], meetings: [], vivas: [],
    basrDecisions: [{
      id: "basr-dec-001", caseId: "case-06", caseRef: "TT-GU-DEMO-006", meetingRef: BASR_MEETING.meetingRef,
      decision: "approved_with_conditions", approvalRef: "GU-BASR/DEMO/2026/01",
      decisionMaker: "Director BASR (demo)", remarks: "Demo decision on fictional case — not a real university approval.", date: "2026-11-19",
    }],
    notifications: seedNotifications,
    tickets: [{ id: "tkt-001", subject: "Demo: synopsis upload guidance", category: "Documents", status: "open", createdBy: "Sara Demo (fictional)", createdAt: "2026-11-20T10:00:00", messages: [{ by: "Sara Demo (fictional)", text: "Demo ticket: where do I upload my synopsis?", at: "2026-11-20T10:00:00" }] }],
    audit: [{ id: "aud-seed", at: "2026-11-19T09:00:00", actor: "System (demo seed)", role: "system", action: "seed_loaded", detail: "Demo seed loaded: 15 GU cases, 25 scholars, 8 supervisors, 10 compliance rules." }],
    evaluations: [], similarityReports: [], comments: [],
    escalation: { supervisorReviewDays: 14, basrQueueDays: 21, vivaSchedulingDays: 21, deadlineWarningDays: 3 },
    basrCounter: 2, deniedAttempts: 0,
  };
}

export function visibleCases(state: StoreState): ResearchCase[] {
  const tenantCases = state.cases.filter((c) =>
    state.tenantId === "gu-tenant-001" ? c.caseRef.startsWith("TT-GU-") : c.caseRef.startsWith("TT-DU-"));
  const u = state.user;
  if (!u) return [];
  if (u.role === "student" && u.studentId) return tenantCases.filter((c) => c.studentId === u.studentId);
  if (u.role === "supervisor" && u.supervisorId) return tenantCases.filter((c) => c.supervisorId === u.supervisorId);
  if (u.role === "external_examiner") {
    const ids = EXAMINER_ASSIGNMENTS.map((a) => a.caseId);
    return tenantCases.filter((c) => ids.includes(c.id));
  }
  return tenantCases;
}

export function stageOf(state: StoreState, id: string): WorkflowStage | undefined {
  return state.stages.find((s) => s.id === id);
}

export function can(state: StoreState, action: string): boolean {
  const role = state.user?.role;
  if (!role) return false;
  if (role === "super_admin" || role === "university_admin") return true;
  const perms: Record<string, RoleId[]> = {
    basr_decide: ["basr_director"],
    supervisor_review: ["supervisor", "co_supervisor"],
    schedule_viva: ["coordinator", "coe_staff", "basr_director"],
    examiner_evaluate: ["external_examiner"],
    admin_settings: ["super_admin", "university_admin"],
    submit_case: ["student"],
    manage_rules: ["super_admin", "university_admin", "basr_director"],
  };
  return (perms[action] ?? []).includes(role);
}

interface StoreApi extends StoreState {
  login: (username: string, password: string) => { ok: boolean; error?: string };
  logout: () => void;
  switchRole: (username: string) => void;
  switchTenant: (tenantId: string) => void;
  resetDemo: () => void;
  logAudit: (action: string, detail: string, caseRef?: string) => void;
  deny: (action: string, detail: string, caseRef?: string) => void;
  addNotification: (n: Omit<AppNotification, "id" | "read" | "createdAt" | "status"> & { status?: string }) => void;
  markNotificationRead: (id: string) => void;
  markAllNotificationsRead: () => void;
  recordDecision: (caseId: string, decision: string, remarks: string) => BasrDecision | null;
  reviewSubmission: (id: string, status: "approved" | "revision_requested", note: string) => void;
  scheduleViva: (v: Omit<Viva, "id">) => void;
  recordVivaOutcome: (id: string, outcome: string, corrections: string) => void;
  submitDocument: (d: Omit<AppDocument, "id" | "uploadedAt" | "version" | "status">) => void;
  createSubmission: (s: Omit<Submission, "id" | "submittedAt" | "status">) => void;
  addProgress: (p: Omit<ProgressReport, "id" | "createdAt">) => void;
  addMeeting: (m: Omit<MeetingRecord, "id">) => void;
  addTicket: (subject: string, category: string, text: string) => void;
  respondTicket: (id: string, text: string) => void;
  setTicketStatus: (id: string, status: Ticket["status"]) => void;
  addComment: (caseId: string, text: string) => void;
  addEvaluation: (e: Omit<ExaminerEvaluation, "id" | "submittedAt">) => void;
  addSimilarityReport: (r: Omit<SimilarityReport, "id" | "uploadedAt">) => void;
  updateStage: (stageId: string, patch: Partial<WorkflowStage>) => void;
  updateRule: (code: string, patch: Partial<ComplianceRule>) => void;
  updateEscalation: (patch: Partial<EscalationSettings>) => void;
  moveCaseStage: (caseId: string, targetStageId: string) => { ok: boolean; error?: string };
}

const StoreContext = createContext<StoreApi | null>(null);

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<StoreState>(initialState);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as StoreState;
        setState({ ...initialState(), ...parsed, stages: parsed.stages?.length ? parsed.stages : STAGES, rules: parsed.rules?.length ? parsed.rules : COMPLIANCE_RULES });
      }
    } catch { /* corrupted demo state: start fresh */ }
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (hydrated) { try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch { /* storage full/blocked */ } }
  }, [state, hydrated]);

  const api = useMemo<StoreApi>(() => {
    const now = () => new Date().toISOString();
    const uid = (p: string) => `${p}-${Date.now().toString(36)}-${Math.floor(Math.random() * 1000)}`;
    const pushAudit = (s: StoreState, action: string, detail: string, caseRef?: string): StoreState => ({
      ...s, audit: [{ id: uid("aud"), at: now(), actor: s.user?.name ?? "Anonymous (demo)", role: s.user?.role ?? "none", action, caseRef, detail }, ...s.audit],
    });
    return {
      ...state,
      login: (username, password) => {
        const acc = DEMO_ACCOUNTS.find((a) => a.username === username.trim().toLowerCase());
        if (!acc) return { ok: false, error: "Unknown demo account. Pick one from the list on the login page." };
        if (password !== "demo123") return { ok: false, error: "Wrong demo password. All demo accounts use demo123." };
        const user: SessionUser = { username: acc.username, role: acc.role, roleLabel: acc.roleLabel, name: acc.name, email: acc.email, studentId: acc.studentId, supervisorId: acc.supervisorId };
        setState((s) => pushAudit({ ...s, user }, "login", `Demo login as ${acc.roleLabel} (${acc.username}). DEMO AUTH — not real authentication.`));
        return { ok: true };
      },
      logout: () => setState((s) => pushAudit({ ...s, user: null }, "logout", "Demo logout.")),
      switchRole: (username) => {
        const acc = DEMO_ACCOUNTS.find((a) => a.username === username);
        if (!acc) return;
        const user: SessionUser = { username: acc.username, role: acc.role, roleLabel: acc.roleLabel, name: acc.name, email: acc.email, studentId: acc.studentId, supervisorId: acc.supervisorId };
        setState((s) => pushAudit({ ...s, user }, "role_switch", `Switched demo role to ${acc.roleLabel} (${acc.username}).`));
      },
      switchTenant: (tenantId) => setState((s) => pushAudit({ ...s, tenantId }, "tenant_switch", `Switched tenant to ${tenantId === "gu-tenant-001" ? "Ghazi University" : "Demo University — North Campus (fictional)"}. Visible cases and analytics change with the tenant.`)),
      resetDemo: () => { try { localStorage.removeItem(STORE_KEY); } catch { /* ignore */ } setState(initialState()); },
      logAudit: (action, detail, caseRef) => setState((s) => pushAudit(s, action, detail, caseRef)),
      deny: (action, detail, caseRef) => { pushToast(`Permission denied: ${action}. The attempt was written to the audit log.`, "error"); setState((s) => pushAudit({ ...s, deniedAttempts: s.deniedAttempts + 1 }, "permission_denied", `Denied: ${action} — ${detail}`, caseRef)); },
      addNotification: (n) => setState((s) => ({ ...s, notifications: [{ ...n, id: uid("notif"), read: false, createdAt: now(), status: n.status ?? "sent" }, ...s.notifications] })),
      markNotificationRead: (id) => setState((s) => ({ ...s, notifications: s.notifications.map((x) => x.id === id ? { ...x, read: true } : x) })),
      markAllNotificationsRead: () => setState((s) => ({ ...s, notifications: s.notifications.map((x) => ({ ...x, read: true })) })),
      recordDecision: (caseId, decision, remarks) => {
        const c = state.cases.find((x) => x.id === caseId);
        if (!c) return null;
        const ref = `GU-BASR/DEMO/2026/${String(state.basrCounter).padStart(3, "0")}`;
        const d: BasrDecision = { id: uid("basr-dec"), caseId, caseRef: c.caseRef, meetingRef: BASR_MEETING.meetingRef, decision, approvalRef: ref, decisionMaker: state.user?.name ?? "BASR Director (demo)", remarks, date: new Date().toISOString().slice(0, 10) };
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
      submitDocument: (d) => setState((s) => {
        const existing = s.documents.filter((x) => x.caseId === d.caseId && x.name === d.name);
        const doc: AppDocument = { ...d, id: uid("doc"), version: existing.length + 1, status: "pending_review", uploadedAt: now() };
        pushToast(`Document metadata saved for ${d.caseRef} (v${doc.version}). Files are not stored in demo mode.`, "success");
        let ns: StoreState = { ...s, documents: [doc, ...s.documents] };
        ns = pushAudit(ns, "document_upload", `Document "${d.name}" (v${doc.version}, ${d.fileType}, ${d.sizeKb} KB) uploaded for ${d.caseRef} as metadata only — files are not stored in demo mode.`, d.caseRef);
        return ns;
      }),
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
      addProgress: (p) => setState((s) => {
        const rep: ProgressReport = { ...p, id: uid("prog"), createdAt: now() };
        let ns: StoreState = { ...s, progressReports: [rep, ...s.progressReports] };
        ns = pushAudit(ns, "progress_report", `Progress report for ${p.caseRef} (${p.period}): Lit ${p.literature}%, Meth ${p.methodology}%, Data ${p.data}%, Analysis ${p.analysis}%, Writing ${p.writing}%.`, p.caseRef);
        return ns;
      }),
      addMeeting: (m) => setState((s) => {
        const rec: MeetingRecord = { ...m, id: uid("mtg") };
        let ns: StoreState = { ...s, meetings: [rec, ...s.meetings] };
        ns = pushAudit(ns, "meeting_recorded", `Supervision meeting recorded for ${m.caseRef} on ${m.date}.`, m.caseRef);
        return ns;
      }),
      addTicket: (subject, category, text) => setState((s) => {
        const t: Ticket = { id: uid("tkt"), subject, category, status: "open", createdBy: s.user?.name ?? "Demo user", createdAt: now(), messages: [{ by: s.user?.name ?? "Demo user", text, at: now() }] };
        let ns: StoreState = { ...s, tickets: [t, ...s.tickets] };
        ns = pushAudit(ns, "ticket_created", `Support ticket created: "${subject}" (${category}).`);
        return ns;
      }),
      respondTicket: (id, text) => setState((s) => ({ ...s, tickets: s.tickets.map((t) => t.id === id ? { ...t, messages: [...t.messages, { by: s.user?.name ?? "Support (demo)", text, at: now() }] } : t) })),
      setTicketStatus: (id, status) => setState((s) => ({ ...s, tickets: s.tickets.map((t) => t.id === id ? { ...t, status } : t) })),
      addComment: (caseId, text) => setState((s) => {
        const c = s.cases.find((x) => x.id === caseId);
        const cm: CaseComment = { id: uid("cmt"), caseId, by: s.user?.name ?? "Demo user", text, at: now() };
        let ns: StoreState = { ...s, comments: [cm, ...s.comments] };
        ns = pushAudit(ns, "comment_added", `Comment on ${c?.caseRef ?? caseId}: ${text.slice(0, 120)}.`, c?.caseRef);
        return ns;
      }),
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
  }, [state]);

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
