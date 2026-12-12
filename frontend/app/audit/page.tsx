"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { useStore, downloadCsv } from "@/lib/store";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty } from "@/components/ui";
import { api as apiClient, isLiveBackend } from "@/lib/api-client";
import { Download } from "lucide-react";

export default function AuditPage() {
  const store = useStore();
  const [liveRows, setLiveRows] = useState<{ id: string; actor: string; role: string; action: string; caseRef?: string; detail: string; at: string }[] | null>(null);
  const [liveError, setLiveError] = useState("");
  useEffect(() => {
    if (!isLiveBackend) return;
    apiClient.listAuditLogs().then((rows) => setLiveRows(rows.map((r) => ({
      id: r.id, actor: r.actor_email, role: r.resource_type, action: r.action,
      detail: r.details, at: r.created_at,
    })))).catch((e) => setLiveError(e instanceof Error ? e.message : "Could not load audit logs."));
  }, []);
  const auditRows = isLiveBackend ? (liveRows ?? []) : store.audit;
  const [q, setQ] = useState("");
  const [action, setAction] = useState("all");
  const actions = [...new Set(auditRows.map((a) => a.action))].sort();
  const list = auditRows.filter((a) =>
    (action === "all" || a.action === action) &&
    (!q || (a.actor + a.action + a.detail + (a.caseRef ?? "")).toLowerCase().includes(q.toLowerCase())));

  return (
    <Shell>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[28px] leading-tight font-bold text-navy-900">Audit Logs</h1>
          <p className="mt-1 text-sm text-muted">{isLiveBackend ? `${auditRows.length} entries · Append-only audit trail from the live database.` : `${auditRows.length} entries · Every action in this app appends here — including denied attempts (${store.deniedAttempts}).`}</p>
        </div>
        <Btn variant="secondary" onClick={() => { downloadCsv("gu-thesistrack-audit.csv", ["at", "actor", "role", "action", "case_ref", "detail"], list.map((a) => [a.at, a.actor, a.role, a.action, a.caseRef ?? "", a.detail])); }}>
          <Download className="h-4 w-4" /> Export CSV
        </Btn>
      </div>

      {liveError ? <p className="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-800">{liveError}</p> : null}
      {isLiveBackend && liveRows === null && !liveError ? <p className="mt-4 text-sm text-muted">Loading audit logs…</p> : null}
      <Card className="mt-5 p-4">
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Search"><input className={inputCls} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Actor, action, case ref, detail…" /></Field>
          <Field label="Action">
            <select className={inputCls} value={action} onChange={(e) => setAction(e.target.value)}>
              <option value="all">All actions</option>
              {actions.map((a) => <option key={a} value={a}>{a.replace(/_/g, " ")}</option>)}
            </select>
          </Field>
        </div>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Audit trail" sub="Newest first" />
        <ul className="divide-y divide-slate-100 px-5">
          {list.map((a) => (
            <li key={a.id} className="py-3 text-sm">
              <span className="font-medium text-navy-900">{a.action.replace(/_/g, " ")}</span>{" "}
              {a.action === "permission_denied" ? <Badge tone="red">denied</Badge> : null}
              {a.caseRef ? <Badge tone="indigo">{a.caseRef}</Badge> : null}
              <span className="block text-slate-600">{a.detail}</span>
              <span className="block text-xs text-slate-400">{a.at.slice(0, 19).replace("T", " ")} · {a.actor} ({a.role})</span>
            </li>
          ))}
          {list.length === 0 ? <li className="py-4"><Empty title="No audit entries match" sub="Try a different search or action filter." /></li> : null}
        </ul>
      </Card>
    </Shell>
  );
}
