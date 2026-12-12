"use client";
import Link from "next/link";
import Shell from "@/components/Shell";
import { useStore } from "@/lib/store";
import { POLICY_DOC } from "@/lib/catalog";
import { Card, CardHeader, Badge } from "@/components/ui";

export default function PolicyPage() {
  const store = useStore();
  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Policy &amp; Compliance</h1>
      <p className="mt-1 text-sm text-muted">The governing policy documents and the configurable compliance rules that encode them.</p>

      <Card className="mt-5">
        <CardHeader title={POLICY_DOC.title} sub={`Reference ${POLICY_DOC.refNo} · Issued ${POLICY_DOC.issuedDate} · Version ${POLICY_DOC.version} · Approved by ${POLICY_DOC.approvedBy}`} action={<Badge tone="green">Approved</Badge>} />
        <p className="px-5 py-4 text-sm text-muted">
          The BASR General Instructions (GU-BASR/109/26, 19 Nov 2026) are the source of the 10 compliance rules below.
          Rules are configurable: an administrator may deactivate a rule or bump its version in Administration → Policy Manager,
          and every change is written to the audit log. A deactivated or unapproved rule reports “Not Configured” — never a pass.
        </p>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Compliance rules (BASR-01..10)" sub="Toggle active state here; full editing lives in Administration → Policy Manager" />
        <ul className="divide-y divide-slate-100 px-5">
          {store.rules.map((r) => (
            <li key={r.code} className="flex items-center justify-between gap-3 py-3">
              <div>
                <p className="text-sm font-medium text-navy-900">{r.code} — {r.description}</p>
                <p className="text-xs text-muted">v{r.version} · Source {r.sourceRef} · Approved by {r.approvedBy} · Effective {r.effectiveFrom}</p>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={r.isActive ? "green" : "slate"}>{r.isActive ? "Active" : "Inactive"}</Badge>
                <button onClick={() => store.updateRule(r.code, { isActive: !r.isActive })}
                  className={`relative h-6 w-11 shrink-0 rounded-full transition ${r.isActive ? "bg-emerald-700" : "bg-slate-300"}`} aria-label={`Toggle ${r.code}`}>
                  <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white transition-all ${r.isActive ? "left-[22px]" : "left-0.5"}`} />
                </button>
              </div>
            </li>
          ))}
        </ul>
        <div className="border-t border-line px-5 py-4">
          <Link href="/compliance" className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800">Open the Compliance Assistant</Link>
        </div>
      </Card>
    </Shell>
  );
}
