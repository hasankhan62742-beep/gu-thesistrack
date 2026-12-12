"use client";
import { useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import { useStore, visibleCases } from "@/lib/store";
import JourneyTimeline from "@/components/JourneyTimeline";
import { Card, CardHeader, Field, inputCls, Empty, Loading } from "@/components/ui";

export default function JourneyPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const [caseIdRaw, setCaseId] = useState("");
  const caseId = caseIdRaw || cases[0]?.id || "";
  const c = cases.find((x) => x.id === caseId);

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Research Pipeline — the Research Journey</h1>
      <p className="mt-1 text-sm text-muted">
        The signature 18-stage journey — Registration to Degree Processing. It is a condensed milestone
        presentation of the same 28-stage workflow engine; every milestone maps onto its underlying stages,
        owners, deadlines and required documents. Nothing in the engine was changed or removed.
      </p>
      <Card className="mt-5 p-4">
        <Field label="Choose a case to view its journey">
          <select className={inputCls} value={caseId} onChange={(e) => setCaseId(e.target.value)}>
            {cases.map((x) => <option key={x.id} value={x.id}>{x.caseRef} — {x.title}</option>)}
          </select>
        </Field>
      </Card>
      {c ? (
        <Card className="mt-4">
          <CardHeader title={`${c.caseRef} — ${c.title}`} sub={`${c.studentName} (${c.registrationNo}) · Supervisor: ${c.supervisorName} · ${c.progressPercent}% complete`}
            action={<Link href={`/cases/${c.id}`} className="text-sm font-medium text-emerald-700 hover:underline">Open case detail</Link>} />
          <div className="px-5 py-4"><JourneyTimeline c={c} /></div>
        </Card>
      ) : (
        <div className="mt-4">{store.syncing ? <Loading label="Loading cases…" /> : <Empty title="No cases visible" sub="No cases are visible to this role in this tenant." />}</div>
      )}
    </Shell>
  );
}
