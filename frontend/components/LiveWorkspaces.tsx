"use client";
// Live-mode workspaces for examination, viva, submissions and BASR
// meetings. Every control calls the real API; errors are shown
// verbatim. Demo mode never renders these (pages gate on isLiveBackend).
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api, type ExaminerAssignment, type ExaminerDirectoryEntry,
  type EvaluationOut, type SubmissionOut, type VivaSchedule } from "@/lib/api-client";
import { useStore, visibleCases } from "@/lib/store";
import { formatPkt, pktLocalToIso } from "@/lib/datetime";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty, Loading, SealBadge } from "@/components/ui";

const err = (e: unknown) => (e instanceof Error ? e.message : "Request failed.");
const ASSIGN_ROLES = ["coordinator", "hod", "dean", "basr_director", "university_admin", "super_admin"];
const STAFF = [...ASSIGN_ROLES, "coe_staff", "oric_admin"];
const stageOrder = (id: string) => Number(id.replace("stage-", "")) || 0;

function Notice({ msg }: { msg: string }) {
  if (!msg) return null;
  const bad = /denied|not|error|required|must|already|only/i.test(msg) && !/saved|recorded|scheduled|assigned|submitted|released|accepted|added/i.test(msg);
  return <p className={`mt-4 rounded-lg px-4 py-3 text-sm ${bad ? "bg-red-50 text-red-800" : "bg-emerald-50 text-emerald-800"}`}>{msg}</p>;
}

/* ---------------- Examiner ---------------- */
export function ExaminerLive() {
  const store = useStore();
  const cases = visibleCases(store);
  const roles = store.user?.roles?.length ? store.user.roles : [store.user?.role ?? ""];
  const isExaminer = roles.includes("external_examiner");
  const canAssign = roles.some((r) => ASSIGN_ROLES.includes(r));
  const isStaff = roles.some((r) => STAFF.includes(r));
  const [assignments, setAssignments] = useState<ExaminerAssignment[]>([]);
  const [evaluations, setEvaluations] = useState<EvaluationOut[]>([]);
  const [directory, setDirectory] = useState<ExaminerDirectoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [caseId, setCaseId] = useState("");
  const [examinerId, setExaminerId] = useState("");
  const [forms, setForms] = useState<Record<string, { recommendation: string; comments: string }>>({});

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [a, ev] = await Promise.all([
        api.listExaminerAssignments().catch(() => []),
        api.listEvaluations().catch(() => []),
      ]);
      setAssignments(a); setEvaluations(ev);
      if (canAssign || roles.includes("coe_staff")) {
        setDirectory(await api.listExaminerDirectory().catch(() => []));
      }
    } finally { setLoading(false); }
  }, [canAssign, roles.join(",")]);
  useEffect(() => { void load(); }, [load]);

  const act = async (key: string, fn: () => Promise<unknown>, ok: string) => {
    setBusy(key); setMsg("");
    try { await fn(); setMsg(ok); await load(); await store.syncLiveData(); }
    catch (e) { setMsg(err(e)); }
    finally { setBusy(""); }
  };

  const eligible = cases.filter((c) => stageOrder(c.currentStageId) >= 17 && stageOrder(c.currentStageId) <= 23);
  const selectedCase = caseId || eligible[0]?.id || "";
  const selectedExaminer = examinerId || directory.find((d) => d.profile_complete)?.user_id || "";

  return (
    <>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Examiner Workspace</h1>
      <p className="mt-1 text-sm text-muted">
        {isExaminer && !canAssign
          ? "Your assigned cases only — no other cases are visible to you. Your identity is never shown to the student."
          : "Assign external examiners at the examination stages (17–23), track evaluations, and release outcomes to students."}
      </p>
      <Notice msg={msg} />
      {loading ? <Loading label="Loading examiner records…" /> : null}

      {canAssign ? (
        <Card className="mt-5">
          <CardHeader title="Assign an external examiner" sub="Examiners are account holders with the External Examiner role and a completed profile (designation + department)." />
          <div className="grid gap-3 px-5 py-4 md:grid-cols-2">
            <Field label="Case (examination stages 17–23)">
              <select className={inputCls} value={selectedCase} onChange={(e) => setCaseId(e.target.value)}>
                {eligible.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title} (stage {stageOrder(c.currentStageId)})</option>)}
                {eligible.length === 0 ? <option value="">No case has reached the examination stages yet</option> : null}
              </select>
            </Field>
            <Field label="External examiner">
              <select className={inputCls} value={selectedExaminer} onChange={(e) => setExaminerId(e.target.value)}>
                {directory.map((d) => (
                  <option key={d.user_id} value={d.user_id} disabled={!d.profile_complete}>
                    {(d.name ?? d.email ?? "Examiner")}{d.designation ? ` — ${d.designation}` : ""}{d.department_name ? `, ${d.department_name}` : ""}{d.profile_complete ? "" : " (profile incomplete)"}
                  </option>
                ))}
                {directory.length === 0 ? <option value="">No External Examiner accounts yet — admin grants the role in Admin → Users &amp; Roles</option> : null}
              </select>
            </Field>
          </div>
          <div className="px-5 pb-4">
            <Btn disabled={!selectedCase || !selectedExaminer || busy === "assign"}
              onClick={() => void act("assign", () => api.assignExaminer(selectedCase, selectedExaminer), "Examiner assigned. The examiner and case parties were notified in-app.")}>
              {busy === "assign" ? "Assigning…" : "Assign examiner"}
            </Btn>
          </div>
        </Card>
      ) : null}

      <Card className="mt-5">
        <CardHeader title={isExaminer && !isStaff ? "My assignments" : "Examiner assignments"}
          sub={assignments.length ? `${assignments.length} assignment(s)` : undefined} />
        <ul className="divide-y divide-slate-100 px-5">
          {assignments.map((a) => {
            const f = forms[a.id] ?? { recommendation: "accept", comments: "" };
            const mine = evaluations.filter((e) => e.assignment_id === a.id);
            return (
              <li key={a.id} className="py-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <Link href={`/cases/${a.case_id}`} className="text-sm font-medium text-navy-900 hover:text-emerald-700">
                      {a.case_ref ?? "Case"} — {a.case_title ?? ""}
                    </Link>
                    <p className="text-xs text-muted">
                      {a.examiner_name ? `Examiner: ${a.examiner_name}` : "Examiner identity hidden"}
                      {a.assigned_at ? ` · assigned ${a.assigned_at.slice(0, 10)}` : ""}
                    </p>
                  </div>
                  <Badge tone={a.status === "active" ? "green" : "slate"}>{a.status}</Badge>
                </div>
                {mine.map((e) => (
                  <p key={e.id} className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-sm text-navy-900">
                    Evaluation ({e.status}{e.released_at ? ", released to student" : ""}): <strong>{(e.recommendation ?? "pending").replace(/_/g, " ")}</strong>
                    {e.comments ? ` — ${e.comments}` : ""}
                  </p>
                ))}
                {isExaminer && a.status === "active" ? (
                  <div className="mt-3 grid gap-3 md:grid-cols-2">
                    <Field label="Recommendation">
                      <select className={inputCls} value={f.recommendation}
                        onChange={(e) => setForms({ ...forms, [a.id]: { ...f, recommendation: e.target.value } })}>
                        <option value="accept">Accept</option>
                        <option value="minor_corrections">Minor corrections</option>
                        <option value="major_corrections">Major corrections</option>
                        <option value="reject">Reject</option>
                      </select>
                    </Field>
                    <Field label="Remarks">
                      <input className={inputCls} value={f.comments} placeholder="Evaluation remarks…"
                        onChange={(e) => setForms({ ...forms, [a.id]: { ...f, comments: e.target.value } })} />
                    </Field>
                    <div className="flex flex-wrap gap-2 md:col-span-2">
                      <Btn variant="secondary" disabled={busy === a.id}
                        onClick={() => void act(a.id, () => api.submitEvaluation(a.id, f.recommendation, f.comments, false), "Draft evaluation saved. You can still edit it.")}>
                        Save draft
                      </Btn>
                      <Btn disabled={busy === a.id}
                        onClick={() => void act(a.id, () => api.submitEvaluation(a.id, f.recommendation, f.comments, true), "Evaluation submitted and locked. Staff can see it now; the student sees the outcome after the coordinator releases it.")}>
                        Submit final evaluation
                      </Btn>
                    </div>
                  </div>
                ) : null}
                {canAssign && a.status === "active" ? (
                  <Btn variant="ghost" className="mt-2" disabled={busy === `un-${a.id}`}
                    onClick={() => {
                      const reason = window.prompt("Reason for unassigning this examiner (required, audit-logged):") ?? "";
                      if (reason.trim()) void act(`un-${a.id}`, () => api.unassignExaminer(a.id, reason.trim()), "Examiner unassigned. Their access to this case has ended.");
                    }}>
                    Unassign…
                  </Btn>
                ) : null}
              </li>
            );
          })}
          {!loading && assignments.length === 0 ? (
            <li className="py-4"><Empty title="No examiner assignments yet"
              sub={isExaminer ? "Cases assigned to you will appear here." : "Assignments appear here once a case reaches the examination stages and an examiner is assigned."} /></li>
          ) : null}
        </ul>
      </Card>

      <Card className="mt-5">
        <CardHeader title="Evaluations" sub="Students see an outcome only after a coordinator releases it, and never see the examiner's identity." />
        <ul className="divide-y divide-slate-100 px-5">
          {evaluations.map((e) => (
            <li key={e.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
              <div className="text-sm">
                <span className="font-medium text-navy-900">{e.case_ref ?? "Case"}</span>
                <span className="text-muted"> · {(e.recommendation ?? "pending").replace(/_/g, " ")} · {e.status}
                  {e.examiner_name ? ` · ${e.examiner_name}` : ""}
                  {e.released_at ? ` · released ${e.released_at.slice(0, 10)}` : ""}</span>
                {e.comments ? <p className="mt-0.5 text-sm text-muted">{e.comments}</p> : null}
              </div>
              <div className="flex gap-2">
                {canAssign && e.status === "submitted" && !e.released_at ? (
                  <Btn variant="secondary" disabled={busy === `rel-${e.id}`}
                    onClick={() => void act(`rel-${e.id}`, () => api.releaseEvaluation(e.id), "Outcome released — the student can now see it (without examiner identity).")}>
                    Release to student
                  </Btn>
                ) : null}
                {canAssign && e.status === "submitted" ? (
                  <Btn variant="ghost" disabled={busy === `reo-${e.id}`}
                    onClick={() => {
                      const reason = window.prompt("Reason for reopening this evaluation (required, audit-logged):") ?? "";
                      if (reason.trim()) void act(`reo-${e.id}`, () => api.reopenEvaluation(e.id, reason.trim()), "Evaluation reopened for the examiner to revise.");
                    }}>
                    Reopen…
                  </Btn>
                ) : null}
              </div>
            </li>
          ))}
          {!loading && evaluations.length === 0 ? (
            <li className="py-4"><Empty title="No evaluations yet" sub="Submitted examiner evaluations will appear here." /></li>
          ) : null}
        </ul>
      </Card>
    </>
  );
}

/* ---------------- Viva ---------------- */
export function VivaLive() {
  const store = useStore();
  const cases = visibleCases(store);
  const roles = store.user?.roles?.length ? store.user.roles : [store.user?.role ?? ""];
  const canSchedule = roles.some((r) => ["coordinator", "hod", "dean", "basr_director", "coe_staff", "university_admin", "super_admin"].includes(r));
  const isStaff = roles.some((r) => STAFF.includes(r));
  const [vivas, setVivas] = useState<VivaSchedule[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [caseId, setCaseId] = useState("");
  const [when, setWhen] = useState("");
  const [venue, setVenue] = useState("");
  const [mode, setMode] = useState("in_person");
  const [panelNames, setPanelNames] = useState("");
  const [results, setResults] = useState<Record<string, { outcome: string; remarks: string; corrections: string }>>({});
  const [verified, setVerified] = useState<Record<string, boolean>>({});

  const load = useCallback(async () => {
    setLoading(true);
    try { setVivas(await api.listVivas().catch(() => [])); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const act = async (key: string, fn: () => Promise<unknown>, ok: string) => {
    setBusy(key); setMsg("");
    try { await fn(); setMsg(ok); await load(); await store.syncLiveData(); }
    catch (e) { setMsg(err(e)); }
    finally { setBusy(""); }
  };

  const eligible = cases.filter((c) => stageOrder(c.currentStageId) >= 20 && stageOrder(c.currentStageId) <= 22);
  const selectedCase = caseId || eligible[0]?.id || "";

  return (
    <>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Viva Voce</h1>
      <p className="mt-1 text-sm text-muted">Schedule viva examinations and record human decisions. Results move the case through the workflow — pass to final approval, corrections or re-viva back to the student, fail closes the case.</p>
      <Notice msg={msg} />
      {loading ? <Loading label="Loading viva schedules…" /> : null}

      {canSchedule ? (
        <Card className="mt-5">
          <CardHeader title="Schedule a viva" sub="Cases at stages 20–22 (external evaluation to viva examination)." />
          <div className="grid gap-3 px-5 py-4 md:grid-cols-2">
            <Field label="Case">
              <select className={inputCls} value={selectedCase} onChange={(e) => setCaseId(e.target.value)}>
                {eligible.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title} (stage {stageOrder(c.currentStageId)})</option>)}
                {eligible.length === 0 ? <option value="">No case is at the viva stages yet</option> : null}
              </select>
            </Field>
            <Field label="Date and time (Pakistan time)" hint="Pakistan time (PKT). Check AM/PM in the picker — 12:16 AM is just after midnight, 12:16 PM is midday.">
              <input className={inputCls} type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} />
            </Field>
            <Field label="Mode">
              <select className={inputCls} value={mode} onChange={(e) => setMode(e.target.value)}>
                <option value="in_person">In person</option>
                <option value="online">Online</option>
                <option value="hybrid">Hybrid</option>
              </select>
            </Field>
            <Field label={mode === "online" ? "Meeting link" : "Venue"}>
              <input className={inputCls} value={venue} onChange={(e) => setVenue(e.target.value)}
                placeholder={mode === "online" ? "https://…" : "e.g. Seminar Room, Department of Mathematics"} />
            </Field>
            <Field label="Panel members (guest names, comma separated)" hint="Account holders on the case are notified automatically.">
              <input className={inputCls} value={panelNames} onChange={(e) => setPanelNames(e.target.value)} placeholder="Prof. …, Dr. …" />
            </Field>
          </div>
          <div className="px-5 pb-4">
            <Btn disabled={!selectedCase || !when || busy === "schedule"}
              onClick={() => void act("schedule", () => api.scheduleViva({
                case_id: selectedCase, scheduled_at: pktLocalToIso(when), mode,
                venue: venue || undefined,
                panel_user_ids: [], panel_names: panelNames.split(",").map((s) => s.trim()).filter(Boolean),
              }), "Viva scheduled. Student, supervisor and panel were notified in-app.")}>
              {busy === "schedule" ? "Scheduling…" : "Schedule viva"}
            </Btn>
          </div>
        </Card>
      ) : null}

      <Card className="mt-5">
        <CardHeader title="Viva schedules" sub={vivas.length ? `${vivas.length} schedule(s)` : undefined} />
        <ul className="divide-y divide-slate-100 px-5">
          {vivas.map((v) => {
            const r = results[v.id] ?? { outcome: "pass", remarks: "", corrections: "" };
            return (
              <li key={v.id} className="py-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <Link href={`/cases/${v.case_id}`} className="text-sm font-medium text-navy-900 hover:text-emerald-700">
                      {v.case_ref ?? "Case"} — {v.case_title ?? ""}
                    </Link>
                    <p className="text-xs text-muted">
                      {formatPkt(v.scheduled_at)} · {v.mode.replace(/_/g, " ")}
                      {v.venue ? ` · ${v.venue}` : ""}
                      {v.panel.length ? ` · Panel: ${v.panel.map((p) => p.name).join(", ")}` : ""}
                    </p>
                  </div>
                  <Badge tone={v.status === "held" ? "green" : v.status === "cancelled" ? "red" : "amber"}>{v.status}</Badge>
                </div>
                {v.result ? (
                  <div className="mt-2 flex flex-wrap items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-sm text-navy-900">
                    <span>Result: <strong>{v.result.outcome.replace(/_/g, " ")}</strong>
                      {v.result.remarks ? ` — ${v.result.remarks}` : ""}
                      {v.result.corrections_required ? ` · Corrections: ${v.result.corrections_required}` : ""}</span>
                    <SealBadge configured={v.result.seal_configured} sealed={v.result.sealed}
                      verified={verified[v.result.id] ?? null} />
                    {isStaff && v.result.sealed ? (
                      <Btn variant="ghost" disabled={busy === `verify-${v.id}`}
                        onClick={() => void act(`verify-${v.id}`, async () => {
                          const out = await api.verifyVivaSeal(v.result!.id);
                          setVerified({ ...verified, [v.result!.id]: out.valid ?? false });
                          setMsg(out.note);
                        }, "")}>
                        Verify seal
                      </Btn>
                    ) : null}
                  </div>
                ) : null}
                {canSchedule && v.status === "scheduled" ? (
                  <div className="mt-3 space-y-3">
                    <div className="grid gap-3 md:grid-cols-3">
                      <Field label="Viva result (human decision)">
                        <select className={inputCls} value={r.outcome}
                          onChange={(e) => setResults({ ...results, [v.id]: { ...r, outcome: e.target.value } })}>
                          <option value="pass">Pass</option>
                          <option value="pass_with_corrections">Pass with corrections</option>
                          <option value="re_viva">Re-viva required</option>
                          <option value="fail">Fail</option>
                        </select>
                      </Field>
                      <Field label="Remarks">
                        <input className={inputCls} value={r.remarks} placeholder="Panel remarks…"
                          onChange={(e) => setResults({ ...results, [v.id]: { ...r, remarks: e.target.value } })} />
                      </Field>
                      <Field label="Corrections required (if any)">
                        <input className={inputCls} value={r.corrections} placeholder="What must be corrected…"
                          onChange={(e) => setResults({ ...results, [v.id]: { ...r, corrections: e.target.value } })} />
                      </Field>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Btn disabled={busy === v.id}
                        onClick={() => void act(v.id, () => api.recordVivaResult(v.id, r.outcome, r.remarks, r.corrections),
                          "Viva result recorded, sealed (tamper-evidence) and the case stage updated.")}>
                        Record result
                      </Btn>
                      <Btn variant="secondary" disabled={busy === `re-${v.id}`}
                        onClick={() => {
                          const next = window.prompt("New date and time, Pakistan time, 24-hour (YYYY-MM-DDTHH:MM; 00:16 = 12:16 AM):") ?? "";
                          const reason = next ? (window.prompt("Reason for rescheduling (required):") ?? "") : "";
                          if (next && reason.trim()) void act(`re-${v.id}`,
                            () => api.rescheduleViva(v.id, pktLocalToIso(next), reason.trim()),
                            "Viva rescheduled; parties notified.");
                        }}>
                        Reschedule…
                      </Btn>
                      <Btn variant="ghost" disabled={busy === `cx-${v.id}`}
                        onClick={() => {
                          const reason = window.prompt("Reason for cancelling (required, audit-logged):") ?? "";
                          if (reason.trim()) void act(`cx-${v.id}`, () => api.cancelViva(v.id, reason.trim()), "Viva cancelled; parties notified.");
                        }}>
                        Cancel…
                      </Btn>
                    </div>
                  </div>
                ) : null}
              </li>
            );
          })}
          {!loading && vivas.length === 0 ? (
            <li className="py-4"><Empty title="No viva schedules yet" sub="Vivas appear here once scheduled for cases at the examination stages." /></li>
          ) : null}
        </ul>
      </Card>
      <p className="mt-3 text-xs text-muted">The seal is tamper-evidence (HMAC) that detects later changes to a recorded result — it is not a legal signature.</p>
    </>
  );
}

/* ---------------- Submissions ---------------- */
const KIND_CATEGORY: Record<string, string> = {
  synopsis: "synopsis", thesis_draft: "thesis", thesis_final: "thesis",
  corrected_thesis: "thesis", similarity_report: "similarity_report",
};

export function SubmissionsLive({ synopsisOnly = false }: { synopsisOnly?: boolean }) {
  const store = useStore();
  const cases = visibleCases(store);
  const roles = store.user?.roles?.length ? store.user.roles : [store.user?.role ?? ""];
  const canReview = roles.some((r) => ["supervisor", "co_supervisor", "coordinator", "hod", "dean", "basr_director", "university_admin", "super_admin"].includes(r));
  const [subs, setSubs] = useState<SubmissionOut[]>([]);
  const [docs, setDocs] = useState<{ id: string; file_name: string; category: string; version: number }[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [caseId, setCaseId] = useState("");
  const [kind, setKind] = useState(synopsisOnly ? "synopsis" : "synopsis");
  const [documentId, setDocumentId] = useState("");
  const [notes, setNotes] = useState<Record<string, string>>({});

  const selectedCase = caseId || cases[0]?.id || "";
  const load = useCallback(async () => {
    setLoading(true);
    try { setSubs(await api.listSubmissions().catch(() => [])); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    if (!selectedCase) { setDocs([]); return; }
    api.listDocuments(selectedCase).then(setDocs).catch(() => setDocs([]));
  }, [selectedCase]);

  const act = async (key: string, fn: () => Promise<unknown>, ok: string) => {
    setBusy(key); setMsg("");
    try { await fn(); setMsg(ok); await load(); await store.syncLiveData(); }
    catch (e) { setMsg(err(e)); }
    finally { setBusy(""); }
  };

  const kinds = synopsisOnly ? ["synopsis"] : Object.keys(KIND_CATEGORY);
  const matchingDocs = docs.filter((d) => d.category === KIND_CATEGORY[kind]);
  const selectedDoc = documentId || matchingDocs[0]?.id || "";
  const shown = synopsisOnly ? subs.filter((s) => s.kind === "synopsis") : subs;

  return (
    <>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">
        {synopsisOnly ? "Synopsis Proposals" : "Thesis Submissions"}
      </h1>
      <p className="mt-1 text-sm text-muted">
        Submit an uploaded document for review. Each submission is a new version — earlier versions are kept.
        Accepted submissions satisfy the workflow document gates.
      </p>
      <Notice msg={msg} />
      {loading ? <Loading label="Loading submissions…" /> : null}

      <Card className="mt-5">
        <CardHeader title="New submission" sub="Upload the file first in the Document Center, then submit it here." />
        <div className="grid gap-3 px-5 py-4 md:grid-cols-3">
          <Field label="Case">
            <select className={inputCls} value={selectedCase} onChange={(e) => { setCaseId(e.target.value); setDocumentId(""); }}>
              {cases.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title}</option>)}
              {cases.length === 0 ? <option value="">No cases visible yet</option> : null}
            </select>
          </Field>
          <Field label="Submission type">
            <select className={inputCls} value={kind} onChange={(e) => { setKind(e.target.value); setDocumentId(""); }}>
              {kinds.map((k) => <option key={k} value={k}>{k.replace(/_/g, " ")}</option>)}
            </select>
          </Field>
          <Field label={`Document (category: ${KIND_CATEGORY[kind]})`}>
            <select className={inputCls} value={selectedDoc} onChange={(e) => setDocumentId(e.target.value)}>
              {matchingDocs.map((d) => <option key={d.id} value={d.id}>{d.file_name} (v{d.version})</option>)}
              {matchingDocs.length === 0 ? <option value="">No uploaded document in this category for the case</option> : null}
            </select>
          </Field>
        </div>
        <div className="flex flex-wrap gap-2 px-5 pb-4">
          <Btn disabled={!selectedCase || !selectedDoc || busy === "submit"}
            onClick={() => void act("submit", () => api.createSubmission(selectedCase, kind, selectedDoc),
              "Submission recorded as a new version. Reviewers were notified in-app.")}>
            {busy === "submit" ? "Submitting…" : "Submit for review"}
          </Btn>
          <Link href="/documents" className="inline-flex items-center rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-navy-900 hover:bg-slate-50">
            Upload a document
          </Link>
        </div>
      </Card>

      <Card className="mt-5">
        <CardHeader title="Submissions" sub={shown.length ? `${shown.length} submission(s)` : undefined} />
        <ul className="divide-y divide-slate-100 px-5">
          {shown.map((s) => (
            <li key={s.id} className="py-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-medium text-navy-900">
                    {s.case_ref ?? "Case"} · {s.kind.replace(/_/g, " ")} · version {s.version}
                  </p>
                  <p className="text-xs text-muted">
                    {s.file_name ?? "Document"}{s.submitted_by_name ? ` · by ${s.submitted_by_name}` : ""}
                    {s.submitted_at ? ` · ${s.submitted_at.slice(0, 10)}` : ""}
                    {s.reviewed_by_name ? ` · reviewed by ${s.reviewed_by_name}` : ""}
                  </p>
                  {s.review_comment ? <p className="mt-1 text-sm text-muted">Review: {s.review_comment}</p> : null}
                </div>
                <Badge tone={s.status === "accepted" ? "green" : s.status === "returned" ? "red" : "amber"}>{s.status}</Badge>
              </div>
              {canReview && s.status === "submitted" ? (
                <div className="mt-3 flex flex-wrap items-end gap-2">
                  <div className="min-w-[220px] flex-1">
                    <Field label="Review comment (required to return)">
                      <input className={inputCls} value={notes[s.id] ?? ""} placeholder="Reviewer remarks…"
                        onChange={(e) => setNotes({ ...notes, [s.id]: e.target.value })} />
                    </Field>
                  </div>
                  <Btn disabled={busy === s.id}
                    onClick={() => void act(s.id, () => api.reviewSubmission(s.id, "accept", notes[s.id] ?? ""),
                      "Submission accepted. It now satisfies its workflow document gate.")}>
                    Accept
                  </Btn>
                  <Btn variant="danger" disabled={busy === s.id}
                    onClick={() => void act(s.id, () => api.reviewSubmission(s.id, "return", notes[s.id] ?? ""),
                      "Submission returned with remarks. The student can resubmit a new version.")}>
                    Return
                  </Btn>
                </div>
              ) : null}
            </li>
          ))}
          {!loading && shown.length === 0 ? (
            <li className="py-4"><Empty title="No submissions yet" sub="Submissions you can see will appear here with their version and review status." /></li>
          ) : null}
        </ul>
      </Card>
    </>
  );
}

/* ---------------- BASR meetings ---------------- */
export function BasrMeetingsLive() {
  const store = useStore();
  const cases = visibleCases(store);
  const roles = store.user?.roles?.length ? store.user.roles : [store.user?.role ?? ""];
  const canManage = roles.some((r) => ["basr_director", "university_admin", "super_admin"].includes(r));
  const [meetings, setMeetings] = useState<Awaited<ReturnType<typeof api.listBasrMeetings>>>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [date, setDate] = useState("");
  const [venue, setVenue] = useState("");
  const [chair, setChair] = useState("");
  const [agendaCase, setAgendaCase] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    setLoading(true);
    try { setMeetings(await api.listBasrMeetings().catch(() => [])); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const act = async (key: string, fn: () => Promise<unknown>, ok: string) => {
    setBusy(key); setMsg("");
    try { await fn(); setMsg(ok); await load(); }
    catch (e) { setMsg(err(e)); }
    finally { setBusy(""); }
  };

  const queueCases = cases.filter((c) => [8, 9, 10].includes(stageOrder(c.currentStageId)));

  return (
    <>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">BASR Meetings</h1>
      <p className="mt-1 text-sm text-muted">Board of Advanced Studies and Research meetings and their agendas. Decisions are recorded in the BASR workspace against a meeting.</p>
      <Notice msg={msg} />
      {loading ? <Loading label="Loading meetings…" /> : null}

      {canManage ? (
        <Card className="mt-5">
          <CardHeader title="Schedule a meeting" />
          <div className="grid gap-3 px-5 py-4 md:grid-cols-3">
            <Field label="Meeting date">
              <input className={inputCls} type="date" value={date} onChange={(e) => setDate(e.target.value)} />
            </Field>
            <Field label="Venue">
              <input className={inputCls} value={venue} onChange={(e) => setVenue(e.target.value)} placeholder="e.g. BASR Committee Room" />
            </Field>
            <Field label="Chairperson">
              <input className={inputCls} value={chair} onChange={(e) => setChair(e.target.value)} placeholder="Name" />
            </Field>
          </div>
          <div className="px-5 pb-4">
            <Btn disabled={!date || busy === "create"}
              onClick={() => void act("create", () => api.createBasrMeeting(date, venue, chair), "BASR meeting scheduled.")}>
              {busy === "create" ? "Scheduling…" : "Schedule meeting"}
            </Btn>
          </div>
        </Card>
      ) : null}

      <div className="mt-5 space-y-4">
        {meetings.map((m) => (
          <Card key={m.id}>
            <CardHeader title={`${m.meeting_ref} — ${m.meeting_date}`}
              sub={[m.venue, m.chairperson ? `Chair: ${m.chairperson}` : ""].filter(Boolean).join(" · ") || undefined}
              action={<Badge tone={m.status === "held" ? "green" : m.status === "cancelled" ? "red" : "amber"}>{m.status}</Badge>} />
            <ul className="divide-y divide-slate-100 px-5">
              {m.agenda.map((a) => (
                <li key={a.id} className="flex flex-wrap justify-between gap-2 py-2.5 text-sm">
                  <span><span className="font-medium text-navy-900">{a.agenda_no}. {a.case_ref ?? "Case"}</span>
                    <span className="text-muted"> — {a.case_title ?? ""} · {a.item_type.replace(/_/g, " ")}</span></span>
                  <Badge>{a.status}</Badge>
                </li>
              ))}
              {m.agenda.length === 0 ? <li className="py-3 text-sm text-muted">No agenda items yet.</li> : null}
            </ul>
            {canManage && m.status === "scheduled" ? (
              <div className="flex flex-wrap items-end gap-2 px-5 pb-4">
                <div className="min-w-[240px] flex-1">
                  <Field label="Add case to agenda (BASR stages 8–10)">
                    <select className={inputCls} value={agendaCase[m.id] || queueCases[0]?.id || ""}
                      onChange={(e) => setAgendaCase({ ...agendaCase, [m.id]: e.target.value })}>
                      {queueCases.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title}</option>)}
                      {queueCases.length === 0 ? <option value="">No case is waiting for BASR</option> : null}
                    </select>
                  </Field>
                </div>
                <Btn variant="secondary" disabled={busy === `ag-${m.id}` || !(agendaCase[m.id] || queueCases[0]?.id)}
                  onClick={() => void act(`ag-${m.id}`,
                    () => api.addBasrAgenda(m.id, agendaCase[m.id] || queueCases[0].id, "synopsis"),
                    "Case added to the agenda.")}>
                  Add to agenda
                </Btn>
                <Btn variant="ghost" disabled={busy === `held-${m.id}`}
                  onClick={() => void act(`held-${m.id}`, () => api.setBasrMeetingStatus(m.id, "held"), "Meeting marked held.")}>
                  Mark held
                </Btn>
                <Btn variant="ghost" disabled={busy === `cx-${m.id}`}
                  onClick={() => void act(`cx-${m.id}`, () => api.setBasrMeetingStatus(m.id, "cancelled"), "Meeting cancelled.")}>
                  Cancel
                </Btn>
              </div>
            ) : null}
          </Card>
        ))}
        {!loading && meetings.length === 0 ? (
          <Empty title="No BASR meetings yet" sub={canManage ? "Schedule the first meeting above, then add waiting cases to its agenda." : "Meetings will appear here once the BASR Director schedules them."} />
        ) : null}
      </div>
    </>
  );
}
