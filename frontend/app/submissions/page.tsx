"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { isLiveBackend } from "@/lib/api-client";
import { useStore, visibleCases, can } from "@/lib/store";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty, Denied , LiveEmpty } from "@/components/ui";
import { Send, CheckCircle2, RotateCcw } from "lucide-react";

export default function SubmissionsPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const [caseId, setCaseId] = useState(cases[0]?.id ?? "");
  const [kind, setKind] = useState<"synopsis" | "thesis_draft" | "final_thesis">("synopsis");
  const [title, setTitle] = useState("");
  const [msg, setMsg] = useState("");
  const [reviewNote, setReviewNote] = useState<Record<string, string>>({});

  const mySubs = store.submissions.filter((s) => cases.some((c) => c.id === s.caseId));
  const isStudent = store.user?.role === "student";

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const c = cases.find((x) => x.id === caseId);
    if (!c) return;
    if (!title.trim()) { setMsg("Enter a submission title."); return; }
    if (!can(store, "submit_case") && store.user?.role !== "student") {
      store.deny("submit_case", "Only the student role submits cases in demo mode.", c.caseRef);
      setMsg("Your role cannot submit. Switch to a student account (e.g. stu1) to submit.");
      return;
    }
    store.createSubmission({ caseId: c.id, caseRef: c.caseRef, kind, title: title.trim(), submittedBy: store.user?.name ?? "Demo user" });
    setMsg(`Submitted: ${kind.replace("_", " ")} for ${c.caseRef}. The case stage moved forward and the supervisor was notified in-app (DEMO — NOT SENT).`);
    setTitle("");
  };

  const review = (id: string, status: "approved" | "revision_requested") => {
    if (!can(store, "supervisor_review")) {
      store.deny("supervisor_review", `Role ${store.user?.roleLabel} cannot review submissions.`, mySubs.find((s) => s.id === id)?.caseRef);
      setMsg("Permission denied: only a Supervisor (or Co-Supervisor) can review submissions. The attempt was written to the audit log.");
      return;
    }
    store.reviewSubmission(id, status, reviewNote[id] ?? "");
    setMsg(`Submission marked ${status.replace("_", " ")}${reviewNote[id] ? ` — note: ${reviewNote[id]}` : ""}. Reviewer and timestamp recorded.`);
  };

  if (isLiveBackend) {
    return (
      <Shell>
        <h1 className="text-[28px] leading-tight font-bold text-navy-900">Thesis Submissions</h1>
        <div className="mt-5"><LiveEmpty title="No submissions yet" sub="Synopsis and thesis submissions will appear here once they are created in the live system. Document upload is available in the Document Center." /></div>
      </Shell>
    );
  }
  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Submission Center</h1>
      <p className="mt-1 text-sm text-muted">Submit a synopsis or thesis, and review submissions. A submission moves the case stage and notifies the supervisor in-app.</p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="New submission" sub={isStudent ? "Submit for your own case" : "Submitting as a non-student role is denied in demo mode"} />
          <form onSubmit={submit} className="space-y-4 px-5 py-4">
            <Field label="Case">
              <select className={inputCls} value={caseId} onChange={(e) => setCaseId(e.target.value)}>
                {cases.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title}</option>)}
              </select>
            </Field>
            <Field label="Type">
              <select className={inputCls} value={kind} onChange={(e) => setKind(e.target.value as typeof kind)}>
                <option value="synopsis">Synopsis</option>
                <option value="thesis_draft">Thesis draft</option>
                <option value="final_thesis">Final thesis</option>
              </select>
            </Field>
            <Field label="Title">
              <input className={inputCls} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Submission title" />
            </Field>
            <Btn type="submit"><Send className="h-4 w-4" /> Submit</Btn>
            {!isStudent ? <div className="mt-2"><Denied action="Submit a case (student role only in demo)" /></div> : null}
          </form>
        </Card>

        <Card>
          <CardHeader title="Submissions" sub={`${mySubs.length} submission(s) visible to you`} />
          <ul className="divide-y divide-slate-100 px-5">
            {mySubs.map((s) => (
              <li key={s.id} className="py-4">
                <p className="text-sm font-medium text-navy-900">{s.kind.replace("_", " ")} — {s.title} <Badge tone={s.status === "approved" ? "green" : s.status === "revision_requested" ? "red" : "amber"}>{s.status.replace("_", " ")}</Badge></p>
                <p className="text-xs text-muted">{s.caseRef} · Submitted {s.submittedAt.slice(0, 16).replace("T", " ")} by {s.submittedBy}{s.reviewer ? ` · Reviewed by ${s.reviewer} (${s.reviewedAt?.slice(0, 10)})` : ""}</p>
                {s.reviewNote ? <p className="mt-1 text-xs text-slate-600">Review note: {s.reviewNote}</p> : null}
                {(s.status === "submitted" || s.status === "under_review") ? (
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <input className={`${inputCls} max-w-xs`} placeholder="Review note (optional)" value={reviewNote[s.id] ?? ""} onChange={(e) => setReviewNote({ ...reviewNote, [s.id]: e.target.value })} />
                    <Btn variant="secondary" onClick={() => review(s.id, "approved")}><CheckCircle2 className="h-4 w-4" /> Approve</Btn>
                    <Btn variant="secondary" onClick={() => review(s.id, "revision_requested")}><RotateCcw className="h-4 w-4" /> Request revision</Btn>
                  </div>
                ) : null}
              </li>
            ))}
            {mySubs.length === 0 ? <li className="py-4"><Empty title="No submissions yet" sub="Submit a synopsis or thesis with the form." /></li> : null}
          </ul>
        </Card>
      </div>
    </Shell>
  );
}
