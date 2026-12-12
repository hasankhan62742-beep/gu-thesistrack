"use client";
import { useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import { useStore } from "@/lib/store";
import { Card, CardHeader, Badge, Btn, Empty, SealBadge } from "@/components/ui";
import { api, isLiveBackend } from "@/lib/api-client";
import { FileCheck2 } from "lucide-react";

export default function BasrDecisionsPage() {
  const store = useStore();
  const [verified, setVerified] = useState<Record<string, boolean>>({});
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState("");
  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Decisions &amp; Minutes</h1>
      {msg ? <p className="mt-3 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}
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
              {d.conditions ? <p className="mt-1 text-sm text-muted">Conditions: {d.conditions}</p> : null}
              <div className="mt-2 flex flex-wrap items-center gap-2">
                {isLiveBackend ? <SealBadge configured={d.sealConfigured} sealed={d.sealed} verified={verified[d.id] ?? null} /> : null}
                {isLiveBackend && d.sealed ? (
                  <Btn variant="ghost" disabled={busy === d.id} onClick={async () => {
                    setBusy(d.id);
                    try {
                      const out = await api.verifyBasrSeal(d.id);
                      setVerified({ ...verified, [d.id]: out.valid ?? false });
                      setMsg(out.note);
                    } catch (e) { setMsg(e instanceof Error ? e.message : "Seal verification failed."); }
                    finally { setBusy(""); }
                  }}>Verify seal</Btn>
                ) : null}
                <Link href={`/cases/${d.caseId}`} className="inline-block text-sm font-medium text-emerald-700 hover:underline">Open case</Link>
              </div>
            </li>
          ))}
          {store.basrDecisions.length === 0 ? <li className="py-4"><Empty title="No decisions yet" sub="Decisions recorded from the Approval Queue will appear here." /></li> : null}
        </ul>
      </Card>
      <Card className="mt-4 p-5">
        <h2 className="text-[20px] font-semibold text-navy-900">Minutes</h2>
        <p className="mt-1 text-sm text-muted">
          Minutes are created when a meeting is held and its decisions are recorded —
          they are not pre-written. Record decisions against a scheduled meeting from the BASR workspace; the decision trail above is the minutes record. The seal shown on each decision is tamper-evidence (HMAC) — it detects later changes and is not a legal signature.
        </p>
      </Card>
    </Shell>
  );
}
