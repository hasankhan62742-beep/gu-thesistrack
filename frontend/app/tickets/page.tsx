"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { useStore } from "@/lib/store";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty } from "@/components/ui";
import { api, isLiveBackend } from "@/lib/api-client";
import { LifeBuoy, MessageSquare } from "lucide-react";

export default function TicketsPage() {
  const store = useStore();
  const [subject, setSubject] = useState("");
  const [category, setCategory] = useState("General");
  const [text, setText] = useState("");
  const [reply, setReply] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");
  const [priority, setPriority] = useState("normal");
  const [busy, setBusy] = useState("");
  const [liveReplies, setLiveReplies] = useState<Record<string, { id: string; author_name: string | null; body: string; created_at: string | null }[]>>({});
  const roles = store.user?.roles ?? [store.user?.role ?? ""];
  const isStaff = roles.some((r) => ["super_admin", "university_admin", "coordinator", "oric_admin", "hod", "dean"].includes(r));
  useEffect(() => {
    if (!isLiveBackend) return;
    store.tickets.forEach((t) => {
      if (liveReplies[t.id]) return;
      api.listTicketReplies(t.id)
        .then((rows) => setLiveReplies((prev) => ({ ...prev, [t.id]: rows })))
        .catch(() => undefined);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [store.tickets.length]);

  const list = store.tickets.filter((t) => filter === "all" || t.status === filter);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(""); setError("");
    if (!subject.trim() || !text.trim()) { setError("Enter a subject and a message."); return; }
    const r = await store.addTicket(subject.trim(), isLiveBackend ? priority : category, text.trim());
    if (!r.ok) { setError(r.error ?? "Could not create the ticket."); return; }
    setMsg(`Ticket “${subject.trim()}” created and listed below.`);
    setSubject(""); setText("");
  };

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Support Tickets</h1>
      <p className="mt-1 text-sm text-muted">{store.live ? "Raise an issue and follow the conversation. Tickets are stored on the live API." : "Raise an issue and follow the conversation. Tickets are stored locally in this demo."}</p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}
      {error ? <p className="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p> : null}

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="New ticket" sub="Describe the issue — it is stored on the live API" />
          <form onSubmit={create} className="space-y-4 px-5 py-4">
            <Field label="Subject"><input className={inputCls} value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="e.g. I cannot upload my synopsis" /></Field>
            {isLiveBackend ? (
              <Field label="Priority">
                <select className={inputCls} value={priority} onChange={(e) => setPriority(e.target.value)}>
                  <option value="low">Low</option><option value="normal">Normal</option>
                  <option value="high">High</option><option value="urgent">Urgent</option>
                </select>
              </Field>
            ) : (
              <Field label="Category">
                <select className={inputCls} value={category} onChange={(e) => setCategory(e.target.value)}>
                  {["General", "Documents", "Submissions", "BASR", "Viva", "Account / Access", "Other"].map((c) => <option key={c}>{c}</option>)}
                </select>
              </Field>
            )}
            <Field label="Message"><textarea className={inputCls} rows={4} value={text} onChange={(e) => setText(e.target.value)} placeholder="Describe the issue…" /></Field>
            <Btn type="submit"><LifeBuoy className="h-4 w-4" /> Create ticket</Btn>
          </form>
        </Card>

        <Card>
          <CardHeader title="Tickets" sub={`${list.length} ticket(s)`}
            action={<select className="rounded-lg border border-slate-300 px-2 py-1.5 text-xs" value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="all">All</option><option value="open">Open</option><option value="in_progress">In progress</option><option value="resolved">Resolved</option>
            </select>} />
          <ul className="divide-y divide-slate-100 px-5">
            {list.map((t) => (
              <li key={t.id} className="py-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-navy-900">{t.subject}</p>
                  <Badge tone={t.status === "resolved" ? "green" : t.status === "in_progress" ? "indigo" : "amber"}>{t.status.replace("_", " ")}</Badge>
                </div>
                <p className="text-xs text-muted">{t.category} · by {t.createdBy} · {t.createdAt.slice(0, 16).replace("T", " ")}</p>
                <ul className="mt-2 space-y-2">
                  {t.messages.map((m, i) => (
                    <li key={i} className="flex gap-2 text-sm">
                      <MessageSquare className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                      <span><span className="font-medium text-navy-900">{m.by}</span> <span className="text-xs text-slate-400">{m.at.slice(0, 16).replace("T", " ")}</span><span className="block text-slate-700">{m.text}</span></span>
                    </li>
                  ))}
                  {isLiveBackend ? (liveReplies[t.id] ?? []).map((m) => (
                    <li key={m.id} className="flex gap-2 text-sm">
                      <MessageSquare className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
                      <span><span className="font-medium text-navy-900">{m.author_name ?? "Account holder"}</span> <span className="text-xs text-slate-400">{(m.created_at ?? "").slice(0, 16).replace("T", " ")}</span><span className="block text-slate-700">{m.body}</span></span>
                    </li>
                  )) : null}
                </ul>
                {isLiveBackend ? (
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <input className={`${inputCls} max-w-xs`} placeholder="Reply…" value={reply[t.id] ?? ""} onChange={(e) => setReply({ ...reply, [t.id]: e.target.value })} />
                  <Btn variant="secondary" disabled={busy === t.id || !reply[t.id]?.trim()} onClick={async () => {
                    setBusy(t.id); setError("");
                    try {
                      await api.addTicketReply(t.id, reply[t.id].trim());
                      setReply({ ...reply, [t.id]: "" });
                      setLiveReplies({ ...liveReplies, [t.id]: await api.listTicketReplies(t.id) });
                      setMsg("Reply posted. The other party was notified in-app.");
                    } catch (e) { setError(e instanceof Error ? e.message : "Could not post reply."); }
                    finally { setBusy(""); }
                  }}>{busy === t.id ? "Posting…" : "Reply"}</Btn>
                  {isStaff ? (
                    <select className="rounded-lg border border-slate-300 px-2 py-2 text-xs" value={t.status} disabled={busy === `st-${t.id}`}
                      onChange={async (e) => {
                        setBusy(`st-${t.id}`); setError("");
                        try {
                          await api.updateTicketStatus(t.id, e.target.value === "resolved" ? "resolved" : e.target.value);
                          await store.syncLiveData();
                          setMsg("Ticket status updated.");
                        } catch (err) { setError(err instanceof Error ? err.message : "Could not update status."); }
                        finally { setBusy(""); }
                      }}>
                      <option value="open">Open</option><option value="in_progress">In progress</option><option value="resolved">Resolved</option>
                    </select>
                  ) : null}
                </div>
                ) : !isLiveBackend ? (
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <input className={`${inputCls} max-w-xs`} placeholder="Reply…" value={reply[t.id] ?? ""} onChange={(e) => setReply({ ...reply, [t.id]: e.target.value })} />
                  <Btn variant="secondary" onClick={() => { if (reply[t.id]?.trim()) { store.respondTicket(t.id, reply[t.id].trim()); setReply({ ...reply, [t.id]: "" }); } }}>Reply</Btn>
                  <select className="rounded-lg border border-slate-300 px-2 py-2 text-xs" value={t.status} onChange={(e) => store.setTicketStatus(t.id, e.target.value as typeof t.status)}>
                    <option value="open">Open</option><option value="in_progress">In progress</option><option value="resolved">Resolved</option>
                  </select>
                </div>
) : null}
              </li>
            ))}
            {list.length === 0 ? <li className="py-4"><Empty title="No tickets" sub="Create your first ticket with the form." /></li> : null}
          </ul>
        </Card>
      </div>
    </Shell>
  );
}
