"use client";
import { useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import { isLiveBackend } from "@/lib/api-client";
import { useStore, visibleCases, can } from "@/lib/store";
import { EXAMINER_ASSIGNMENTS } from "@/lib/seed";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty, Denied, LiveEmpty } from "@/components/ui";
import { UserCheck } from "lucide-react";

export default function ExaminerPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const isExaminer = store.user?.role === "external_examiner";
  const [form, setForm] = useState<Record<string, { recommendation: string; originality: number; methodology: number; presentation: number; comments: string }>>({});
  const [msg, setMsg] = useState("");

  const getForm = (caseId: string) => form[caseId] ?? { recommendation: "accept", originality: 7, methodology: 7, presentation: 7, comments: "" };
  const setF = (caseId: string, patch: Partial<ReturnType<typeof getForm>>) => setForm({ ...form, [caseId]: { ...getForm(caseId), ...patch } });

  const submitEval = (caseId: string) => {
    if (!can(store, "examiner_evaluate")) {
      const c = cases.find((x) => x.id === caseId);
      store.deny("examiner_evaluate", "Only the External Examiner role submits evaluations.", c?.caseRef);
      setMsg("Permission denied: only the External Examiner can submit an evaluation. The attempt was written to the audit log.");
      return;
    }
    const c = cases.find((x) => x.id === caseId);
    if (!c) return;
    const f = getForm(caseId);
    store.addEvaluation({ caseId: c.id, caseRef: c.caseRef, examiner: store.user?.name ?? "External Examiner (demo)", recommendation: f.recommendation, originality: f.originality, methodology: f.methodology, presentation: f.presentation, comments: f.comments });
    setMsg(`Evaluation submitted for ${c.caseRef}: ${f.recommendation}. Scores and comments recorded.`);
  };

  if (isLiveBackend) {
    return (
      <Shell>
        <h1 className="text-[28px] leading-tight font-bold text-navy-900">Examiner Workspace</h1>
        <div className="mt-5"><LiveEmpty title="No records yet" sub="Examiner assignments will appear here once theses are sent for external evaluation in the live system." /></div>
      </Shell>
    );
  }
  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Examiner Workspace</h1>
      <p className="mt-1 text-sm text-muted">
        {isExaminer ? "Your assigned cases only — other cases are hidden from the examiner role." : "External examiners see only their assigned cases. Switch to the examiner account to use this workspace."}
      </p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}
      {!isExaminer ? <div className="mt-4"><Denied action="Use the Examiner Workspace (external examiner only)" /></div> : null}

      <Card className="mt-5">
        <CardHeader title="Assigned cases" sub={`${cases.length} assigned case(s) · seed assignments: ${EXAMINER_ASSIGNMENTS.map((a) => a.caseId).join(", ")}`} />
        <ul className="divide-y divide-slate-100 px-5">
          {cases.map((c) => {
            const f = getForm(c.id);
            const existing = store.evaluations.filter((e) => e.caseId === c.id);
            return (
              <li key={c.id} className="py-5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <Link href={`/cases/${c.id}`} className="text-sm font-medium text-navy-900 hover:text-emerald-700">{c.title}</Link>
                    <p className="text-xs text-muted">{c.caseRef} · {c.studentName} · Stage: {store.stages.find((s) => s.id === c.currentStageId)?.name}</p>
                  </div>
                  <Badge tone="indigo">Assigned</Badge>
                </div>
                {existing.map((e) => (
                  <p key={e.id} className="mt-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                    Evaluation submitted {e.submittedAt.slice(0, 10)} by {e.examiner}: {e.recommendation} (originality {e.originality}/10, methodology {e.methodology}/10, presentation {e.presentation}/10){e.comments ? ` — ${e.comments}` : ""}
                  </p>
                ))}
                <div className="mt-3 grid gap-3 md:grid-cols-2">
                  <Field label="Recommendation">
                    <select className={inputCls} value={f.recommendation} onChange={(e) => setF(c.id, { recommendation: e.target.value })}>
                      <option value="accept">Accept</option>
                      <option value="accept_with_minor_corrections">Accept with minor corrections</option>
                      <option value="major_corrections_required">Major corrections required</option>
                      <option value="reject">Reject</option>
                    </select>
                  </Field>
                  <Field label="Comments">
                    <input className={inputCls} value={f.comments} onChange={(e) => setF(c.id, { comments: e.target.value })} placeholder="Evaluation comments…" />
                  </Field>
                  {(["originality", "methodology", "presentation"] as const).map((k) => (
                    <Field key={k} label={`${k[0].toUpperCase() + k.slice(1)} (0–10)`}>
                      <input className={inputCls} type="number" min={0} max={10} value={f[k]} onChange={(e) => setF(c.id, { [k]: Math.max(0, Math.min(10, Number(e.target.value))) } as Partial<ReturnType<typeof getForm>>)} />
                    </Field>
                  ))}
                </div>
                <Btn className="mt-3" onClick={() => submitEval(c.id)}><UserCheck className="h-4 w-4" /> Submit evaluation report</Btn>
              </li>
            );
          })}
          {cases.length === 0 ? <li className="py-4"><Empty title="No assigned cases" sub="This examiner has no assigned cases in the current tenant." /></li> : null}
        </ul>
      </Card>
    </Shell>
  );
}
