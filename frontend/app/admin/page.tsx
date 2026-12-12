"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { useStore, can, type DemoAccount } from "@/lib/store";
import { FACULTIES, DEPARTMENTS, PROGRAMS, POLICY_DOC } from "@/lib/catalog";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Denied } from "@/components/ui";
import { Settings, Save, Loader2, Pencil } from "lucide-react";
import { api as apiClient, isLiveBackend, isDemoMode, ApiError, ALL_ROLE_NAMES, ROLE_LABELS, type AdminUser } from "@/lib/api-client";

export default function AdminPage() {
  const store = useStore();
  const allowed = can(store, "admin_settings");
  const [tab, setTab] = useState<"settings" | "structure" | "users" | "workflow" | "policy" | "integrations">(isLiveBackend ? "users" : "settings");
  const [stageEdits, setStageEdits] = useState<Record<string, { name: string; slaDays: number }>>({});
  const [saved, setSaved] = useState("");
  const [liveUsers, setLiveUsers] = useState<AdminUser[] | null>(null);
  const [usersError, setUsersError] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [roleDraft, setRoleDraft] = useState<string[]>([]);
  const [usersBusy, setUsersBusy] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState<DemoAccount[]>([]);
  useEffect(() => {
    if (!isDemoMode) return;
    void import("@/lib/seed").then((m) => setDemoAccounts(m.DEMO_ACCOUNTS));
  }, []);

  useEffect(() => {
    if (!isLiveBackend || tab !== "users" || liveUsers !== null) return;
    apiClient.listUsers()
      .then(setLiveUsers)
      .catch((e) => setUsersError(e instanceof ApiError && typeof e.detail === "string" ? e.detail : "Could not load users."));
  }, [tab, liveUsers]);

  const refreshUsers = () => { setLiveUsers(null); setUsersError(""); };

  const saveRoles = async (u: AdminUser) => {
    if (roleDraft.length === 0) { setUsersError("Select at least one role."); return; }
    setUsersBusy(true); setUsersError("");
    try {
      const updated = await apiClient.updateUserRoles(u.id, roleDraft);
      setLiveUsers((rows) => (rows ?? []).map((r) => (r.id === u.id ? updated : r)));
      setEditingId(null);
      setSaved(`Roles updated for ${u.email}.`);
    } catch (e) {
      setUsersError(e instanceof ApiError && typeof e.detail === "string" ? e.detail : "Could not update roles.");
    } finally { setUsersBusy(false); }
  };

  const toggleActive = async (u: AdminUser) => {
    setUsersBusy(true); setUsersError("");
    try {
      const updated = await apiClient.setUserActive(u.id, !u.is_active);
      setLiveUsers((rows) => (rows ?? []).map((r) => (r.id === u.id ? updated : r)));
      setSaved(`${u.email} ${updated.is_active ? "enabled" : "disabled"}.`);
    } catch (e) {
      setUsersError(e instanceof ApiError && typeof e.detail === "string" ? e.detail : "Could not update the account.");
    } finally { setUsersBusy(false); }
  };

  const saveStage = (id: string) => {
    const e = stageEdits[id];
    if (!e) return;
    store.updateStage(id, { name: e.name, slaDays: e.slaDays });
    setSaved(`Stage ${id} saved.`);
  };

  if (!allowed) {
    return (
      <Shell>
        <h1 className="text-[28px] leading-tight font-bold text-navy-900">Administration</h1>
        <p className="mt-1 text-sm text-muted">University settings, structure, users, workflow and integrations.</p>
        <div className="mt-4">
          <Denied action="Open Administration (Super Admin / University Admin only)" />
          <p className="mt-3 text-sm text-muted">Your attempt to open this page was recorded. Ask the university administrator for access.</p>
        </div>
      </Shell>
    );
  }

  const tabs = [
    { id: "settings", label: "University Settings" },
    { id: "structure", label: "Faculties & Departments" },
    { id: "users", label: "Users & Roles" },
    { id: "workflow", label: "Workflow Configuration" },
    { id: "policy", label: "Policy Manager" },
    { id: "integrations", label: "Integrations" },
  ] as const;

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Administration</h1>
      <p className="mt-1 text-sm text-muted">University settings, structure, users, workflow and integrations. Role changes are written to the live audit log.</p>
      {saved ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{saved}</p> : null}

      <div className="mt-5 flex flex-wrap gap-2">
        {tabs.map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)} className={`rounded-full px-4 py-2 text-sm font-medium ${tab === t.id ? "bg-emerald-700 text-white" : "border border-slate-300 bg-white text-navy-900 hover:bg-slate-50"}`}>{t.label}</button>
        ))}
      </div>

      {tab === "settings" ? (
        <Card className="mt-4">
          <CardHeader title="University Settings" sub="Tenant profile" />
          <div className="grid gap-4 px-5 py-4 md:grid-cols-2">
            <Field label="University"><input className={inputCls} defaultValue="Ghazi University" readOnly /></Field>
            <Field label="City / Province"><input className={inputCls} defaultValue="Dera Ghazi Khan, Punjab" readOnly /></Field>
            <Field label="Website"><input className={inputCls} defaultValue="https://www.gudgk.edu.pk" readOnly /></Field>
            <Field label="Director BASR"><input className={inputCls} defaultValue="Set from Users & Roles" readOnly /></Field>
          </div>
          <p className="border-t border-slate-100 px-5 py-3 text-xs text-muted">Settings are read-only in this pilot build; structure changes are made through the tabs below.</p>
        </Card>
      ) : null}

      {tab === "structure" ? (
        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          <Card><CardHeader title="Faculties" sub={`${FACULTIES.length} faculties`} />
            <ul className="divide-y divide-slate-100 px-5">{FACULTIES.map((f) => <li key={f.id} className="py-3 text-sm"><span className="font-medium text-navy-900">{f.name}</span> <Badge tone="slate">{f.code}</Badge></li>)}</ul>
          </Card>
          <Card><CardHeader title="Departments" sub={`${DEPARTMENTS.length} departments`} />
            <ul className="divide-y divide-slate-100 px-5">{DEPARTMENTS.map((d) => <li key={d.id} className="py-3 text-sm"><span className="font-medium text-navy-900">{d.name}</span> <Badge tone="slate">{d.code}</Badge><span className="block text-xs text-muted">Faculty: {FACULTIES.find((f) => f.id === d.facultyId)?.name}</span></li>)}</ul>
          </Card>
          <Card><CardHeader title="Programs" sub={`${PROGRAMS.length} programmes`} />
            <ul className="divide-y divide-slate-100 px-5">{PROGRAMS.map((p) => <li key={p.id} className="py-3 text-sm"><span className="font-medium text-navy-900">{p.name}</span> <Badge tone="slate">{p.degreeLevel}</Badge><span className="block text-xs text-muted">Department: {DEPARTMENTS.find((d) => d.id === p.departmentId)?.name}</span></li>)}</ul>
          </Card>
        </div>
      ) : null}

      {tab === "users" ? (
        isLiveBackend ? (
          <Card className="mt-4">
            <CardHeader title="Users & Roles" sub="Everyone signs up themselves as a student — grant BASR, supervisor and other roles here" />
            {usersError ? <p role="alert" className="mx-5 mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{usersError}</p> : null}
            {liveUsers === null && !usersError ? (
              <p className="flex items-center gap-2 px-5 py-6 text-sm text-muted"><Loader2 className="h-4 w-4 animate-spin" /> Loading users…</p>
            ) : liveUsers !== null && liveUsers.length === 0 ? (
              <p className="px-5 py-6 text-sm text-muted">No users yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 px-5">
                {(liveUsers ?? []).map((u) => (
                  <li key={u.id} className="py-3 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="flex items-center gap-2.5">
                        {u.profile?.avatar_data_url ? (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img src={u.profile.avatar_data_url} alt=""
                            className="h-9 w-9 shrink-0 rounded-full object-cover" />
                        ) : (
                          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-700 text-[11px] font-bold text-white">
                            {u.full_name.split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase()}
                          </span>
                        )}
                        <span>
                          <span className="font-medium text-navy-900">{u.full_name}</span>
                          <span className="text-muted"> · {u.email}</span>
                          {store.user?.email === u.email ? <span className="ml-2 text-xs font-medium text-emerald-700">(you)</span> : null}
                          <span className="block text-xs text-muted">
                            {[
                              u.profile?.designation,
                              u.profile?.registration_number ? `Reg. ${u.profile.registration_number}` : null,
                              u.profile?.faculty_name,
                              u.profile?.department_name,
                              u.profile?.semester ? `Semester ${u.profile.semester}` : null,
                            ].filter(Boolean).join(" · ") || "Profile not filled in yet"}
                          </span>
                        </span>
                      </span>
                      <span className="flex flex-wrap items-center gap-1.5">
                        {u.roles.map((r) => <Badge key={r} tone="indigo">{ROLE_LABELS[r] ?? r}</Badge>)}
                        <Badge tone={u.is_verified ? "green" : "amber"}>{u.is_verified ? "Verified" : "Unverified"}</Badge>
                        <Badge tone={u.is_active ? "green" : "red"}>{u.is_active ? "Active" : "Disabled"}</Badge>
                      </span>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-2">
                      <Btn variant="secondary" disabled={usersBusy} onClick={() => { setEditingId(editingId === u.id ? null : u.id); setRoleDraft(u.roles); }}>
                        <Pencil className="h-4 w-4" /> Edit roles
                      </Btn>
                      <Btn variant="secondary" disabled={usersBusy || store.user?.email === u.email} onClick={() => toggleActive(u)}>
                        {u.is_active ? "Disable" : "Enable"}
                      </Btn>
                    </div>
                    {editingId === u.id ? (
                      <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
                        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                          {ALL_ROLE_NAMES.map((r) => (
                            <label key={r} className="flex items-center gap-2 text-sm text-navy-900">
                              <input
                                type="checkbox"
                                className="h-4 w-4 accent-emerald-700"
                                checked={roleDraft.includes(r)}
                                onChange={(ev) => setRoleDraft(ev.target.checked ? [...roleDraft, r] : roleDraft.filter((x) => x !== r))}
                              />
                              {ROLE_LABELS[r]}
                            </label>
                          ))}
                        </div>
                        <div className="mt-3 flex gap-2">
                          <Btn disabled={usersBusy} onClick={() => saveRoles(u)}>
                            {usersBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />} Save roles
                          </Btn>
                          <Btn variant="secondary" disabled={usersBusy} onClick={() => setEditingId(null)}>Cancel</Btn>
                        </div>
                      </div>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
            <p className="border-t border-slate-100 px-5 py-3 text-xs text-muted">
              Role changes are audit-logged. <button type="button" onClick={refreshUsers} className="font-medium text-emerald-700 hover:underline">Refresh list</button>
            </p>
          </Card>
        ) : (
          <Card className="mt-4">
            <CardHeader title="Users & Roles" sub={`${demoAccounts.length} demo accounts · 12 roles · demo password demo123 for all`} />
            <ul className="divide-y divide-slate-100 px-5">
              {demoAccounts.map((a) => (
                <li key={a.username} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                  <span><span className="font-medium text-navy-900">{a.name}</span> <span className="text-muted">· {a.email}</span></span>
                  <span><Badge tone="indigo">{a.roleLabel}</Badge> <span className="ml-2 font-mono text-xs text-muted">{a.username}</span></span>
                </li>
              ))}
            </ul>
          </Card>
        )
      ) : null}

      {tab === "workflow" ? (
        <Card className="mt-4">
          <CardHeader title="Workflow Configuration — 28 stages" sub={isLiveBackend ? "28-stage workflow configuration (read-only in the pilot — edits are not saved to the live system yet)" : "Edit a stage name or SLA days; changes are saved locally and audit-logged"} />
          <ul className="divide-y divide-slate-100 px-5">
            {store.stages.map((s) => {
              const e = stageEdits[s.id] ?? { name: s.name, slaDays: s.slaDays };
              return (
                <li key={s.id} className="grid gap-2 py-3 md:grid-cols-[40px_1fr_120px_140px_auto] md:items-center">
                  <span className="text-sm font-bold text-navy-900">{s.order}</span>
                  <input className={inputCls} value={e.name} onChange={(ev) => setStageEdits({ ...stageEdits, [s.id]: { ...e, name: ev.target.value } })} />
                  <Field label="SLA days"><input className={inputCls} type="number" min={0} value={e.slaDays} onChange={(ev) => setStageEdits({ ...stageEdits, [s.id]: { ...e, slaDays: Math.max(0, Number(ev.target.value)) } })} /></Field>
                  <span className="text-xs text-muted">Owner: {s.ownerRole} · Escalation: {s.escalationRole}{s.mandatoryApproval ? " · Mandatory approval" : ""}</span>
                  <Btn variant="secondary" onClick={() => saveStage(s.id)}><Save className="h-4 w-4" /> Save</Btn>
                </li>
              );
            })}
          </ul>
        </Card>
      ) : null}

      {tab === "policy" ? (
        <Card className="mt-4">
          <CardHeader title="Policy Manager" sub={`Source policy: ${POLICY_DOC.title} (${POLICY_DOC.refNo}, ${POLICY_DOC.issuedDate}, v${POLICY_DOC.version})`} />
          <ul className="divide-y divide-slate-100 px-5">
            {store.rules.map((r) => (
              <li key={r.code} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <p className="text-sm font-medium text-navy-900">{r.code} — {r.description}</p>
                  <p className="text-xs text-slate-400">v{r.version} · Source {r.sourceRef} · Approved by {r.approvedBy}</p>
                </div>
                <div className="flex items-center gap-2">
                  <button onClick={() => store.updateRule(r.code, { isActive: !r.isActive })} className={`rounded-full px-3 py-1.5 text-xs font-medium ${r.isActive ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-600"}`}>{r.isActive ? "Active" : "Inactive"}</button>
                  <button onClick={() => store.updateRule(r.code, { version: r.version + 1 })} className="rounded-full bg-emerald-100 px-3 py-1.5 text-xs font-medium text-emerald-800">Bump version</button>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      {tab === "integrations" ? (
        <Card className="mt-4">
          <CardHeader title="Integration Settings" sub="Provider status in this pilot" />
          <ul className="divide-y divide-slate-100 px-5">
            {[
              { name: "WhatsApp (Cloud API)", desc: "WhatsApp needs Meta business verification, a business number and approved templates. Nothing is sent by WhatsApp yet.", status: "NOT CONFIGURED" },
              { name: "Email (Resend)", desc: "Configured and verified: account verification codes are really sent by email. Notification emails are not enabled yet.", status: "CONFIGURED" },
              { name: "Turnitin", desc: "Turnitin needs an institutional licence from the university. Similarity percentages in this app come only from uploaded reports, never from a Turnitin run.", status: "NOT CONFIGURED" },
              { name: "DOI / Crossref", desc: "DOI lookup is not connected yet — DOIs are reported unverified, never authentic solely because a DOI exists.", status: "NOT CONFIGURED" },
            ].map((i) => (
              <li key={i.name} className="py-4">
                <p className="text-sm font-medium text-navy-900">{i.name} <Badge tone={i.status === "CONFIGURED" ? "green" : "red"}>{i.status}</Badge></p>
                <p className="mt-1 text-sm text-slate-600">{i.desc}</p>
              </li>
            ))}
          </ul>
          <p className="flex items-center gap-2 border-t border-slate-100 px-5 py-3 text-xs text-muted"><Settings className="h-4 w-4" /> Configuration requires real credentials entered by an administrator — never hard-coded.</p>
        </Card>
      ) : null}
    </Shell>
  );
}
