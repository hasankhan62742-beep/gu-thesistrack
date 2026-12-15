"use client";
import { formatPkt } from "@/lib/datetime";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import JourneyTimeline from "@/components/JourneyTimeline";
import { useStore, visibleCases, stageOf } from "@/lib/store";
import { api as apiClient, isLiveBackend, type CaseCapabilities, type SupervisorDirectoryEntry } from "@/lib/api-client";
import { DEPARTMENTS, PROGRAMS } from "@/lib/catalog";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Loading, ProgressBar, SealBadge } from "@/components/ui";
import { CheckCircle2, Circle, Clock, AlertTriangle, ArrowRight, MessageSquare } from "lucide-react";

const TABS = ["Overview", "Timeline", "Student", "Supervisor", "Synopsis", "BASR Decisions", "Progress", "Documents", "Compliance", "Similarity", "Examiner & Viva", "Activity"] as const;
type Tab = (typeof TABS)[number];

type SimilarityReport = Awaited<ReturnType<typeof apiClient.listSimilarityReports>>[number];

// Similarity (Turnitin) report with a donut chart. Honest by design:
// the percentage shown is exactly the one stored on a recorded report;
// with no report the ring stays grey, the centre shows "—", and no
// percentage or source is ever invented. The similarity percentage
// never determines misconduct — a human reviews every report.
function SimilarityReportSection({ caseRef, live }: { caseRef: string; live: boolean }) {
  const [reports, setReports] = useState<SimilarityReport[] | null>(null);
  const [loadError, setLoadError] = useState("");
  useEffect(() => {
    if (!live) { setReports([]); return; }
    let cancelled = false;
    apiClient.listSimilarityReports()
      .then((rows) => { if (!cancelled) setReports(rows.filter((r) => r.case_ref === caseRef)); })
      .catch((e) => { if (!cancelled) { setReports([]); setLoadError(e instanceof Error ? e.message : "Could not load similarity reports."); } });
    return () => { cancelled = true; };
  }, [caseRef, live]);

  const latest = reports && reports.length > 0 ? reports[0] : null;
  const pct = latest ? Math.min(100, Math.max(0, latest.similarity_percent)) : null;
  const R = 70;
  const CIRC = 2 * Math.PI * R;
  const matched = pct === null ? 0 : (pct / 100) * CIRC;

  return (
    <Card className="p-6">
      <h2 className="text-[20px] font-semibold text-navy-900">Similarity Report (Turnitin)</h2>
      <p className="mt-2 text-sm text-muted">
        The similarity percentage shows how much of the thesis matches other sources.
        It never determines misconduct by itself — the supervisor and BASR review the
        highlighted sources and decide.
      </p>
      {reports === null ? (
        <p className="mt-4 text-sm text-muted">Loading similarity reports…</p>
      ) : (
        <div className="mt-5 flex flex-wrap items-start gap-8">
          <figure className="shrink-0">
            <svg width="180" height="180" viewBox="0 0 180 180" role="img"
              aria-label={pct === null
                ? "Similarity chart: no report available yet, so no percentage is shown."
                : `Similarity chart: ${pct}% matched content, ${100 - pct}% original content.`}>
              <circle cx="90" cy="90" r={R} fill="none" stroke="#E2E8F0" strokeWidth="22" />
              {pct !== null ? (
                <>
                  <circle cx="90" cy="90" r={R} fill="none" stroke="#1E7A46" strokeWidth="22"
                    strokeDasharray={`${CIRC - matched} ${matched}`} strokeDashoffset={CIRC * 0.25 - matched}
                    transform="rotate(0 90 90)" />
                  <circle cx="90" cy="90" r={R} fill="none" stroke="#EF7F22" strokeWidth="22"
                    strokeDasharray={`${matched} ${CIRC - matched}`} strokeDashoffset={CIRC * 0.25} />
                </>
              ) : null}
              <text x="90" y="88" textAnchor="middle" fontSize="30" fontWeight="700" fill="#192F59">
                {pct === null ? "—" : `${pct}%`}
              </text>
              <text x="90" y="112" textAnchor="middle" fontSize="12" fill="#64748B">Similarity</text>
            </svg>
            <figcaption className="mt-1 text-center text-xs text-muted">
              {pct === null ? "No similarity report yet" : `${pct}% matched · ${100 - pct}% original`}
            </figcaption>
          </figure>
          <div className="min-w-[260px] flex-1">
            {pct === null ? (
              <>
                <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-[#A34E08]">
                  Turnitin is not connected yet. When the university provides its Turnitin
                  licence/API access, the similarity report will appear here.
                </p>
                {loadError ? <p className="mt-2 text-xs text-muted">Reports could not be loaded ({loadError}).</p> : null}
                <h3 className="mt-4 font-semibold text-navy-900">Matched sources</h3>
                <p className="mt-1 text-sm text-muted">
                  No matched sources to show. Once a report is recorded, the highlighted
                  sources from that report will be listed here.
                </p>
              </>
            ) : (
              <>
                <h3 className="font-semibold text-navy-900">Breakdown</h3>
                <ul className="mt-2 space-y-1.5 text-sm">
                  <li className="flex items-center gap-2">
                    <span aria-hidden="true" className="inline-block h-3 w-3 rounded-sm" style={{ background: "#EF7F22" }} />
                    Matched content — <span className="tnum font-semibold text-navy-900">{pct}%</span>
                  </li>
                  <li className="flex items-center gap-2">
                    <span aria-hidden="true" className="inline-block h-3 w-3 rounded-sm" style={{ background: "#1E7A46" }} />
                    Original content — <span className="tnum font-semibold text-navy-900">{100 - pct}%</span>
                  </li>
                </ul>
                <h3 className="mt-4 font-semibold text-navy-900">Report details</h3>
                <dl className="mt-2 grid gap-2 text-sm sm:grid-cols-2">
                  <div><dt className="text-muted">Provider</dt><dd className="font-medium text-navy-900">{latest?.provider}</dd></div>
                  <div><dt className="text-muted">Report date</dt><dd className="font-medium text-navy-900">{latest?.report_date ?? "—"}</dd></div>
                  <div><dt className="text-muted">Reviewing officer</dt><dd className="font-medium text-navy-900">{latest?.reviewing_officer ?? "Not assigned yet"}</dd></div>
                  <div><dt className="text-muted">Review decision</dt><dd className="font-medium text-navy-900">{(latest?.review_decision ?? "pending").replace(/_/g, " ")}</dd></div>
                </dl>
                <h3 className="mt-4 font-semibold text-navy-900">Matched sources</h3>
                <p className="mt-1 text-sm text-muted">
                  The highlighted sources are in the provider&apos;s full report for this
                  case. Only the recorded percentage and review outcome are stored here;
                  no source is listed unless it comes from that report.
                </p>
                {reports.length > 1 ? (
                  <p className="mt-2 text-xs text-muted">{reports.length} reports recorded for this case; the chart shows the most recent one.</p>
                ) : null}
              </>
            )}
          </div>
        </div>
      )}
      <Link href="/integrity" className="mt-5 inline-block text-sm font-medium text-emerald-700 hover:underline">
        Open the Research Integrity workspace
      </Link>
    </Card>
  );
}

export default function CaseDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const store = useStore();
  const [tab, setTab] = useState<Tab>("Overview");
  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState("");
  const [returnReason, setReturnReason] = useState("");
  const [returnTarget, setReturnTarget] = useState<number | null>(null);
  const [moving, setMoving] = useState(false);
  const [moveError, setMoveError] = useState("");
  const [moveMsg, setMoveMsg] = useState("");
  // Per-record capabilities (borrow #4): in live mode the API tells this
  // page exactly what the signed-in user may do on this case, with a
  // reason for everything blocked — so no dead or unavailable control
  // is ever rendered as if it worked.
  const [caps, setCaps] = useState<CaseCapabilities | null>(null);
  const [capsError, setCapsError] = useState("");
  const rolesKey = (store.user?.roles ?? []).join(",");
  useEffect(() => {
    if (!isLiveBackend) return;
    let cancelled = false;
    const loadCaps = () => {
      apiClient.getCaseCapabilities(id)
        .then((c) => { if (!cancelled) setCaps(c); })
        .catch((e) => { if (!cancelled) setCapsError(e instanceof Error ? e.message : "Could not load capabilities."); });
    };
    loadCaps();
    // Buttons must enable without a page refresh when roles/assignment
    // change elsewhere: refetch capabilities when the tab regains focus
    // (Shell refreshes the session first) and whenever roles change.
    const onFocus = () => loadCaps();
    window.addEventListener("focus", onFocus);
    return () => { cancelled = true; window.removeEventListener("focus", onFocus); };
  }, [id, rolesKey]);
  // Persisted case comments (live mode).
  useEffect(() => {
    if (isLiveBackend) void store.loadCaseComments(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);
  // Supervisor assignment (live): directory + selection state.
  const [directory, setDirectory] = useState<SupervisorDirectoryEntry[]>([]);
  const [assignSup, setAssignSup] = useState<string | null>(null);
  const [assignCo, setAssignCo] = useState<string | null>(null);
  const [assignBusy, setAssignBusy] = useState(false);
  const [assignError, setAssignError] = useState("");
  const [assignMsg, setAssignMsg] = useState("");
  useEffect(() => {
    if (!isLiveBackend) return;
    let cancelled = false;
    apiClient.listSupervisors()
      .then((rows) => { if (!cancelled) setDirectory(rows); })
      .catch(() => { /* assignment card explains empty directory */ });
    return () => { cancelled = true; };
  }, []);
  const [stageHistory, setStageHistory] = useState<Awaited<ReturnType<typeof apiClient.getStageHistory>>>([]);
  const [commentBusy, setCommentBusy] = useState(false);
  useEffect(() => {
    if (!isLiveBackend) return;
    if (!store.cases.some((x) => x.id === id) && !store.syncing) void store.syncLiveData();
    apiClient.getStageHistory(id).then(setStageHistory).catch(() => setStageHistory([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);
  const c = store.cases.find((x) => x.id === id);
  const visible = visibleCases(store).some((x) => x.id === id);

  if ((!c || !visible) && store.syncing) {
    return (
      <Shell>
        <Card className="p-6"><Loading label="Loading case…" /></Card>
      </Shell>
    );
  }
  if (!c || !visible) {
    return (
      <Shell>
        <Card className="p-6">
          <h1 className="text-[28px] leading-tight font-bold text-navy-900">Case not available</h1>
          <p className="mt-2 text-sm text-muted">This case does not exist, belongs to another tenant, or is not visible to your current role. Students see only their own cases; external examiners see only assigned cases.</p>
          <Link href="/cases" className="mt-4 inline-block text-sm font-medium text-emerald-700 hover:underline">Back to cases</Link>
        </Card>
      </Shell>
    );
  }

  const st = stageOf(store, c.currentStageId);
  const curOrder = st?.order ?? 1;
  const docs = store.documents.filter((d) => d.caseId === c.id);
  const subs = store.live
    ? store.liveSubmissions.filter((s) => s.case_id === c.id).map((s) => ({
        id: s.id, kind: s.kind, title: s.file_name ?? s.kind, status: s.status,
        submittedAt: s.submitted_at ?? "", submittedBy: s.submitted_by_name ?? "",
        reviewer: s.reviewed_by_name ?? undefined, reviewNote: s.review_comment ?? undefined,
        version: s.version,
      }))
    : store.submissions.filter((s) => s.caseId === c.id);
  const synopsis = subs.find((s) => s.kind === "synopsis");
  const comments = store.comments.filter((x) => x.caseId === c.id);
  const history = store.audit.filter((a) => a.caseRef === c.caseRef).slice(0, 10);
  const nextStage = store.stages.find((s) => s.order === curOrder + 1);
  const deadline = st && c.stageEnteredAt ? new Date(new Date(c.stageEnteredAt).getTime() + st.slaDays * 86400000).toISOString().slice(0, 10) : "";
  const liveViva = store.live ? store.liveVivas.find((v) => v.case_id === c.id) : undefined;
  const viva = store.vivas.find((v) => v.caseId === c.id);
  const evals = store.evaluations.filter((e) => e.caseId === c.id);
  const liveEvals = store.live ? store.liveEvaluations.filter((e) => e.case_id === c.id) : [];
  const decisions = store.basrDecisions.filter((d) => d.caseId === c.id);
  const progress = store.progressReports.filter((r) => r.caseId === c.id);
  const meetings = store.meetings.filter((m) => m.caseId === c.id);
  const student = { email: c.studentEmail ?? undefined, status: c.status };

  const advanceBlocked = caps?.blockedActions.find((b) => b.action === "advance_stage")?.reason ?? null;
  const returnBlocked = caps?.blockedActions.find((b) => b.action === "return_stage")?.reason ?? null;
  const advance = async () => {
    setMoveError(""); setMoveMsg("");
    if (!nextStage) return;
    if (store.live) {
      setMoving(true);
      const r = await store.moveCaseStageLive(c.id, "advance", nextStage.order);
      setMoving(false);
      if (r.ok) { setMoveMsg(r.message ?? `Moved to stage ${nextStage.order} — ${nextStage.name}.`); void apiClient.getCaseCapabilities(id).then(setCaps).catch(() => {}); }
      else setMoveError(r.error ?? "Transition failed.");
      return;
    }
    const r = store.moveCaseStage(c.id, nextStage.id);
    if (r.ok) setMoveMsg(`Moved to stage ${nextStage.order} — ${nextStage.name}.`);
    else setMoveError(r.error ?? "Transition failed.");
  };
  const returnCase = async () => {
    setMoveError(""); setMoveMsg("");
    const target = returnTarget ?? curOrder - 1;
    if (target < 1) { setMoveError("This case is at the first stage; there is nowhere to return to."); return; }
    if (!returnReason.trim()) { setMoveError("A return requires a reason, recorded in the case history."); return; }
    if (store.live) {
      setMoving(true);
      const r = await store.moveCaseStageLive(c.id, "return", target, returnReason.trim());
      setMoving(false);
      if (r.ok) { setMoveMsg(r.message ?? `Returned to stage ${target}.`); setReturnReason(""); void apiClient.getCaseCapabilities(id).then(setCaps).catch(() => {}); }
      else setMoveError(r.error ?? "Return failed.");
      return;
    }
    setMoveError("Returns are recorded through the live API; demo mode moves forward only.");
  };

  return (
    <Shell>
      <Link href="/cases" className="text-sm font-medium text-emerald-700 hover:underline">← All cases</Link>
      <div className="mt-3 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[28px] leading-tight font-bold text-navy-900">{c.title}</h1>
          <p className="mt-1 text-sm text-muted">{c.caseRef} · {c.researchArea} · {c.departmentName ?? DEPARTMENTS.find((d) => d.id === c.departmentId)?.name} · {c.programLevel ?? PROGRAMS.find((p) => p.id === c.programId)?.name}</p>
        </div>
        <Badge tone="indigo">Stage {st?.order}: {st?.name}</Badge>
      </div>

      <div className="mt-4 flex gap-1 overflow-x-auto border-b border-line pb-0" role="tablist">
        {TABS.map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
            className={`whitespace-nowrap rounded-t-lg px-3 py-2 text-sm font-medium ${tab === t ? "border-b-2 border-emerald-700 bg-white text-emerald-800" : "text-muted hover:text-ink"}`}>
            {t}
          </button>
        ))}
      </div>

      <div className="mt-5">
        {tab === "Overview" ? (
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="p-5">
              <p className="text-sm text-muted">Scholar</p>
              <p className="font-semibold text-navy-900">{c.studentName}</p>
              <p className="text-sm text-muted">{c.registrationNo}</p>
              <p className="mt-3 text-sm text-muted">Supervisor</p>
              <p className="font-semibold text-navy-900">{c.supervisorName || "Not assigned yet"}</p>
              {c.coSupervisorName ? (<>
                <p className="mt-3 text-sm text-muted">Co-supervisor</p>
                <p className="font-semibold text-navy-900">{c.coSupervisorName}</p>
              </>) : null}
              {c.programLevel ? (<>
                <p className="mt-3 text-sm text-muted">Program</p>
                <p className="font-semibold text-navy-900">{c.programLevel}</p>
              </>) : null}
            </Card>
            <Card className="p-5">
              <p className="text-sm text-muted">Progress</p>
              <p className="tnum text-2xl font-bold text-navy-900">{c.progressPercent}%</p>
              <ProgressBar value={c.progressPercent} />
              <p className="mt-2 text-xs text-muted">Status: {c.status.replace(/_/g, " ")}</p>
            </Card>
            <Card className="p-5">
              <p className="text-sm text-muted">Current stage deadline</p>
              <p className="font-semibold text-navy-900">Stage SLA: {st?.slaDays ?? 0} days</p>
              <p className="text-sm text-muted">{c.stageEnteredAt ? `In stage since ${c.stageEnteredAt.slice(0, 10)} · SLA deadline ${deadline}` : "Stage entry date not recorded yet"}</p>
              <p className="mt-2 text-xs text-muted">Owner: {st?.ownerRole} · Escalates to: {st?.escalationRole}</p>
              {liveViva ? <p className="mt-2 text-sm text-muted">Viva: {formatPkt(liveViva.scheduled_at)}, {liveViva.venue ?? liveViva.mode}{liveViva.result ? ` — ${liveViva.result.outcome.replace(/_/g, " ")}` : ` (${liveViva.status})`}</p> : viva ? <p className="mt-2 text-sm text-muted">Viva: {viva.date} {viva.time}, {viva.venue}{viva.outcome ? ` — ${viva.outcome}` : ""}</p> : null}
            </Card>
            <Card className="p-5 lg:col-span-3">
              <h2 className="text-[20px] font-semibold text-navy-900">Advance the case</h2>
              {nextStage ? (
                <div className="mt-2">
                  <Btn disabled={moving || (store.live && Boolean(advanceBlocked))} title={store.live && advanceBlocked ? advanceBlocked : undefined} onClick={() => void advance()}>
                    {moving ? "Moving…" : <>Advance to stage {nextStage.order} — {nextStage.name} <ArrowRight className="h-4 w-4" /></>}
                  </Btn>
                  {store.live && advanceBlocked ? <p className="mt-2 text-xs text-[#A34E08]">{advanceBlocked}</p> : null}
                  <p className="mt-2 text-xs text-muted">Transitions are validated by the server: forward by exactly one stage, stage-owner role only, required documents checked, and the BASR gate (stage 10) is crossed only by a recorded BASR decision.</p>
                </div>
              ) : <p className="text-sm text-muted">This case is at the final stage.</p>}
              {curOrder > 1 ? (
                <div className="mt-4 border-t border-line pt-4">
                  <p className="text-sm font-medium text-navy-900">Return the case</p>
                  <div className="mt-2 grid gap-2 md:grid-cols-[220px_1fr_auto]">
                    <select className={inputCls} value={returnTarget ?? curOrder - 1} onChange={(e) => setReturnTarget(Number(e.target.value))}>
                      {store.stages.filter((x) => x.order < curOrder).map((x) => (
                        <option key={x.id} value={x.order}>Stage {x.order} — {x.name}</option>
                      ))}
                    </select>
                    <input className={inputCls} placeholder="Reason for return (recorded in history)" value={returnReason} onChange={(e) => setReturnReason(e.target.value)} />
                    <Btn variant="secondary" disabled={moving || (store.live && Boolean(returnBlocked))} title={store.live && returnBlocked ? returnBlocked : undefined} onClick={() => void returnCase()}>Return case</Btn>
                  </div>
                  {store.live && returnBlocked ? <p className="mt-2 text-xs text-[#A34E08]">{returnBlocked}</p> : null}
                </div>
              ) : null}
              {moveError ? <p className="mt-2 flex items-center gap-1.5 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700"><AlertTriangle className="h-4 w-4" />{moveError}</p> : null}
              {moveMsg ? <p className="mt-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{moveMsg}</p> : null}
              <p className="mt-4 text-xs text-muted">Note: BASR decisions are recorded only in the BASR workspace by the BASR Director role — never from this page.</p>
            </Card>
            {store.live ? (
              <Card className="p-5 lg:col-span-3">
                <h2 className="text-[20px] font-semibold text-navy-900">What you can do here</h2>
                {capsError ? (
                  <p className="mt-2 text-sm text-muted">Capabilities could not be loaded ({capsError}). Actions below are not shown rather than guessed.</p>
                ) : !caps ? (
                  <p className="mt-2 text-sm text-muted">Loading your permissions for this case…</p>
                ) : (
                  <div className="mt-3 grid gap-4 sm:grid-cols-2">
                    <div>
                      <p className="text-sm font-medium text-navy-900">Available to you</p>
                      <ul className="mt-1 space-y-1 text-sm text-muted">
                        {caps.allowedActions.map((a) => <li key={a}>✓ {a.replace(/_/g, " ")}</li>)}
                        {caps.allowedActions.length === 0 ? <li>Nothing — see the blocked list.</li> : null}
                      </ul>
                    </div>
                    <div>
                      <p className="text-sm font-medium text-navy-900">Not available — and why</p>
                      <ul className="mt-1 space-y-1 text-sm text-muted">
                        {caps.blockedActions.map((b) => <li key={b.action}><span className="font-medium text-navy-900">{b.action.replace(/_/g, " ")}</span> — {b.reason}</li>)}
                        {caps.blockedActions.length === 0 ? <li>Nothing is blocked.</li> : null}
                      </ul>
                    </div>
                  </div>
                )}
                <p className="mt-3 text-xs text-muted">Computed by the live API from your role, your assignment to this case and its workflow state. Blocked actions are shown with their reason instead of appearing as working controls.</p>
              </Card>
            ) : null}
          </div>
        ) : null}

        {tab === "Timeline" ? (
          <Card>
            <CardHeader title="Research Journey — 18 milestones" sub="Condensed view of the 28-stage workflow engine (same stages, owners, deadlines and documents)" />
            <div className="px-5 py-4"><JourneyTimeline c={c} /></div>
            <div className="border-t border-line px-5 py-4">
              <h3 className="font-semibold text-navy-900">Full 28-stage timeline</h3>
              <ol className="mt-3 max-h-[420px] space-y-1 overflow-y-auto">
                {store.stages.map((s) => {
                  const done = s.order < curOrder;
                  const active = s.order === curOrder;
                  return (
                    <li key={s.id} className={`flex items-start gap-3 rounded-lg px-3 py-2 ${active ? "bg-emerald-50" : ""}`}>
                      {done ? <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-success" /> : active ? <Clock className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700" /> : <Circle className="mt-0.5 h-5 w-5 shrink-0 text-slate-300" />}
                      <div className="min-w-0 flex-1">
                        <p className={`text-sm font-medium ${active ? "text-emerald-800" : "text-navy-900"}`}>{s.order}. {s.name} {active ? <Badge tone="indigo">current</Badge> : null}</p>
                        <p className="text-xs text-muted">Owner: {s.ownerRole} · SLA {s.slaDays} days · Escalation: {s.escalationRole}{s.mandatoryApproval ? " · Mandatory approval" : ""}</p>
                      </div>
                    </li>
                  );
                })}
              </ol>
            </div>
          </Card>
        ) : null}

        {tab === "Student" ? (
          <Card className="p-6">
            <h2 className="text-[20px] font-semibold text-navy-900">{c.studentName}</h2>
            <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
              <div><dt className="text-muted">Registration no</dt><dd className="tnum font-medium text-navy-900">{c.registrationNo}</dd></div>
              <div><dt className="text-muted">Program</dt><dd className="font-medium text-navy-900">{c.programLevel ?? PROGRAMS.find((p) => p.id === c.programId)?.name ?? "—"}</dd></div>
              <div><dt className="text-muted">Department</dt><dd className="font-medium text-navy-900">{c.departmentName ?? DEPARTMENTS.find((d) => d.id === c.departmentId)?.name ?? "—"}</dd></div>
              <div><dt className="text-muted">Email</dt><dd className="font-medium text-navy-900">{student?.email ?? "—"}</dd></div>
              <div><dt className="text-muted">Status</dt><dd><Badge tone="green">{student?.status ?? c.status}</Badge></dd></div>
              <div><dt className="text-muted">Research area</dt><dd className="font-medium text-navy-900">{c.researchArea}</dd></div>
            </dl>
            <p className="mt-4 text-sm text-muted">Scholar details are shown from the live record where available.</p>
          </Card>
        ) : null}

        {tab === "Supervisor" ? (
          <Card className="p-6">
            <h2 className="text-[20px] font-semibold text-navy-900">{c.supervisorName || "No supervisor assigned yet"}</h2>
            <p className="mt-1 text-sm text-muted">Supervisor of {c.caseRef}{c.coSupervisorName ? ` · Co-supervisor: ${c.coSupervisorName}` : ""}. Assigned scholars, pending reviews and meeting records live in the Supervisor Workspace.</p>
            {store.live && ["coordinator", "hod", "dean", "university_admin", "super_admin"].some((r) => (store.user?.roles?.length ? store.user.roles : [store.user?.role ?? ""]).includes(r)) ? (
              <div className="mt-5 border-t border-line pt-4">
                <p className="text-sm font-medium text-navy-900">Assign / change supervisor</p>
                {directory.length === 0 ? (
                  <p className="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-[#A34E08]">
                    No supervisor records yet. A teacher with the supervisor
                    role must complete My Profile (designation and
                    department) before they can be assigned.
                  </p>
                ) : (
                  <div className="mt-3 grid gap-3 md:grid-cols-[1fr_1fr_auto] md:items-end">
                    <Field label="Supervisor">
                      <select className={inputCls}
                        value={assignSup ?? c.supervisorId ?? ""}
                        onChange={(e) => setAssignSup(e.target.value)}>
                        <option value="">Not assigned</option>
                        {directory.filter((d) => d.kind === "supervisor").map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.name}{d.designation ? ` — ${d.designation}` : ""}{d.department_name ? ` · ${d.department_name}` : ""}
                          </option>
                        ))}
                      </select>
                    </Field>
                    <Field label="Co-supervisor">
                      <select className={inputCls}
                        value={assignCo ?? c.coSupervisorId ?? ""}
                        onChange={(e) => setAssignCo(e.target.value)}>
                        <option value="">None</option>
                        {directory.filter((d) => d.kind === "co_supervisor").map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.name}{d.designation ? ` — ${d.designation}` : ""}{d.department_name ? ` · ${d.department_name}` : ""}
                          </option>
                        ))}
                      </select>
                    </Field>
                    <Btn disabled={assignBusy} onClick={() => void (async () => {
                      setAssignError(""); setAssignMsg(""); setAssignBusy(true);
                      try {
                        await apiClient.assignSupervisor(c.id, {
                          supervisor_id: (assignSup ?? c.supervisorId ?? "") || null,
                          co_supervisor_id: (assignCo ?? c.coSupervisorId ?? "") || null,
                        });
                        await store.syncLiveData();
                        void apiClient.getCaseCapabilities(id).then(setCaps).catch(() => {});
                        setAssignMsg("Supervisor assignment saved. The student and supervisor have been notified in-app.");
                      } catch (e) {
                        setAssignError(e instanceof Error ? e.message : "Assignment failed.");
                      } finally { setAssignBusy(false); }
                    })()}>
                      {assignBusy ? "Saving…" : "Save assignment"}
                    </Btn>
                  </div>
                )}
                {assignError ? <p className="mt-2 flex items-center gap-1.5 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700"><AlertTriangle className="h-4 w-4" />{assignError}</p> : null}
                {assignMsg ? <p className="mt-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{assignMsg}</p> : null}
              </div>
            ) : null}
            <div className="mt-4 flex flex-wrap gap-2">
              <Link href="/supervisor" className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800">Open Supervisor Workspace</Link>
              <Link href="/progress" className="rounded-lg border border-line bg-white px-4 py-2 text-sm font-medium text-navy-900 hover:bg-paper">Progress reports &amp; meetings ({progress.length} reports, {meetings.length} meetings)</Link>
            </div>
            <ul className="mt-4 divide-y divide-slate-100">
              {meetings.map((m) => <li key={m.id} className="py-2 text-sm"><span className="font-medium text-navy-900">{m.date}</span> — {m.notes} <span className="text-xs text-muted">(recorded by {m.recordedBy})</span></li>)}
              {meetings.length === 0 ? <li className="py-2 text-sm text-muted">No meeting records yet.</li> : null}
            </ul>
          </Card>
        ) : null}

        {tab === "Synopsis" ? (
          <Card className="p-6">
            <h2 className="text-[20px] font-semibold text-navy-900">Synopsis</h2>
            {synopsis ? (
              <div className="mt-3 text-sm">
                <p className="font-medium text-navy-900">{synopsis.title} <Badge tone={synopsis.status === "approved" || synopsis.status === "accepted" ? "green" : synopsis.status === "revision_requested" || synopsis.status === "returned" ? "red" : "amber"}>{synopsis.status.replace("_", " ")}</Badge></p>
                <p className="mt-1 text-muted">Submitted {synopsis.submittedAt.slice(0, 10)} by {synopsis.submittedBy}{synopsis.reviewer ? ` · Reviewed by ${synopsis.reviewer}` : ""}{synopsis.reviewNote ? ` — ${synopsis.reviewNote}` : ""}</p>
              </div>
            ) : <p className="mt-3 text-sm text-muted">No synopsis submitted yet for this case.</p>}
            <p className="mt-3 text-sm text-muted">Thesis title: {c.title}. The full synopsis document, when uploaded, appears in the Documents tab with its version.</p>
            <Link href="/submissions" className="mt-4 inline-block rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800">Go to Submission Center</Link>
          </Card>
        ) : null}

        {tab === "BASR Decisions" ? (
          <Card className="p-6">
            <h2 className="text-[20px] font-semibold text-navy-900">BASR Decisions</h2>
            <ul className="mt-3 divide-y divide-slate-100">
              {decisions.map((d) => (
                <li key={d.id} className="py-3 text-sm">
                  <span className="font-medium text-navy-900">{d.decision.replace(/_/g, " ")}</span> <Badge tone={d.decision === "approved" || d.decision === "approved_with_conditions" ? "green" : d.decision === "rejected" ? "red" : "amber"}>{d.approvalRef}</Badge>
                  <span className="block text-xs text-muted">{d.date} · Meeting {d.meetingRef} · By {d.decisionMaker}</span>
                  <span className="block text-muted">{d.remarks}</span>
                  {d.conditions ? <span className="block text-muted">Conditions: {d.conditions}</span> : null}
                  {store.live ? <span className="mt-1 block"><SealBadge configured={d.sealConfigured} sealed={d.sealed} /></span> : null}
                </li>
              ))}
              {decisions.length === 0 ? <li className="py-3 text-sm text-muted">No BASR decision recorded for this case yet.</li> : null}
            </ul>
            <Link href="/basr/queue" className="mt-4 inline-block text-sm font-medium text-emerald-700 hover:underline">Open the BASR Approval Queue</Link>
          </Card>
        ) : null}

        {tab === "Progress" ? (
          <Card className="p-6">
            <h2 className="text-[20px] font-semibold text-navy-900">Progress</h2>
            {progress.length === 0 ? <p className="mt-3 text-sm text-muted">No progress reports yet for this case.</p> : progress.map((r) => (
              <div key={r.id} className="mt-3 rounded-lg border border-line p-4">
                <p className="text-sm font-medium text-navy-900">{r.period} <span className="text-xs font-normal text-muted">by {r.createdBy}, {r.createdAt.slice(0, 10)}</span></p>
                <div className="mt-2 space-y-2">
                  {(["literature", "methodology", "data", "analysis", "writing"] as const).map((cat) => (
                    <div key={cat} className="flex items-center gap-2 text-xs">
                      <span className="w-24 capitalize text-muted">{cat}</span>
                      <div className="flex-1"><ProgressBar value={r[cat]} /></div>
                      <span className="tnum w-8 text-right font-semibold text-navy-900">{r[cat]}%</span>
                    </div>
                  ))}
                </div>
                {r.supervisorFeedback ? <p className="mt-2 text-xs text-muted">Feedback: {r.supervisorFeedback}</p> : null}
              </div>
            ))}
            <Link href="/progress" className="mt-4 inline-block text-sm font-medium text-emerald-700 hover:underline">Open Progress Reports</Link>
          </Card>
        ) : null}

        {tab === "Documents" ? (
          <Card className="p-6">
            <h2 className="text-[20px] font-semibold text-navy-900">Documents</h2>
            <ul className="mt-3 divide-y divide-slate-100">
              {docs.map((d) => (
                <li key={d.id} className="py-3 text-sm">
                  <span className="font-medium text-navy-900">{d.name}</span> <Badge tone={d.status === "approved" ? "green" : d.status === "revision_requested" ? "red" : "amber"}>{d.status.replace("_", " ")}</Badge>
                  <span className="block text-xs text-muted">v{d.version} · {d.category} · {d.fileType} · {d.sizeKb} KB · {d.uploadedBy} · {d.uploadedAt.slice(0, 10)}</span>
                  {store.live ? (
                    <button type="button" className="mt-1 text-sm font-medium text-emerald-700 hover:underline"
                      onClick={async () => {
                        try {
                          const { download_url } = await apiClient.downloadDocument(d.id);
                          window.open(download_url, "_blank", "noopener");
                        } catch (e) { setMoveError(e instanceof Error ? e.message : "Could not create a download link."); }
                      }}>
                      Download (signed link)
                    </button>
                  ) : null}
                </li>
              ))}
              {docs.length === 0 ? <li className="py-3 text-sm text-muted">No documents uploaded yet.</li> : null}
            </ul>
            <Link href="/documents" className="mt-4 inline-block rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800">Open Document Center</Link>
          </Card>
        ) : null}

        {tab === "Compliance" ? (
          <Card className="p-6">
            <h2 className="text-[20px] font-semibold text-navy-900">Compliance</h2>
            <p className="mt-2 text-sm text-muted">Run the 10 BASR rules (GU-BASR/109/26) against this case&apos;s draft text in the Compliance Assistant. The score is informational only; a human must verify.</p>
            <Link href="/compliance" className="mt-4 inline-block rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800">Open Compliance Assistant</Link>
            <p className="mt-3 text-sm text-muted">Submissions for this case: {subs.length} ({subs.map((s) => `${s.kind.replace("_", " ")}: ${s.status.replace("_", " ")}`).join("; ") || "none"}).</p>
          </Card>
        ) : null}

        {tab === "Similarity" ? (
          <SimilarityReportSection caseRef={c.caseRef} live={store.live} />
        ) : null}

        {tab === "Examiner & Viva" ? (
          <Card className="p-6">
            <h2 className="text-[20px] font-semibold text-navy-900">Examiner &amp; Viva</h2>
            {liveViva ? (
              <div className="mt-3 text-sm">
                <p className="font-medium text-navy-900">Viva: {formatPkt(liveViva.scheduled_at)} · {liveViva.mode.replace(/_/g, " ")}{liveViva.venue ? ` · ${liveViva.venue}` : ""}</p>
                {liveViva.panel.length ? <p className="text-muted">Panel: {liveViva.panel.map((p) => p.name).join(", ")}</p> : null}
                <p className="text-muted">Status: {liveViva.status}{liveViva.result ? ` · Result: ${liveViva.result.outcome.replace(/_/g, " ")}${liveViva.result.corrections_required ? ` — Corrections: ${liveViva.result.corrections_required}` : ""}` : ""}</p>
                {liveViva.result ? <p className="mt-1"><SealBadge configured={liveViva.result.seal_configured} sealed={liveViva.result.sealed} /></p> : null}
              </div>
            ) : viva ? (
              <div className="mt-3 text-sm">
                <p className="font-medium text-navy-900">Viva: {viva.date} {viva.time}, {viva.venue}</p>
                <p className="text-muted">Committee: {viva.committee}</p>
                <p className="text-muted">Outcome: {viva.outcome ?? "scheduled"}{viva.corrections ? ` — Corrections: ${viva.corrections}` : ""}</p>
              </div>
            ) : <p className="mt-3 text-sm text-muted">No viva scheduled for this case yet.</p>}
            <div className="mt-4">
              <p className="font-semibold text-navy-900">Examiner evaluations</p>
              {store.live ? (
                liveEvals.length === 0 ? <p className="mt-1 text-sm text-muted">No evaluation visible yet. Students see an outcome only after the coordinator releases it, and never see the examiner&apos;s identity.</p>
                : liveEvals.map((e) => (
                  <p key={e.id} className="mt-1 text-sm text-muted">{e.examiner_name ?? "External examiner"}: {(e.recommendation ?? "pending").replace(/_/g, " ")} ({e.status}{e.released_at ? ", released" : ""}){e.comments ? ` — ${e.comments}` : ""}</p>
                ))
              ) : evals.length === 0 ? <p className="mt-1 text-sm text-muted">No evaluation submitted yet.</p> : evals.map((e) => (
                <p key={e.id} className="mt-1 text-sm text-muted">{e.examiner}: {e.recommendation} (originality {e.originality}/10, methodology {e.methodology}/10, presentation {e.presentation}/10){e.comments ? ` — ${e.comments}` : ""}</p>
              ))}
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <Link href="/examiner" className="rounded-lg border border-line bg-white px-4 py-2 text-sm font-medium text-navy-900 hover:bg-paper">Examiner Workspace</Link>
              <Link href="/viva" className="rounded-lg border border-line bg-white px-4 py-2 text-sm font-medium text-navy-900 hover:bg-paper">Viva Management</Link>
            </div>
          </Card>
        ) : null}

        {tab === "Activity" ? (
          <Card className="p-6">
            <h2 className="text-[20px] font-semibold text-navy-900">Activity</h2>
            <ul className="mt-3 divide-y divide-slate-100">
              {store.live ? stageHistory.map((h) => (
                <li key={h.id} className="py-2.5 text-sm">
                  <span className="font-medium text-navy-900">{h.action.replace(/_/g, " ")}{h.from_stage_order && h.to_stage_order ? ` — stage ${h.from_stage_order} → ${h.to_stage_order}` : ""}</span>
                  <span className="block text-xs text-muted">{(h.created_at ?? "").slice(0, 16).replace("T", " ")} · {h.actor_email ?? ""}{h.reason ? ` — ${h.reason}` : ""}</span>
                </li>
              )) : null}
              {store.live && stageHistory.length === 0 ? <li className="py-3 text-sm text-muted">No stage history recorded yet.</li> : null}
              {!store.live ? history.map((a) => (
                <li key={a.id} className="py-2.5 text-sm">
                  <span className="font-medium text-navy-900">{a.action.replace(/_/g, " ")}</span>
                  <span className="block text-xs text-muted">{a.at.slice(0, 16).replace("T", " ")} · {a.actor} ({a.role}) — {a.detail}</span>
                </li>
              )) : null}
              {!store.live && history.length === 0 ? <li className="py-3 text-sm text-muted">No history recorded yet.</li> : null}
            </ul>
            <h3 className="mt-5 font-semibold text-navy-900">Comments</h3>
            <ul className="mt-2 space-y-3">
              {comments.map((cm) => (
                <li key={cm.id} className="flex gap-2 text-sm">
                  <MessageSquare className="mt-0.5 h-4 w-4 shrink-0 text-muted" />
                  <span><span className="font-medium text-navy-900">{cm.by}</span> <span className="text-xs text-muted">{cm.at.slice(0, 16).replace("T", " ")}</span><span className="block text-muted">{cm.text}</span></span>
                </li>
              ))}
              {comments.length === 0 ? <li className="text-sm text-muted">No comments yet.</li> : null}
            </ul>
            <form className="mt-4 flex gap-2" onSubmit={(e) => {
              e.preventDefault();
              if (!comment.trim()) return;
              setCommentError("");
              setCommentBusy(true);
              void store.addComment(c.id, comment.trim()).then((r) => {
                setCommentBusy(false);
                if (r.ok) setComment("");
                else setCommentError(r.error ?? "Could not post the comment.");
              });
            }}>
              <input className={inputCls} value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Add a comment…" />
              <Btn type="submit" disabled={commentBusy}>{commentBusy ? "Posting…" : "Post"}</Btn>
            </form>
            {commentError ? <p className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{commentError}</p> : null}
          </Card>
        ) : null}
      </div>
    </Shell>
  );
}
