"use client";
import { useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import { isLiveBackend } from "@/lib/api-client";
import { useStore, visibleCases } from "@/lib/store";
import { Card, CardHeader, Badge, Field, inputCls, Empty , LiveEmpty } from "@/components/ui";

export default function ProposalsPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const [filter, setFilter] = useState("all");
  const synopses = store.submissions.filter((s) => s.kind === "synopsis" && cases.some((c) => c.id === s.caseId));
  const list = synopses.filter((s) => filter === "all" || s.status === filter);

  if (isLiveBackend) {
    return (
      <Shell>
        <h1 className="text-[28px] leading-tight font-bold text-navy-900">Proposals</h1>
        <div className="mt-5"><LiveEmpty title="No submissions yet" sub="Synopsis and thesis submissions will appear here once they are created in the live system. Document upload is available in the Document Center." /></div>
      </Shell>
    );
  }
  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Proposals</h1>
      <p className="mt-1 text-sm text-muted">Synopsis proposals submitted through the Submission Center. Each proposal links to its case, its supervisor and its review state.</p>
      <Card className="mt-5">
        <CardHeader title="Synopsis proposals" sub={`${list.length} proposal(s) visible to you`}
          action={<select className="rounded-lg border border-line px-2 py-1.5 text-xs" value={filter} onChange={(e) => setFilter(e.target.value)}>
            <option value="all">All statuses</option><option value="submitted">Submitted</option><option value="under_review">Under review</option><option value="approved">Approved</option><option value="revision_requested">Revision requested</option>
          </select>} />
        <ul className="divide-y divide-slate-100 px-5">
          {list.map((s) => {
            const c = cases.find((x) => x.id === s.caseId);
            return (
              <li key={s.id} className="py-4">
                <p className="text-sm font-medium text-navy-900">{s.title} <Badge tone={s.status === "approved" ? "green" : s.status === "revision_requested" ? "red" : "amber"}>{s.status.replace("_", " ")}</Badge></p>
                <p className="text-xs text-muted">{s.caseRef} · Submitted {s.submittedAt.slice(0, 10)} by {s.submittedBy}{c ? ` · Supervisor: ${c.supervisorName}` : ""}{s.reviewer ? ` · Reviewed by ${s.reviewer}` : ""}</p>
                {c ? <Link href={`/cases/${c.id}`} className="mt-1 inline-block text-sm font-medium text-emerald-700 hover:underline">Open case</Link> : null}
              </li>
            );
          })}
          {list.length === 0 ? <li className="py-4"><Empty title="No proposals yet" sub="Submit a synopsis from the Submission Center — it will appear here." /></li> : null}
        </ul>
      </Card>
      <Card className="mt-4 p-5">
        <h2 className="text-[20px] font-semibold text-navy-900">How a proposal moves</h2>
        <p className="mt-1 text-sm text-muted">Synopsis submission moves the case to Stage 5 (Supervisor Review) and notifies the supervisor in-app (DEMO — NOT SENT). The supervisor approves or requests revision with reviewer, timestamp and document version recorded; an approved synopsis advances the case toward BASR submission.</p>
        <Link href="/submissions" className="mt-3 inline-block rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800">Go to Submission Center</Link>
      </Card>
    </Shell>
  );
}
