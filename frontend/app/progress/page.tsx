"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { useStore, visibleCases } from "@/lib/store";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty, Loading, ProgressBar } from "@/components/ui";
import { api, isLiveBackend } from "@/lib/api-client";
import { CalendarDays } from "lucide-react";

const CATS = ["literature", "methodology", "data", "analysis", "writing"] as const;

export default function ProgressPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const [caseIdRaw, setCaseId] = useState("");
  const caseId = caseIdRaw || cases[0]?.id || "";
  const [busy, setBusy] = useState("");
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({});
  const [period, setPeriod] = useState("2026-Q1");
  const [vals, setVals] = useState<Record<string, number>>({ literature: 50, methodology: 40, data: 30, analysis: 20, writing: 25 });
  const [feedback, setFeedback] = useState("");
  const [meetingDate, setMeetingDate] = useState("");
  const [meetingNotes, setMeetingNotes] = useState("");
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const reports = store.progressReports.filter((r) => cases.some((c) => c.id === r.caseId));
  const meetings = store.meetings.filter((m) => cases.some((c) => c.id === m.caseId));

  const saveReport = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(""); setError("");
    const c = cases.find((x) => x.id === caseId);
    if (!c) { setError("Choose a case first."); return; }
    setBusy("report");
    const r = await store.addProgress({ caseId: c.id, caseRef: c.caseRef, period, literature: vals.literature, methodology: vals.methodology, data: vals.data, analysis: vals.analysis, writing: vals.writing, supervisorFeedback: feedback || undefined, meetingDate: meetingDate || undefined, createdBy: store.user?.name ?? "Demo user" });
    setBusy("");
    if (!r.ok) { setError(r.error ?? "Could not save the progress report."); return; }
    setMsg(`Progress report saved for ${c.caseRef} (${period}).`);
  };

  const saveMeeting = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(""); setError("");
    const c = cases.find((x) => x.id === caseId);
    if (!c || !meetingDate || !meetingNotes.trim()) { setError("Choose a date and write meeting notes."); return; }
    const r = await store.addMeeting({ caseId: c.id, caseRef: c.caseRef, date: meetingDate, notes: meetingNotes.trim(), recordedBy: store.user?.name ?? "Demo user" });
    if (!r.ok) { setError(r.error ?? "Could not record the meeting."); return; }
    setMsg(`Meeting record saved for ${c.caseRef} on ${meetingDate}.`);
    setMeetingNotes("");
  };

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Progress Reports</h1>
      <p className="mt-1 text-sm text-muted">Milestone percentages, supervisor feedback and meeting records — all computed from your entries, never fabricated.</p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}
      {error ? <p className="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p> : null}

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="New progress report" sub="Set a percentage for each milestone category" />
          <form onSubmit={saveReport} className="space-y-4 px-5 py-4">
            <Field label="Case">
              <select className={inputCls} value={caseId} onChange={(e) => setCaseId(e.target.value)}>
                {cases.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title}</option>)}
              </select>
            </Field>
            <Field label="Period">
              <input className={inputCls} value={period} onChange={(e) => setPeriod(e.target.value)} />
            </Field>
            {CATS.map((cat) => (
              <div key={cat}>
                <div className="mb-1 flex justify-between text-sm">
                  <label className="font-medium capitalize text-navy-900" htmlFor={`slider-${cat}`}>{cat}</label>
                  <span className="font-semibold text-navy-900">{vals[cat]}%</span>
                </div>
                <input id={`slider-${cat}`} type="range" min={0} max={100} value={vals[cat]} onChange={(e) => setVals({ ...vals, [cat]: Number(e.target.value) })} className="w-full accent-emerald-700" />
              </div>
            ))}
            <Field label="Supervisor feedback (optional)">
              <textarea className={inputCls} rows={3} value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="Feedback from the supervisor…" />
            </Field>
            <Field label="Meeting date (optional)">
              <input className={inputCls} type="date" value={meetingDate} onChange={(e) => setMeetingDate(e.target.value)} />
            </Field>
            <Btn type="submit" disabled={busy === "report"}>{busy === "report" ? "Saving…" : "Save progress report"}</Btn>
          </form>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader title="Saved reports" sub={`${reports.length} report(s)`} />
            <ul className="divide-y divide-slate-100 px-5">
              {reports.map((r) => (
                <li key={r.id} className="py-4">
                  <p className="text-sm font-medium text-navy-900">{r.caseRef} · {r.period} <span className="text-xs font-normal text-muted">by {r.createdBy}, {r.createdAt.slice(0, 10)}</span></p>
                  <div className="mt-2 space-y-2">
                    {CATS.map((cat) => (
                      <div key={cat} className="flex items-center gap-2 text-xs">
                        <span className="w-24 capitalize text-muted">{cat}</span>
                        <div className="flex-1"><ProgressBar value={r[cat]} /></div>
                        <span className="w-8 text-right font-semibold text-navy-900">{r[cat]}%</span>
                      </div>
                    ))}
                  </div>
                  {r.supervisorFeedback ? <p className="mt-2 text-xs text-slate-600">Feedback: {r.supervisorFeedback}</p> : null}
                  {isLiveBackend && ["supervisor", "co_supervisor", "coordinator", "university_admin", "super_admin"].some((x) => ((store.user?.roles ?? [store.user?.role ?? ""]) as string[]).includes(x)) ? (
                    <div className="mt-2 flex flex-wrap items-end gap-2">
                      <div className="min-w-[200px] flex-1">
                        <Field label="Supervisor feedback">
                          <input className={inputCls} value={reviewNotes[r.id] ?? ""} placeholder="Feedback for the student…"
                            onChange={(e) => setReviewNotes({ ...reviewNotes, [r.id]: e.target.value })} />
                        </Field>
                      </div>
                      <Btn variant="secondary" disabled={busy === r.id} onClick={async () => {
                        setBusy(r.id); setError(""); setMsg("");
                        try {
                          await api.reviewProgressReport(r.id, reviewNotes[r.id] ?? "", "reviewed");
                          await store.syncLiveData();
                          setMsg("Feedback saved on the progress report.");
                        } catch (e) { setError(e instanceof Error ? e.message : "Could not save feedback."); }
                        finally { setBusy(""); }
                      }}>{busy === r.id ? "Saving…" : "Save feedback"}</Btn>
                    </div>
                  ) : null}
                  {r.content ? <p className="mt-2 text-xs text-slate-600">{r.content}</p> : null}
                  {r.meetingDate ? <p className="mt-1 flex items-center gap-1 text-xs text-muted"><CalendarDays className="h-3.5 w-3.5" /> Meeting: {r.meetingDate}</p> : null}
                </li>
              ))}
              {reports.length === 0 ? <li className="py-4"><Empty title="No progress reports yet" sub="Save your first report with the form." /></li> : null}
            </ul>
          </Card>

          <Card>
            <CardHeader title="Meeting records" sub={`${meetings.length} record(s)`} />
            <form onSubmit={saveMeeting} className="space-y-3 border-b border-slate-100 px-5 py-4">
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Date"><input className={inputCls} type="date" value={meetingDate} onChange={(e) => setMeetingDate(e.target.value)} /></Field>
                <Field label="Notes"><input className={inputCls} value={meetingNotes} onChange={(e) => setMeetingNotes(e.target.value)} placeholder="What was discussed…" /></Field>
              </div>
              <Btn type="submit" variant="secondary">Record meeting</Btn>
            </form>
            <ul className="divide-y divide-slate-100 px-5">
              {meetings.map((m) => (
                <li key={m.id} className="py-3 text-sm">
                  <span className="font-medium text-navy-900">{m.caseRef} — {m.date}</span>
                  <span className="block text-slate-600">{m.notes}</span>
                  <span className="text-xs text-slate-400">Recorded by {m.recordedBy}</span>
                </li>
              ))}
              {meetings.length === 0 ? <li className="py-4 text-sm text-muted">No meeting records yet.</li> : null}
            </ul>
          </Card>
        </div>
      </div>
    </Shell>
  );
}
