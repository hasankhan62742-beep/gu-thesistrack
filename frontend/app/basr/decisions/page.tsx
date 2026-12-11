"use client";
import Link from "next/link";
import Shell from "@/components/Shell";
import { useStore } from "@/lib/store";
import { Card, CardHeader, Badge, Empty } from "@/components/ui";
import { FileCheck2 } from "lucide-react";

export default function BasrDecisionsPage() {
  const store = useStore();
  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Decisions &amp; Minutes</h1>
      <p className="mt-1 text-sm text-muted">Every BASR decision on record — reference number, decision maker, remarks and the meeting it belongs to. Minutes are the recorded decision trail; no minutes are invented for meetings that have not happened.</p>
      <Card className="mt-5">
        <CardHeader title="Decisions" sub={`${store.basrDecisions.length} decision(s)`} />
        <ul className="divide-y divide-slate-100 px-5">
          {store.basrDecisions.map((d) => (
            <li key={d.id} className="py-4">
              <div className="flex flex-wrap items-center gap-2">
                <FileCheck2 className="h-4 w-4 text-emerald-700" />
                <span className="text-sm font-medium text-navy-900">{d.caseRef} — {d.decision.replace(/_/g, " ")}</span>
                <Badge tone={d.decision === "approved" || d.decision === "approved_with_conditions" ? "green" : d.decision === "rejected" ? "red" : "amber"}>{d.approvalRef}</Badge>
              </div>
              <p className="mt-1 text-xs text-muted">{d.date} · Meeting {d.meetingRef} · By {d.decisionMaker}</p>
              <p className="mt-1 text-sm text-muted">{d.remarks}</p>
              <Link href={`/cases/${d.caseId}`} className="mt-1 inline-block text-sm font-medium text-emerald-700 hover:underline">Open case</Link>
            </li>
          ))}
          {store.basrDecisions.length === 0 ? <li className="py-4"><Empty title="No decisions yet" sub="Decisions recorded from the Approval Queue will appear here." /></li> : null}
        </ul>
      </Card>
      <Card className="mt-4 p-5">
        <h2 className="text-[20px] font-semibold text-navy-900">Minutes</h2>
        <p className="mt-1 text-sm text-muted">
          Meeting BASR-DEMO-2026-01 (19 Nov 2026, held): agenda item 1 — TT-GU-DEMO-006 decided (approved with conditions, ref GU-BASR/DEMO/2026/01);
          agenda item 2 — TT-GU-DEMO-005 pending. Minutes for future meetings are created when the meeting is held and its decisions are recorded —
          they are not pre-written.
        </p>
      </Card>
    </Shell>
  );
}
