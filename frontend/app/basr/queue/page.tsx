"use client";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import { useStore, can, stageOf } from "@/lib/store";
import { DEPARTMENTS } from "@/lib/catalog";
import { isLiveBackend } from "@/lib/api-client";
import { Card, Btn, Badge, Field, inputCls, Empty, Denied } from "@/components/ui";
import { Gavel, Search, Save, X } from "lucide-react";

const DECISIONS = [
  { value: "approved", label: "Approved" },
  { value: "approved_with_conditions", label: "Approved with conditions" },
  { value: "revision_required", label: "Revision required" },
  { value: "deferred", label: "Deferred" },
  { value: "rejected", label: "Rejected" },
] as const;

const PAGE_SIZE = 10;

export default function BasrQueuePage() {
  const store = useStore();
  const isBasr = can(store, "basr_decide");
  const [q, setQ] = useState("");
  const [dept, setDept] = useState("all");
  const [sort, setSort] = useState<"pending-desc" | "pending-asc" | "title" | "stage">("pending-desc");
  const [page, setPage] = useState(1);
  const [view, setView] = useState("all");
  const [reviewId, setReviewId] = useState<string | null>(null);
  const [decision, setDecision] = useState("");
  const [remarks, setRemarks] = useState("");
  const [conditions, setConditions] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [msg, setMsg] = useState("");

  const queue = useMemo(() => {
    let list = isLiveBackend
      ? store.cases.filter((c) => store.liveBasrQueueRefs.includes(c.caseRef))
      : store.cases.filter((c) => c.caseRef.startsWith(store.tenantId === "gu-tenant-001" ? "TT-GU-" : "TT-DU-") && ["stage-08", "stage-09", "stage-10"].includes(c.currentStageId));
    if (view === "urgent") list = list.filter((c) => (stageOf(store, c.currentStageId)?.slaDays ?? 0) >= 21);
    if (view === "synopsis") list = list.filter((c) => c.currentStageId === "stage-08");
    if (dept !== "all") list = list.filter((c) => c.departmentId === dept);
    if (q) list = list.filter((c) => (c.title + c.caseRef + c.studentName + c.registrationNo + c.supervisorName).toLowerCase().includes(q.toLowerCase()));
    const pending = (c: (typeof list)[number]) => c.stageEnteredAt
      ? Math.max(0, Math.floor((Date.now() - new Date(c.stageEnteredAt).getTime()) / 86400000))
      : Math.max(0, (stageOf(store, c.currentStageId)?.slaDays ?? 0) - 3);
    return [...list].sort((a, b) =>
      sort === "pending-desc" ? pending(b) - pending(a) : sort === "pending-asc" ? pending(a) - pending(b) :
      sort === "title" ? a.title.localeCompare(b.title) : (stageOf(store, a.currentStageId)?.order ?? 0) - (stageOf(store, b.currentStageId)?.order ?? 0));
  }, [store, q, dept, sort, view]);

  const pages = Math.max(1, Math.ceil(queue.length / PAGE_SIZE));
  const shown = queue.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const reviewCase = reviewId ? store.cases.find((c) => c.id === reviewId) : null;
  const prevDecisions = reviewCase ? store.basrDecisions.filter((d) => d.caseId === reviewCase.id) : [];
  const reviewDocs = reviewCase ? store.documents.filter((d) => d.caseId === reviewCase.id) : [];
  const reviewSubs = reviewCase
    ? (store.live
        ? store.liveSubmissions.filter((s) => s.case_id === reviewCase.id)
            .map((s) => ({ id: s.id, kind: s.kind, status: s.status }))
        : store.submissions.filter((s) => s.caseId === reviewCase.id))
    : [];

  // Persisted comments for the case under review (live mode).
  useEffect(() => {
    if (reviewId && store.live) void store.loadCaseComments(reviewId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reviewId]);

  const submitDecision = async () => {
    if (!reviewCase || !decision) return;
    if (!isBasr) { store.deny("basr_decide", "Only the BASR Director records BASR decisions.", reviewCase.caseRef); setMsg("Permission denied: only the BASR Director can record decisions."); return; }
    if (!confirm) { setMsg("Please confirm the decision with the checkbox — BASR decisions are human-only and recorded with your name."); return; }
    if (store.live) {
      setBusy(true);
      const r = await store.recordDecisionLive(reviewCase.id, decision, remarks, conditions);
      setBusy(false);
      if (!r.ok) { setMsg(r.error ?? "Could not record the decision."); return; }
      setMsg(`Decision recorded for ${r.decision?.caseRef}: ${decision.replace(/_/g, " ")} — reference ${r.decision?.approvalRef}. The queue has been refreshed from the live database.`);
    } else {
      const rec = store.recordDecision(reviewCase.id, decision, remarks);
      if (rec) setMsg(`Decision recorded for ${rec.caseRef}: ${decision.replace(/_/g, " ")} — reference ${rec.approvalRef}.`);
    }
    setReviewId(null); setDecision(""); setRemarks(""); setConditions(""); setConfirm(false);
  };

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Approval Queue</h1>
      <p className="mt-1 text-sm text-muted">Every case awaiting a BASR decision — with pending duration, required action and priority. Decisions are human-only; there is no auto-approve path.</p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}
      {!isBasr ? <div className="mt-4"><Denied action="Record a BASR decision (BASR Director only)" /></div> : null}

      <Card className="mt-5 p-4">
        <div className="grid gap-3 md:grid-cols-4">
          <Field label="Search">
            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted" />
              <input className={`${inputCls} pl-9`} value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="Student, ref, title, supervisor…" />
            </div>
          </Field>
          <Field label="Department">
            <select className={inputCls} value={dept} onChange={(e) => { setDept(e.target.value); setPage(1); }}>
              <option value="all">All departments</option>
              {DEPARTMENTS.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </Field>
          <Field label="Sort">
            <select className={inputCls} value={sort} onChange={(e) => setSort(e.target.value as typeof sort)}>
              <option value="pending-desc">Pending: longest first</option>
              <option value="pending-asc">Pending: shortest first</option>
              <option value="title">Title A–Z</option>
              <option value="stage">Stage order</option>
            </select>
          </Field>
          <Field label="Saved view">
            <select className={inputCls} value={view} onChange={(e) => { setView(e.target.value); setPage(1); }}>
              <option value="all">All queue items</option>
              <option value="urgent">Urgent (SLA ≥ 21 days)</option>
              <option value="synopsis">Synopsis stage only</option>
            </select>
          </Field>
        </div>
      </Card>

      {shown.length === 0 ? (
        <div className="mt-4"><Empty title="Approval queue is empty" sub="No cases are in BASR stages (8–10) for the current filters and tenant." /></div>
      ) : (
        <Card className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[960px] text-left text-sm">
            <thead>
              <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                <th className="px-5 py-3 font-semibold">Student / Reg no</th><th className="px-5 py-3 font-semibold">Department</th><th className="px-5 py-3 font-semibold">Title / Supervisor</th><th className="px-5 py-3 font-semibold">Meeting date</th><th className="px-5 py-3 font-semibold">Stage</th><th className="px-5 py-3 font-semibold">Pending</th><th className="px-5 py-3 font-semibold">Required action</th><th className="px-5 py-3 font-semibold">Priority</th><th className="px-5 py-3 font-semibold">Row actions</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((c) => {
                const st = stageOf(store, c.currentStageId);
                const pending = c.stageEnteredAt
                  ? Math.max(0, Math.floor((Date.now() - new Date(c.stageEnteredAt).getTime()) / 86400000))
                  : 0;
                const priority = pending > 14 ? "High" : pending > 7 ? "Medium" : "Low";
                return (
                  <tr key={c.id} className="border-b border-line last:border-0 hover:bg-paper">
                    <td className="px-5 py-3"><span className="font-medium text-navy-900">{c.studentName}</span><span className="tnum block text-xs text-muted">{c.registrationNo}</span></td>
                    <td className="px-5 py-3">{c.departmentName ?? DEPARTMENTS.find((d) => d.id === c.departmentId)?.name ?? c.researchArea}</td>
                    <td className="px-5 py-3"><span className="font-medium text-navy-900">{c.title}</span><span className="block text-xs text-muted">{c.supervisorName}</span></td>
                    <td className="tnum px-5 py-3">{c.stageEnteredAt ? c.stageEnteredAt.slice(0, 10) : "—"}</td>
                    <td className="px-5 py-3"><Badge tone="indigo">Stage {st?.order}: {st?.name}</Badge></td>
                    <td className="tnum px-5 py-3 font-semibold text-navy-900">{pending} days</td>
                    <td className="px-5 py-3">BASR decision</td>
                    <td className="px-5 py-3"><Badge tone={priority === "High" ? "red" : priority === "Medium" ? "amber" : "slate"}>{priority}</Badge></td>
                    <td className="px-5 py-3">
                      <div className="flex gap-2">
                        <Btn variant="secondary" onClick={() => { setReviewId(c.id); setDecision(""); setRemarks(""); setConfirm(false); }}>Review</Btn>
                        <Link href={`/cases/${c.id}`} className="rounded-lg border border-line bg-white px-3 py-2 text-sm font-medium text-navy-900 hover:bg-paper">Open case</Link>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}
      <div className="mt-4 flex items-center justify-between text-sm">
        <span className="text-muted">Page {page} of {pages} · {queue.length} in queue</span>
        <div className="flex gap-2">
          <Btn variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Btn>
          <Btn variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Btn>
        </div>
      </div>

      {reviewCase ? (
        <Card className="mt-6">
          <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
            <div>
              <h2 className="text-[20px] font-semibold text-navy-900">Proposal review — {reviewCase.caseRef}</h2>
              <p className="text-sm text-muted">{reviewCase.title} · {reviewCase.caseRef}</p>
            </div>
            <button onClick={() => setReviewId(null)} className="rounded-lg border border-line p-2 text-ink hover:bg-paper" aria-label="Close review"><X className="h-4 w-4" /></button>
          </div>
          <div className="grid gap-6 px-5 py-4 lg:grid-cols-2">
            <div className="space-y-4 text-sm">
              <div><p className="font-semibold text-navy-900">Student</p><p className="text-muted">{reviewCase.studentName} ({reviewCase.registrationNo}) · {reviewCase.researchArea}</p></div>
              <div><p className="font-semibold text-navy-900">Supervisor</p><p className="text-muted">{reviewCase.supervisorName}</p></div>
              <div><p className="font-semibold text-navy-900">Synopsis preview</p><p className="text-muted">“{reviewCase.title}” — {reviewSubs.some((s) => s.kind === "synopsis") ? "a synopsis submission is on record for this case (see checklist below)" : "no synopsis submission is on record yet"}. The document itself is in the Document Center.</p></div>
              <div><p className="font-semibold text-navy-900">Department recommendation</p><p className="text-muted">See the case Activity tab for the recorded stage history and comments. Nothing is assumed here — only recorded events are shown there.</p></div>
              <div>
                <p className="font-semibold text-navy-900">Documents checklist</p>
                <ul className="mt-1 list-disc pl-5 text-muted">
                  {reviewDocs.length ? reviewDocs.map((d) => <li key={d.id}>{d.name} (v{d.version}, {d.status.replace("_", " ")})</li>) : <li>No documents uploaded for this case yet.</li>}
                  {reviewSubs.map((s) => <li key={s.id}>Submission: {s.kind.replace("_", " ")} — {s.status.replace("_", " ")}</li>)}
                </ul>
              </div>
              <div>
                <p className="font-semibold text-navy-900">Previous decisions</p>
                {prevDecisions.length ? prevDecisions.map((d) => <p key={d.id} className="text-muted">{d.decision.replace(/_/g, " ")} ({d.approvalRef}, {d.date}) — {d.remarks}</p>) : <p className="text-muted">No previous BASR decision on record for this case.</p>}
              </div>
              <div>
                <p className="font-semibold text-navy-900">Comments</p>
                {store.comments.filter((x) => x.caseId === reviewCase.id).map((cm) => <p key={cm.id} className="text-muted">{cm.by}: {cm.text}</p>)}
                {store.comments.filter((x) => x.caseId === reviewCase.id).length === 0 ? <p className="text-muted">No comments on this case yet.</p> : null}
              </div>
            </div>
            <div>
              <p className="font-semibold text-navy-900">Decision panel</p>
              <p className="mt-1 text-sm text-muted">Human decision only. {store.live ? "Recording writes to the live database, moves the case per the outcome, and notifies the student and supervisor in-app." : "Demo mode records locally only."}</p>
              <div className="mt-3 space-y-3">
                <Field label="Decision">
                  <select className={inputCls} value={decision} onChange={(e) => setDecision(e.target.value)}>
                    <option value="">Choose a decision…</option>
                    {DECISIONS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
                  </select>
                </Field>
                <Field label="Remarks"><textarea className={inputCls} rows={3} value={remarks} onChange={(e) => setRemarks(e.target.value)} placeholder="Remarks recorded with the decision…" /></Field>
                {decision === "approved_with_conditions" ? (
                  <Field label="Conditions (required)"><textarea className={inputCls} rows={3} value={conditions} onChange={(e) => setConditions(e.target.value)} placeholder="Conditions the scholar must meet…" /></Field>
                ) : null}
                <label className="flex items-start gap-2 rounded-lg border border-line bg-paper px-4 py-3 text-sm text-navy-900">
                  <input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} className="mt-0.5 accent-emerald-700" />
                  <span>I confirm this decision is mine, made as BASR Director, and I understand it will be recorded with a generated reference number.</span>
                </label>
                <Btn disabled={busy} onClick={() => void submitDecision()}><Gavel className="h-4 w-4" /> {busy ? "Recording…" : "Record decision"}</Btn>
                <p className="flex items-center gap-1.5 text-xs text-muted"><Save className="h-3.5 w-3.5" /> Reference numbers are generated in sequence when a decision is recorded.</p>
              </div>
            </div>
          </div>
        </Card>
      ) : null}
    </Shell>
  );
}
