"use client";
import { useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import { isLiveBackend } from "@/lib/api-client";
import { useStore } from "@/lib/store";
import { BASR_MEETING } from "@/lib/seed";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty, LiveEmpty } from "@/components/ui";
import { CalendarDays } from "lucide-react";

interface Meeting { id: string; ref: string; date: string; venue: string; chair: string; status: string; agenda: string[]; }

const SEED_MEETINGS: Meeting[] = [
  { id: "basr-mtg-001", ref: BASR_MEETING.meetingRef, date: BASR_MEETING.meetingDate, venue: BASR_MEETING.venue, chair: BASR_MEETING.chairperson, status: "held", agenda: ["TT-GU-DEMO-006 — synopsis (decided: approved with conditions)", "TT-GU-DEMO-005 — synopsis (pending)"] },
];

export default function BasrMeetingsPage() {
  const store = useStore();
  const [meetings, setMeetings] = useState<Meeting[]>(SEED_MEETINGS);
  const [date, setDate] = useState("");
  const [venue, setVenue] = useState("BASR Office, Ghazi University (demo)");
  const [chair, setChair] = useState("Director BASR (demo)");
  const [agendaText, setAgendaText] = useState("");
  const [msg, setMsg] = useState("");

  const create = (e: React.FormEvent) => {
    e.preventDefault();
    if (!date) { setMsg("Choose a meeting date."); return; }
    const ref = `BASR-DEMO-2026-${String(meetings.length + 1).padStart(2, "0")}`;
    const m: Meeting = { id: `basr-mtg-${Date.now()}`, ref, date, venue, chair, status: "scheduled", agenda: agendaText.split("\n").map((a) => a.trim()).filter(Boolean) };
    setMeetings([m, ...meetings]);
    store.logAudit("basr_meeting_created", `BASR meeting ${ref} scheduled for ${date} at ${venue}, chair ${chair}.`);
    setMsg(`Meeting ${ref} created for ${date}.`);
    setAgendaText("");
  };

  if (isLiveBackend) {
    return (
      <Shell>
        <h1 className="text-[28px] leading-tight font-bold text-navy-900">BASR Meetings</h1>
        <div className="mt-5"><LiveEmpty title="No records yet" sub="BASR meetings will appear here once they are scheduled in the live system." /></div>
      </Shell>
    );
  }
  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">BASR Meetings</h1>
      <p className="mt-1 text-sm text-muted">Meeting calendar and creation, with agenda items. All meetings are fictional demo records.</p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Create a meeting" sub="A reference number is generated automatically" />
          <form onSubmit={create} className="space-y-4 px-5 py-4">
            <Field label="Date"><input className={inputCls} type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
            <Field label="Venue"><input className={inputCls} value={venue} onChange={(e) => setVenue(e.target.value)} /></Field>
            <Field label="Chairperson"><input className={inputCls} value={chair} onChange={(e) => setChair(e.target.value)} /></Field>
            <Field label="Agenda (one item per line)"><textarea className={inputCls} rows={4} value={agendaText} onChange={(e) => setAgendaText(e.target.value)} placeholder="TT-GU-DEMO-00X — synopsis" /></Field>
            <Btn type="submit"><CalendarDays className="h-4 w-4" /> Create meeting</Btn>
          </form>
        </Card>

        <Card>
          <CardHeader title="Meetings" sub={`${meetings.length} meeting(s)`} />
          <ul className="divide-y divide-slate-100 px-5">
            {meetings.map((m) => (
              <li key={m.id} className="py-4">
                <p className="text-sm font-medium text-navy-900">{m.ref} <Badge tone={m.status === "held" ? "green" : "indigo"}>{m.status}</Badge></p>
                <p className="text-xs text-muted">{m.date} · {m.venue} · Chair: {m.chair}</p>
                <ul className="mt-2 list-disc pl-5 text-sm text-muted">
                  {m.agenda.map((a, i) => <li key={i}>{a}</li>)}
                  {m.agenda.length === 0 ? <li>No agenda items yet.</li> : null}
                </ul>
                <Link href="/basr/queue" className="mt-2 inline-block text-sm font-medium text-emerald-700 hover:underline">Open approval queue</Link>
              </li>
            ))}
            {meetings.length === 0 ? <li className="py-4"><Empty title="No meetings" sub="Create the first meeting with the form." /></li> : null}
          </ul>
        </Card>
      </div>
    </Shell>
  );
}
