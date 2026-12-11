"use client";
import { useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import { useStore, can, stageOf } from "@/lib/store";
import { BASR_MEETING } from "@/lib/seed";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty, Denied } from "@/components/ui";
import { Landmark } from "lucide-react";

const DECISIONS = [
  { value: "approved", label: "Approved" },
  { value: "approved_with_conditions", label: "Approved with conditions" },
  { value: "revision_required", label: "Revision required" },
  { value: "deferred", label: "Deferred" },
  { value: "rejected", label: "Rejected" },
] as const;

export default function BasrPage() {
  const store = useStore();
  const isBasr = can(store, "basr_decide");
  const queue = store.live
    ? store.cases.filter((c) => store.liveBasrQueueRefs.includes(c.caseRef))
    : store.cases.filter((c) => c.caseRef.startsWith(store.tenantId === "gu-tenant-001" ? "TT-GU-" : "TT-DU-") && ["stage-08", "stage-09", "stage-10"].includes(c.currentStageId));
  const [decision, setDecision] = useState<Record<string, string>>({});
  const [remarks, setRemarks] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");

  const decide = (caseId: string) => {
    if (!isBasr) {
      const c = store.cases.find((x) => x.id === caseId);
      store.deny("basr_decide", "Only the BASR Director records BASR decisions.", c?.caseRef);
      setMsg("Permission denied: only the BASR Director can record decisions. This attempt was written to the audit log.");
      return;
    }
    const d = decision[caseId];
    if (!d) { setMsg("Choose a decision first."); return; }
    if (store.live) { setMsg("BASR decisions are not yet wired to the live API in this build — nothing was recorded."); return; }
    const rec = store.recordDecision(caseId, d, remarks[caseId] ?? "");
    if (rec) setMsg(`Decision recorded for ${rec.caseRef}: ${d.replace(/_/g, " ")} — reference ${rec.approvalRef}. The case stage, audit log and a notification were updated. There is no auto-approve path; every decision is human.`);
  };

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">BASR Workspace</h1>
      <p className="mt-1 text-sm text-muted">Board of Advanced Studies &amp; Research — human decisions only. No auto-approve path exists anywhere in this app.</p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}
      {!isBasr ? <div className="mt-4"><Denied action="Record a BASR decision (BASR Director only)" /></div> : null}

      <Card className="mt-5">
        <CardHeader title={`Meeting ${BASR_MEETING.meetingRef}`} sub={`${BASR_MEETING.meetingDate} · ${BASR_MEETING.venue} · Chair: ${BASR_MEETING.chairperson} · Status: ${BASR_MEETING.status}`} />
        <div className="px-5 py-4 text-sm text-slate-600">
          Agenda (demo): TT-GU-DEMO-006 — decided (approved with conditions, ref GU-BASR/DEMO/2026/01); TT-GU-DEMO-005 — pending.
        </div>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Decision queue" sub={`${queue.length} case(s) in BASR stages (8–10), with days-pending computed from the stage SLA`} />
        <ul className="divide-y divide-slate-100 px-5">
          {queue.map((c) => {
            const st = stageOf(store, c.currentStageId);
            const daysPending = Math.max(0, (st?.slaDays ?? 0) - 3);
            return (
              <li key={c.id} className="py-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <Link href={`/cases/${c.id}`} className="text-sm font-medium text-navy-900 hover:text-emerald-700">{c.title}</Link>
                    <p className="text-xs text-muted">{c.caseRef} · {c.studentName} · Supervisor: {c.supervisorName} · Stage {st?.order}: {st?.name}</p>
                  </div>
                  <Badge tone={daysPending > 14 ? "red" : "amber"}>{daysPending} days pending (demo)</Badge>
                </div>
                <div className="mt-3 grid gap-2 md:grid-cols-[220px_1fr_auto]">
                  <select className={inputCls} value={decision[c.id] ?? ""} onChange={(e) => setDecision({ ...decision, [c.id]: e.target.value })}>
                    <option value="">Choose a decision…</option>
                    {DECISIONS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
                  </select>
                  <input className={inputCls} placeholder="Remarks (recorded with the decision)" value={remarks[c.id] ?? ""} onChange={(e) => setRemarks({ ...remarks, [c.id]: e.target.value })} />
                  <Btn onClick={() => decide(c.id)}><Landmark className="h-4 w-4" /> Record decision</Btn>
                </div>
              </li>
            );
          })}
          {queue.length === 0 ? <li className="py-4"><Empty title="Queue is empty" sub="No cases are currently in BASR stages (8–10) for this tenant." /></li> : null}
        </ul>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Decisions on record" sub={`${store.basrDecisions.length} decision(s) — each with reference number, decision maker and remarks`} />
        <ul className="divide-y divide-slate-100 px-5">
          {store.basrDecisions.map((d) => (
            <li key={d.id} className="py-3 text-sm">
              <span className="font-medium text-navy-900">{d.caseRef} — {d.decision.replace(/_/g, " ")}</span>{" "}
              <Badge tone={d.decision === "approved" || d.decision === "approved_with_conditions" ? "green" : d.decision === "rejected" ? "red" : "amber"}>{d.approvalRef}</Badge>
              <span className="block text-xs text-muted">{d.date} · Meeting {d.meetingRef} · By {d.decisionMaker}</span>
              <span className="block text-xs text-slate-600">{d.remarks}</span>
            </li>
          ))}
        </ul>
      </Card>
    </Shell>
  );
}
