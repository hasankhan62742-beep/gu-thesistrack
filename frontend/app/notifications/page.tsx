"use client";
import { useEffect, useRef, useState } from "react";
import Shell from "@/components/Shell";
import { api, isLiveBackend } from "@/lib/api-client";
import { useStore } from "@/lib/store";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty } from "@/components/ui";
import { Bell, Mail, MessageCircle, AlertTriangle } from "lucide-react";

export default function NotificationsPage() {
  const store = useStore();
  const [filter, setFilter] = useState("all");
  const [simulateMsg, setSimulateMsg] = useState("");
  const [simChannel, setSimChannel] = useState("whatsapp");
  const [simTitle, setSimTitle] = useState("");
  const [simBody, setSimBody] = useState("");

  const roles = store.user?.roles ?? [store.user?.role ?? ""];
  const isAdmin = roles.some((r) => ["university_admin", "super_admin"].includes(r));
  const canViewEscalation = roles.some((r) => ["university_admin", "super_admin", "coordinator", "basr_director"].includes(r));
  const [esc, setEsc] = useState<Record<string, number> | null>(null);
  const [escMsg, setEscMsg] = useState("");
  const [busy, setBusy] = useState("");
  useEffect(() => {
    if (isLiveBackend && canViewEscalation) api.getEscalation().then(setEsc).catch(() => setEsc(null));
  }, [canViewEscalation]);
  const list = store.notifications.filter((n) => filter === "all" ? true : filter === "unread" ? !n.read : n.channel === filter);
  const unread = store.notifications.filter((n) => !n.read).length;

  // Opening this page means the notifications have been seen: mark them
  // read once so the top-bar badge clears instead of staying stuck.
  const autoReadDone = useRef(false);
  useEffect(() => {
    if (autoReadDone.current || unread === 0) return;
    autoReadDone.current = true;
    void store.markAllNotificationsRead();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [unread]);

  const simulate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!simTitle.trim()) { setSimulateMsg("Enter a title for the simulated send."); return; }
    store.addNotification({ userId: store.user?.username ?? "", caseId: "", eventType: "simulated_send", channel: simChannel, title: simTitle.trim(), body: `${simBody.trim()} — DEMO — NOT SENT. No message was delivered by ${simChannel}; this is a simulation record only.`, simulated: true });
    store.logAudit("notification_simulated", `Simulated ${simChannel} send: "${simTitle.trim()}". DEMO — NOT SENT; ${simChannel} is not configured.`);
    setSimulateMsg(`Simulated ${simChannel} send recorded as DEMO — NOT SENT. Nothing was actually delivered.`);
    setSimTitle(""); setSimBody("");
  };

  return (
    <Shell>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[28px] leading-tight font-bold text-navy-900">Notifications</h1>
          <p className="mt-1 text-sm text-muted">{unread} unread · {isLiveBackend ? "In-app notifications from the live system. WhatsApp is not configured yet; email is used for account verification." : "Demo notifications stored in this browser. Nothing is sent."}</p>
        </div>
        <Btn variant="secondary" disabled={busy === "all"} onClick={async () => { setBusy("all"); await store.markAllNotificationsRead(); setBusy(""); }}>{busy === "all" ? "Marking…" : "Mark all as read"}</Btn>
      </div>

      <div className="mt-5 grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card>
            <CardHeader title="Notification center" sub={`${list.length} notification(s)`}
              action={<select className="rounded-lg border border-slate-300 px-2 py-1.5 text-xs" value={filter} onChange={(e) => setFilter(e.target.value)}>
                <option value="all">All</option><option value="unread">Unread</option><option value="in_app">In-app</option><option value="whatsapp">WhatsApp</option><option value="email">Email</option>
              </select>} />
            <ul className="divide-y divide-slate-100 px-5">
              {list.map((n) => (
                <li key={n.id} className={`flex items-start gap-3 py-3 ${n.read ? "opacity-70" : ""}`}>
                  <Bell className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700" />
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-navy-900">{n.title} {!n.read ? <Badge tone="indigo">unread</Badge> : null} {n.simulated ? <Badge tone="amber">DEMO — NOT SENT</Badge> : null}</p>
                    <p className="text-sm text-slate-600">{n.body}</p>
                    <p className="text-xs text-slate-400">{n.caseRef ?? ""} · {n.eventType} · {n.channel} · {n.createdAt.slice(0, 16).replace("T", " ")}</p>
                  </div>
                  {!n.read ? <button disabled={busy === n.id} onClick={async () => { setBusy(n.id); await store.markNotificationRead(n.id); setBusy(""); }} className="shrink-0 text-xs font-medium text-emerald-700 hover:underline">Mark read</button> : null}
                </li>
              ))}
              {list.length === 0 ? <li className="py-4"><Empty title="No notifications match" sub="Try a different filter." /></li> : null}
            </ul>
          </Card>
        </div>

        <div className="space-y-4">
          {!isLiveBackend ? (
          <Card>
            <CardHeader title="Simulate a send" sub="Demo simulation only — nothing is delivered" />
            <form onSubmit={simulate} className="space-y-3 px-5 py-4">
              <Field label="Channel">
                <select className={inputCls} value={simChannel} onChange={(e) => setSimChannel(e.target.value)}>
                  <option value="whatsapp">WhatsApp (NOT configured)</option>
                  <option value="email">Email (NOT configured)</option>
                  <option value="in_app">In-app</option>
                </select>
              </Field>
              <Field label="Title"><input className={inputCls} value={simTitle} onChange={(e) => setSimTitle(e.target.value)} placeholder="Notification title" /></Field>
              <Field label="Body"><textarea className={inputCls} rows={3} value={simBody} onChange={(e) => setSimBody(e.target.value)} placeholder="Notification body" /></Field>
              {simulateMsg ? <p className="rounded-lg bg-[#FDF1E4] px-3 py-2 text-sm text-[#A34E08]">{simulateMsg}</p> : null}
              <Btn type="submit">{simChannel === "whatsapp" ? <MessageCircle className="h-4 w-4" /> : simChannel === "email" ? <Mail className="h-4 w-4" /> : <Bell className="h-4 w-4" />} Simulate send</Btn>
              <p className="flex items-start gap-1.5 text-xs text-muted"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#B95A0E]" /> Every simulated send is labelled DEMO — NOT SENT. WhatsApp and Email are not configured in this build.</p>
            </form>
          </Card>
          ) : null}

          {(!isLiveBackend || canViewEscalation) ? (
          <Card>
            <CardHeader title="Escalation rules" sub={isLiveBackend ? (isAdmin ? "Saved thresholds (days) — changes are audit-logged" : "Saved thresholds (days) — admin-controlled") : "Configurable thresholds (days)"} />
            <div className="space-y-3 px-5 py-4">
              {([["supervisorReviewDays", "supervisor_review_days", "Supervisor review SLA"], ["basrQueueDays", "basr_queue_days", "BASR queue escalation"], ["vivaSchedulingDays", "viva_scheduling_days", "Viva scheduling SLA"], ["deadlineWarningDays", "deadline_warning_days", "Deadline warning window"]] as const).map(([k, apiKey, label]) => (
                <Field key={k} label={label}>
                  <input className={inputCls} type="number" min={1} disabled={isLiveBackend && !isAdmin}
                    value={isLiveBackend ? (esc?.[apiKey] ?? "") : store.escalation[k]}
                    onChange={(e) => {
                      const v = Math.max(1, Number(e.target.value));
                      if (isLiveBackend) setEsc({ ...(esc ?? {}), [apiKey]: v });
                      else store.updateEscalation({ [k]: v });
                    }} />
                </Field>
              ))}
              {isLiveBackend && isAdmin ? (
                <Btn disabled={busy === "esc" || !esc} onClick={async () => {
                  setBusy("esc"); setEscMsg("");
                  try { setEsc(await api.updateEscalation(esc ?? {})); setEscMsg("Escalation thresholds saved and audit-logged."); }
                  catch (e) { setEscMsg(e instanceof Error ? e.message : "Could not save thresholds."); }
                  finally { setBusy(""); }
                }}>{busy === "esc" ? "Saving…" : "Save thresholds"}</Btn>
              ) : null}
              {escMsg ? <p className="text-sm text-emerald-700">{escMsg}</p> : null}
              <p className="text-xs text-muted">Thresholds flag overdue stages (for example in the BASR queue days-pending view). They do not send messages by themselves.</p>
            </div>
          </Card>
          ) : null}
        </div>
      </div>
    </Shell>
  );
}
