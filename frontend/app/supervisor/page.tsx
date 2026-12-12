"use client";
import { useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import { useStore, visibleCases, can } from "@/lib/store";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty, Denied } from "@/components/ui";
import { api, isLiveBackend } from "@/lib/api-client";
import { CheckCircle2, RotateCcw } from "lucide-react";

export default function SupervisorPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const roles = store.user?.roles ?? [store.user?.role ?? ""];
  const isSupervisor = roles.includes("supervisor") || roles.includes("co_supervisor");
  const pending = isLiveBackend
    ? store.liveSubmissions.filter((s) => s.status === "submitted").map((s) => ({
        id: s.id, kind: s.kind, title: s.file_name ?? s.kind, status: s.status,
        caseRef: s.case_ref ?? "", submittedAt: s.submitted_at ?? "", submittedBy: s.submitted_by_name ?? "",
      }))
    : store.submissions.filter((s) => cases.some((c) => c.id === s.caseId) && (s.status === "submitted" || s.status === "under_review"));
  const [note, setNote] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");

  const [busy, setBusy] = useState("");
  const review = async (id: string, status: "approved" | "revision_requested") => {
    if (isLiveBackend) {
      setBusy(id);
      try {
        await api.reviewSubmission(id, status === "approved" ? "accept" : "return", note[id] ?? "");
        await store.syncLiveData();
        setMsg(`Submission ${status === "approved" ? "accepted" : "returned with remarks"}. Reviewer, timestamp and note recorded in the live database.`);
      } catch (e) { setMsg(e instanceof Error ? e.message : "Could not review the submission."); }
      finally { setBusy(""); }
      return;
    }
    if (!can(store, "supervisor_review")) {
      store.deny("supervisor_review", `Role ${store.user?.roleLabel} cannot review submissions.`, store.submissions.find((s) => s.id === id)?.caseRef);
      setMsg("Permission denied: only a Supervisor or Co-Supervisor can review. The attempt was written to the audit log.");
      return;
    }
    store.reviewSubmission(id, status, note[id] ?? "");
    setMsg(`Submission ${status.replace("_", " ")}. Reviewer (${store.user?.name}), timestamp and note recorded.`);
  };

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Supervisor Workspace</h1>
      <p className="mt-1 text-sm text-muted">
        {isSupervisor ? `Assigned scholars for ${store.user?.name}.` : "Supervisors see only their assigned scholars. Your account does not have the supervisor role."}
      </p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}
      {!isSupervisor ? <div className="mt-4"><Denied action="Use the Supervisor Workspace (supervisor role only)" /></div> : null}

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Assigned scholars" sub={`${cases.length} case(s) assigned to you`} />
          <ul className="divide-y divide-slate-100 px-5">
            {cases.map((c) => (
              <li key={c.id} className="py-3">
                <Link href={`/cases/${c.id}`} className="text-sm font-medium text-navy-900 hover:text-emerald-700">{c.title}</Link>
                <p className="text-xs text-muted">{c.caseRef} · {c.studentName} ({c.registrationNo}) · {c.progressPercent}% · Stage: {store.stages.find((s) => s.id === c.currentStageId)?.name}</p>
                <p className="text-xs text-muted">Progress reports: {store.progressReports.filter((r) => r.caseId === c.id).length} · Meetings: {store.meetings.filter((m) => m.caseId === c.id).length}</p>
              </li>
            ))}
            {cases.length === 0 ? <li className="py-4"><Empty title="No assigned scholars" sub="No cases are assigned to you yet." /></li> : null}
          </ul>
        </Card>

        <Card>
          <CardHeader title="Pending reviews" sub={`${pending.length} submission(s) awaiting your review`} />
          <ul className="divide-y divide-slate-100 px-5">
            {pending.map((s) => (
              <li key={s.id} className="py-4">
                <p className="text-sm font-medium text-navy-900">{s.kind.replace("_", " ")} — {s.title} <Badge tone="amber">{s.status.replace("_", " ")}</Badge></p>
                <p className="text-xs text-muted">{s.caseRef} · Submitted {s.submittedAt.slice(0, 10)} by {s.submittedBy}</p>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <input className={`${inputCls} max-w-xs`} placeholder="Review note" value={note[s.id] ?? ""} onChange={(e) => setNote({ ...note, [s.id]: e.target.value })} />
                  <Btn variant="secondary" disabled={busy === s.id} onClick={() => review(s.id, "approved")}><CheckCircle2 className="h-4 w-4" /> Approve</Btn>
                  <Btn variant="secondary" disabled={busy === s.id} onClick={() => review(s.id, "revision_requested")}><RotateCcw className="h-4 w-4" /> Request revision</Btn>
                </div>
              </li>
            ))}
            {pending.length === 0 ? <li className="py-4"><Empty title="Nothing pending" sub="No submissions are waiting for review right now." /></li> : null}
          </ul>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Meeting records" sub="Meetings you recorded or that concern your scholars" />
        <ul className="divide-y divide-slate-100 px-5">
          {store.meetings.filter((m) => cases.some((c) => c.id === m.caseId)).map((m) => (
            <li key={m.id} className="py-3 text-sm">
              <span className="font-medium text-navy-900">{m.caseRef} — {m.date}</span>
              <span className="block text-slate-600">{m.notes}</span>
              <span className="text-xs text-slate-400">Recorded by {m.recordedBy}</span>
            </li>
          ))}
          {store.meetings.filter((m) => cases.some((c) => c.id === m.caseId)).length === 0 ? <li className="py-4 text-sm text-muted">No meeting records yet — record them from Progress Reports.</li> : null}
        </ul>
      </Card>
    </Shell>
  );
}
