"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import { useStore } from "@/lib/store";
import { POLICY_DOC } from "@/lib/catalog";
import { Card, CardHeader, Badge, Btn, Field, inputCls, Loading } from "@/components/ui";
import { api, isLiveBackend } from "@/lib/api-client";

export default function PolicyPage() {
  const store = useStore();
  const roles = store.user?.roles ?? [store.user?.role ?? ""];
  const isAdmin = roles.some((r) => ["university_admin", "super_admin"].includes(r));
  const [liveRules, setLiveRules] = useState<{ rule_id: string; description: string; version: number; source_ref: string; is_active: boolean }[] | null>(null);
  const [policies, setPolicies] = useState<Awaited<ReturnType<typeof api.listPolicies>> | null>(null);
  const [msg, setMsg] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [newRef, setNewRef] = useState("");
  const [busy, setBusy] = useState("");

  const loadLive = async () => {
    try { setLiveRules(await api.listComplianceRules()); } catch { setLiveRules(null); }
    try { setPolicies(await api.listPolicies()); } catch { setPolicies([]); }
  };
  useEffect(() => { if (isLiveBackend) void loadLive(); }, []);

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Policy &amp; Compliance</h1>
      <p className="mt-1 text-sm text-muted">The governing policy documents and the configurable compliance rules that encode them.</p>

      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}
      {isLiveBackend ? (
        <Card className="mt-5">
          <CardHeader title="Policy documents (live records)" sub="Approve, unapprove or version a policy — every change is saved and audit-logged" />
          {policies === null ? <div className="px-5"><Loading label="Loading policies…" /></div> : (
            <ul className="divide-y divide-slate-100 px-5">
              {policies.map((pol) => (
                <li key={pol.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <div>
                    <p className="text-sm font-medium text-navy-900">{pol.title}</p>
                    <p className="text-xs text-muted">{pol.ref_no ?? "No reference"} · v{pol.version}{pol.approved_by ? ` · approved by ${pol.approved_by}` : ""}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={pol.is_approved ? "green" : "slate"}>{pol.is_approved ? "Approved" : "Not approved"}</Badge>
                    {isAdmin ? (
                      <>
                        <Btn variant="secondary" disabled={busy === pol.id} onClick={async () => {
                          setBusy(pol.id);
                          try { await api.updatePolicy(pol.id, { is_approved: !pol.is_approved }); await loadLive(); setMsg(`Policy ${!pol.is_approved ? "approved" : "unapproved"} — saved and audit-logged.`); }
                          catch (e) { setMsg(e instanceof Error ? e.message : "Could not update policy."); }
                          finally { setBusy(""); }
                        }}>{pol.is_approved ? "Unapprove" : "Approve"}</Btn>
                        <Btn variant="ghost" disabled={busy === pol.id} onClick={async () => {
                          setBusy(pol.id);
                          try { await api.updatePolicy(pol.id, { bump_version: true }); await loadLive(); setMsg("Policy version bumped — saved and audit-logged."); }
                          catch (e) { setMsg(e instanceof Error ? e.message : "Could not bump version."); }
                          finally { setBusy(""); }
                        }}>Bump version</Btn>
                      </>
                    ) : null}
                  </div>
                </li>
              ))}
              {policies.length === 0 ? <li className="py-3 text-sm text-muted">No policy documents recorded yet{isAdmin ? " — add the first one below." : "."}</li> : null}
            </ul>
          )}
          {isAdmin ? (
            <div className="flex flex-wrap items-end gap-2 border-t border-line px-5 py-4">
              <div className="min-w-[220px] flex-1"><Field label="New policy title"><input className={inputCls} value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder="e.g. BASR General Instructions" /></Field></div>
              <div className="min-w-[160px]"><Field label="Reference"><input className={inputCls} value={newRef} onChange={(e) => setNewRef(e.target.value)} placeholder="GU-BASR/109/26" /></Field></div>
              <Btn disabled={!newTitle.trim() || busy === "create"} onClick={async () => {
                setBusy("create");
                try { await api.createPolicy(newTitle.trim(), newRef.trim()); setNewTitle(""); setNewRef(""); await loadLive(); setMsg("Policy document added."); }
                catch (e) { setMsg(e instanceof Error ? e.message : "Could not add policy."); }
                finally { setBusy(""); }
              }}>Add policy</Btn>
            </div>
          ) : null}
        </Card>
      ) : null}

      <Card className="mt-5">
        <CardHeader title={POLICY_DOC.title} sub={`Reference ${POLICY_DOC.refNo} · Issued ${POLICY_DOC.issuedDate} · Version ${POLICY_DOC.version} · Approved by ${POLICY_DOC.approvedBy}`} action={<Badge tone="green">Approved</Badge>} />
        <p className="px-5 py-4 text-sm text-muted">
          The BASR General Instructions (GU-BASR/109/26, 19 Nov 2026) are the source of the 10 compliance rules below.
          Rules are configurable: an administrator may deactivate a rule or bump its version in Administration → Policy Manager,
          and every change is written to the audit log. A deactivated or unapproved rule reports “Not Configured” — never a pass.
        </p>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Compliance rules (BASR-01..10)" sub={isLiveBackend ? (isAdmin ? "Admins may activate/deactivate — saved and audit-logged" : "Activation is controlled by the university admin") : "Toggle active state here; full editing lives in Administration → Policy Manager"} />
        <ul className="divide-y divide-slate-100 px-5">
          {(isLiveBackend && liveRules ? liveRules.map((r) => ({ code: r.rule_id, description: r.description, version: r.version, sourceRef: r.source_ref, approvedBy: "BASR", effectiveFrom: "2026-11-19", isActive: r.is_active })) : store.rules).map((r) => (
            <li key={r.code} className="flex items-center justify-between gap-3 py-3">
              <div>
                <p className="text-sm font-medium text-navy-900">{r.code} — {r.description}</p>
                <p className="text-xs text-muted">v{r.version} · Source {r.sourceRef} · Approved by {r.approvedBy} · Effective {r.effectiveFrom}</p>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={r.isActive ? "green" : "slate"}>{r.isActive ? "Active" : "Inactive"}</Badge>
                <button disabled={isLiveBackend && !isAdmin} title={isLiveBackend && !isAdmin ? "Only the university admin can change rule activation" : undefined}
                  onClick={async () => {
                    if (isLiveBackend) {
                      try { await api.toggleComplianceRule(r.code, !r.isActive); await loadLive(); setMsg(`Rule ${r.code} ${!r.isActive ? "activated" : "deactivated"} — saved and audit-logged.`); }
                      catch (e) { setMsg(e instanceof Error ? e.message : "Could not change the rule."); }
                    } else store.updateRule(r.code, { isActive: !r.isActive });
                  }}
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
