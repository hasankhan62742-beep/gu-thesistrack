"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { isLiveBackend } from "@/lib/api-client";
import { useStore, visibleCases, can } from "@/lib/store";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty, Denied, LiveEmpty } from "@/components/ui";
import { Mic } from "lucide-react";

export default function VivaPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const canSchedule = can(store, "schedule_viva");
  const [caseId, setCaseId] = useState(cases[0]?.id ?? "");
  const [date, setDate] = useState("");
  const [time, setTime] = useState("10:00");
  const [venue, setVenue] = useState("Viva Hall, Ghazi University (demo)");
  const [committee, setCommittee] = useState("");
  const [outcome, setOutcome] = useState<Record<string, string>>({});
  const [corrections, setCorrections] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");

  const schedule = (e: React.FormEvent) => {
    e.preventDefault();
    if (!canSchedule) {
      store.deny("schedule_viva", `Role ${store.user?.roleLabel} cannot schedule vivas.`);
      setMsg("Permission denied: only the Coordinator, CoE Staff or BASR Director can schedule a viva. The attempt was written to the audit log.");
      return;
    }
    const c = cases.find((x) => x.id === caseId);
    if (!c || !date || !committee.trim()) { setMsg("Choose a case, a date and a committee."); return; }
    store.scheduleViva({ caseId: c.id, caseRef: c.caseRef, date, time, venue, committee: committee.trim() });
    setMsg(`Viva scheduled for ${c.caseRef} on ${date} at ${time}, ${venue}.`);
  };

  const recordOutcome = (id: string) => {
    const o = outcome[id];
    if (!o) { setMsg("Choose an outcome first."); return; }
    store.recordVivaOutcome(id, o, corrections[id] ?? "");
    setMsg(`Viva outcome recorded: ${o}.`);
  };

  const myVivas = store.vivas.filter((v) => cases.some((c) => c.id === v.caseId));

  if (isLiveBackend) {
    return (
      <Shell>
        <h1 className="text-[28px] leading-tight font-bold text-navy-900">Viva Voce</h1>
        <div className="mt-5"><LiveEmpty title="No records yet" sub="Viva schedules will appear here once they are created in the live system." /></div>
      </Shell>
    );
  }
  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Viva Management</h1>
      <p className="mt-1 text-sm text-muted">Schedule viva voce examinations and record outcomes with corrections.</p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}
      {!canSchedule ? <div className="mt-4"><Denied action="Schedule a viva (Coordinator / CoE Staff / BASR Director only)" /></div> : null}

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Schedule a viva" sub="Date, time, venue and committee" />
          <form onSubmit={schedule} className="space-y-4 px-5 py-4">
            <Field label="Case">
              <select className={inputCls} value={caseId} onChange={(e) => setCaseId(e.target.value)}>
                {cases.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title}</option>)}
              </select>
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Date"><input className={inputCls} type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
              <Field label="Time"><input className={inputCls} type="time" value={time} onChange={(e) => setTime(e.target.value)} /></Field>
            </div>
            <Field label="Venue"><input className={inputCls} value={venue} onChange={(e) => setVenue(e.target.value)} /></Field>
            <Field label="Committee"><input className={inputCls} value={committee} onChange={(e) => setCommittee(e.target.value)} placeholder="e.g. Dr. A. Demo (chair), Dr. B. Demo, External Examiner Demo A" /></Field>
            <Btn type="submit"><Mic className="h-4 w-4" /> Schedule viva</Btn>
          </form>
        </Card>

        <Card>
          <CardHeader title="Scheduled vivas" sub={`${myVivas.length} viva(s) visible to you`} />
          <ul className="divide-y divide-slate-100 px-5">
            {myVivas.map((v) => (
              <li key={v.id} className="py-4">
                <p className="text-sm font-medium text-navy-900">{v.caseRef} — {v.date} {v.time}</p>
                <p className="text-xs text-muted">{v.venue} · Committee: {v.committee}</p>
                {v.outcome ? (
                  <p className="mt-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">Outcome: {v.outcome}{v.corrections ? ` — Corrections: ${v.corrections}` : ""}{v.recordedBy ? ` (recorded by ${v.recordedBy})` : ""}</p>
                ) : (
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <select className={`${inputCls} max-w-[220px]`} value={outcome[v.id] ?? ""} onChange={(e) => setOutcome({ ...outcome, [v.id]: e.target.value })}>
                      <option value="">Choose outcome…</option>
                      <option value="passed">Passed</option>
                      <option value="passed_with_corrections">Passed with corrections</option>
                      <option value="failed">Failed</option>
                      <option value="deferred">Deferred</option>
                    </select>
                    <input className={`${inputCls} max-w-xs`} placeholder="Corrections required…" value={corrections[v.id] ?? ""} onChange={(e) => setCorrections({ ...corrections, [v.id]: e.target.value })} />
                    <Btn variant="secondary" onClick={() => recordOutcome(v.id)}>Record outcome</Btn>
                  </div>
                )}
                <Badge tone={v.outcome ? "green" : "amber"}>{v.outcome ?? "scheduled"}</Badge>
              </li>
            ))}
            {myVivas.length === 0 ? <li className="py-4"><Empty title="No vivas scheduled" sub="Schedule the first viva with the form." /></li> : null}
          </ul>
        </Card>
      </div>
    </Shell>
  );
}
