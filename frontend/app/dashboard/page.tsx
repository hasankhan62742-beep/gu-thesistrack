"use client";
import Link from "next/link";
import Shell from "@/components/Shell";
import IntakePanel from "@/components/IntakePanel";
import { useStore, visibleCases, stageOf } from "@/lib/store";
import { DEPARTMENTS } from "@/lib/catalog";
import { isDemoMode } from "@/lib/api-client";
import { Card, CardHeader, Badge, ProgressBar } from "@/components/ui";
import { FolderKanban, Clock, CheckCircle2, AlertTriangle, ArrowRight, Landmark, GraduationCap, BookOpen } from "lucide-react";

export default function DashboardPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const total = cases.length;
  const avgProgress = total ? Math.round(cases.reduce((a, c) => a + c.progressPercent, 0) / total) : 0;
  const byStage = new Map<string, number>();
  cases.forEach((c) => byStage.set(c.currentStageId, (byStage.get(c.currentStageId) ?? 0) + 1));
  const basrQueue = store.live
    ? cases.filter((c) => store.liveBasrQueueRefs.includes(c.caseRef))
    : cases.filter((c) => ["stage-08", "stage-09", "stage-10"].includes(c.currentStageId));
  const nearComplete = cases.filter((c) => c.progressPercent >= 75);
  const pendingReviews = store.live ? store.liveSubmissions.filter((s) => s.status === "submitted").length : store.submissions.filter((s) => s.status === "submitted" || s.status === "under_review").length;
  const unread = store.notifications.filter((n) => !n.read).length;
  const role = store.user?.role;
  const roleLabel = store.user?.roleLabel ?? "";
  const tenantName = store.live ? "Ghazi University" : store.tenantId === "gu-tenant-001" ? "Ghazi University" : "Demo University — North Campus (fictional)";
  const deptActivity = DEPARTMENTS.map((d) => ({ dept: d, n: cases.filter((c) => c.departmentId === d.id).length }))
    .sort((a, b) => b.n - a.n);

  const kpis = [
    { icon: FolderKanban, label: "Cases visible to you", value: String(total), sub: tenantName },
    { icon: CheckCircle2, label: "Average progress", value: `${avgProgress}%`, sub: "Mean of visible cases" },
    { icon: Clock, label: "In BASR stages (8–10)", value: String(basrQueue.length), sub: "Awaiting BASR action" },
    { icon: AlertTriangle, label: "Submissions pending review", value: String(pendingReviews), sub: `${unread} unread notification${unread === 1 ? "" : "s"}` },
  ];

  return (
    <Shell>
      <div className="mb-6 flex items-center gap-4">
        {store.user?.avatarUrl ? (
          // Avatar is a data URL from the API — plain img, no optimizer.
          // eslint-disable-next-line @next/next/no-img-element
          <img src={store.user.avatarUrl} alt="" className="h-14 w-14 shrink-0 rounded-full object-cover ring-2 ring-gold" />
        ) : (
          <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-emerald-700 text-lg font-bold text-white ring-2 ring-gold">{(store.user?.name ?? "?").split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase()}</span>
        )}
        <div className="min-w-0">
          <h1 className="truncate text-[28px] leading-tight font-bold text-navy-900">Welcome, {store.user?.name}</h1>
          <p className="motion-safe:identity-blink mt-1 inline-block max-w-full truncate rounded-full bg-gold px-2 py-0.5 text-[11px] font-bold leading-tight text-navy-950">
            {store.user?.designation || roleLabel}
          </p>
          <p className="mt-1 text-sm text-muted">
            {roleLabel} dashboard · {tenantName} · {store.live ? "All figures below are computed from the live API — an empty production database shows zeros, never fabricated numbers." : "All figures below are computed from your data — nothing is fabricated."}
          </p>
        </div>
      </div>

      {/* Demo mode, nothing loaded yet: explicit opt-in, never automatic. */}
      {isDemoMode && cases.length === 0 && !store.demoLoaded ? (
        <Card className="mb-6 p-6">
          <p className="text-base font-semibold text-navy-900">No data loaded yet</p>
          <p className="mt-1 text-sm text-muted">
            This workspace starts empty. Load the fictional demo dataset to explore the app (15 GU cases, 25 scholars, 8 supervisors — clearly labelled DEMO, stored only in this browser), or sign out and use the live backend instead.
          </p>
          <div className="mt-4">
            <button type="button" onClick={() => store.loadDemoData()} className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800">Load demo data</button>
          </div>
        </Card>
      ) : null}

      {/* Intake: student starts their case / coordinator creates one. */}
      {store.live ? <IntakePanel /> : null}

      {/* Empty production database: honest empty state, not an error.
          (Student/coordinator/admin see the intake panel instead.) */}
      {store.live && cases.length === 0
        && role !== "student" && role !== "coordinator"
        && role !== "university_admin" && role !== "super_admin" ? (
        <Card className="mb-6 p-6">
          <p className="text-base font-semibold text-navy-900">No cases yet</p>
          <p className="mt-1 text-sm text-muted">No cases have been created in your tenant yet. Figures below show zeros until real cases exist.</p>
        </Card>
      ) : null}

      {/* Admin executive overview */}
      {(role === "super_admin" || role === "university_admin") ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[...kpis, { icon: GraduationCap, label: "Departments", value: String(DEPARTMENTS.length), sub: "Across 4 faculties" }].map((m) => (
              <Card key={m.label} className="p-5">
                <m.icon className="h-5 w-5 text-emerald-700" />
                <p className="tnum mt-3 text-2xl font-bold text-navy-900">{m.value}</p>
                <p className="text-sm font-medium text-navy-900">{m.label}</p>
                <p className="text-xs text-muted">{m.sub}</p>
              </Card>
            ))}
          </div>
          <div className="mt-6 grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader title="Department activity" sub="Cases per department in this tenant" />
              <ul className="divide-y divide-slate-100 px-5">
                {deptActivity.map(({ dept, n }) => (
                  <li key={dept.id} className="flex items-center justify-between py-3 text-sm">
                    <span className="text-navy-900">{dept.name}</span><Badge tone="indigo">{n} case{n === 1 ? "" : "s"}</Badge>
                  </li>
                ))}
              </ul>
            </Card>
            <Card>
              <CardHeader title="Critical actions" sub="Things that need a human decision now" />
              <ul className="divide-y divide-slate-100 px-5">
                <li className="py-3 text-sm"><Link href="/basr/queue" className="font-medium text-navy-900 hover:text-emerald-700">{basrQueue.length} case{basrQueue.length === 1 ? "" : "s"} in the BASR approval queue</Link><span className="block text-xs text-muted">Decisions are human-only; no auto-approve path.</span></li>
                <li className="py-3 text-sm"><Link href="/supervisor" className="font-medium text-navy-900 hover:text-emerald-700">{pendingReviews} submission{pendingReviews === 1 ? "" : "s"} pending supervisor review</Link><span className="block text-xs text-muted">Reviewer, timestamp and document version are recorded.</span></li>
                <li className="py-3 text-sm"><Link href="/reports" className="font-medium text-navy-900 hover:text-emerald-700">{nearComplete.length} case{nearComplete.length === 1 ? "" : "s"} at 75% progress or more</Link><span className="block text-xs text-muted">Nearing viva and degree processing.</span></li>
                <li className="py-3 text-sm"><Link href="/audit" className="font-medium text-navy-900 hover:text-emerald-700">Audit log and denied attempts</Link><span className="block text-xs text-muted">Every decision, transition and denial is written to the server audit log.</span></li>
              </ul>
            </Card>
          </div>
        </>
      ) : null}

      {/* BASR Director governance */}
      {role === "basr_director" ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { icon: Landmark, label: "Approval queue", value: String(basrQueue.length), sub: "Cases in BASR stages 8–10", href: "/basr/queue" },
            { icon: Clock, label: "Decisions on record", value: String(store.basrDecisions.length), sub: "Recorded BASR decisions", href: "/basr/decisions" },
            { icon: CheckCircle2, label: "Average progress", value: `${avgProgress}%`, sub: "Across visible cases", href: "/reports" },
            { icon: BookOpen, label: "Policy rules", value: String(store.rules.length), sub: "BASR-01..10, GU-BASR/109/26", href: "/policy" },
          ].map((m) => (
            <Link key={m.label} href={m.href}><Card className="p-5 transition hover:border-emerald-200">
              <m.icon className="h-5 w-5 text-emerald-700" />
              <p className="tnum mt-3 text-2xl font-bold text-navy-900">{m.value}</p>
              <p className="text-sm font-medium text-navy-900">{m.label}</p>
              <p className="text-xs text-muted">{m.sub}</p>
            </Card></Link>
          ))}
        </div>
      ) : null}

      {/* HoD */}
      {role === "hod" || role === "dean" ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {kpis.map((m) => (
            <Card key={m.label} className="p-5">
              <m.icon className="h-5 w-5 text-emerald-700" />
              <p className="tnum mt-3 text-2xl font-bold text-navy-900">{m.value}</p>
              <p className="text-sm font-medium text-navy-900">{m.label}</p>
              <p className="text-xs text-muted">{m.sub}</p>
            </Card>
          ))}
        </div>
      ) : null}

      {/* Supervisor daily workspace */}
      {role === "supervisor" || role === "co_supervisor" ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { icon: GraduationCap, label: "Your scholars", value: String(total), sub: "Assigned cases", href: "/supervisor" },
            { icon: AlertTriangle, label: "Pending reviews", value: String(pendingReviews), sub: "Submissions awaiting you", href: "/supervisor" },
            { icon: CheckCircle2, label: "Average progress", value: `${avgProgress}%`, sub: "Across your scholars", href: "/progress" },
            { icon: Clock, label: "Meetings recorded", value: String(store.meetings.length), sub: "Supervision meetings", href: "/progress" },
          ].map((m) => (
            <Link key={m.label} href={m.href}><Card className="p-5 transition hover:border-emerald-200">
              <m.icon className="h-5 w-5 text-emerald-700" />
              <p className="tnum mt-3 text-2xl font-bold text-navy-900">{m.value}</p>
              <p className="text-sm font-medium text-navy-900">{m.label}</p>
              <p className="text-xs text-muted">{m.sub}</p>
            </Card></Link>
          ))}
        </div>
      ) : null}

      {/* Student — reassuring, no admin-metric overload */}
      {role === "student" ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {cases.map((c) => {
            const st = stageOf(store, c.currentStageId);
            const next = store.stages.find((s) => s.order === (st?.order ?? 1) + 1);
            return (
              <Card key={c.id} className="p-5">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted">Where you stand</p>
                <h2 className="mt-1 text-[20px] font-semibold text-navy-900">{c.title}</h2>
                <p className="mt-1 text-sm text-muted">{c.caseRef} · Supervisor: {c.supervisorName}</p>
                <div className="mt-4">
                  <div className="mb-1 flex justify-between text-sm"><span className="text-navy-900">Progress</span><span className="tnum font-semibold text-navy-900">{c.progressPercent}%</span></div>
                  <ProgressBar value={c.progressPercent} />
                </div>
                <p className="mt-3 text-sm text-navy-900"><strong>Current stage:</strong> Stage {st?.order} — {st?.name} (owner: {st?.ownerRole})</p>
                <p className="mt-1 text-sm text-muted"><strong>What&apos;s done:</strong> {(st?.order ?? 1) - 1} of 28 stages complete. <strong>Next action:</strong> {next ? `move to Stage ${next.order} — ${next.name}` : "degree processing is complete"}. {next ? `The ${next.ownerRole} must act next.` : ""}</p>
                <p className="mt-1 text-sm text-muted"><strong>Deadline:</strong> stage SLA is {st?.slaDays ?? 0} days from stage start.</p>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Link href={`/cases/${c.id}`} className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3.5 py-2 text-sm font-medium text-white hover:bg-emerald-800">Open my research journey <ArrowRight className="h-4 w-4" /></Link>
                  <Link href="/journey" className="rounded-lg border border-line bg-white px-3.5 py-2 text-sm font-medium text-navy-900 hover:bg-paper">View 18-stage journey</Link>
                </div>
              </Card>
            );
          })}
          {cases.length === 0 ? <Card className="p-5"><p className="text-sm text-muted">No case yet — use “Start my research case” above once your profile is complete.</p></Card> : null}
        </div>
      ) : null}

      {/* Shared: pipeline + recent cases (not for students — they have the reassuring view above) */}
      {role !== "student" ? (
        <div className="mt-6 grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader title="Cases by stage" sub="Distribution of the cases visible to your role and tenant" action={<Link href="/cases" className="text-sm font-medium text-emerald-700 hover:underline">View all</Link>} />
            <div className="space-y-3 px-5 py-4">
              {[...byStage.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([stageId, n]) => {
                const st = stageOf(store, stageId);
                return (
                  <div key={stageId}>
                    <div className="mb-1 flex justify-between text-sm">
                      <span className="text-navy-900">Stage {st?.order} — {st?.name}</span>
                      <span className="tnum font-semibold text-navy-900">{n}</span>
                    </div>
                    <ProgressBar value={(n / Math.max(1, total)) * 100} />
                  </div>
                );
              })}
              {total === 0 ? <p className="text-sm text-muted">No cases are visible to this role in this tenant.</p> : null}
            </div>
          </Card>
          <Card>
            <CardHeader title="Your recent cases" sub="Highest-progress cases visible to you" />
            <ul className="divide-y divide-slate-100 px-5">
              {[...cases].sort((a, b) => b.progressPercent - a.progressPercent).slice(0, 5).map((c) => (
                <li key={c.id} className="py-3">
                  <Link href={`/cases/${c.id}`} className="group flex items-start justify-between gap-3">
                    <span>
                      <span className="block text-sm font-medium text-navy-900 group-hover:text-emerald-700">{c.title}</span>
                      <span className="mt-0.5 block text-xs text-muted">{c.caseRef} · {c.studentName} · {stageOf(store, c.currentStageId)?.name}</span>
                    </span>
                    <Badge tone={c.progressPercent >= 75 ? "green" : c.progressPercent >= 40 ? "indigo" : "amber"}>{c.progressPercent}%</Badge>
                  </Link>
                </li>
              ))}
              {total === 0 ? <li className="py-4 text-sm text-muted">No cases visible.</li> : null}
            </ul>
          </Card>
        </div>
      ) : null}

      {role !== "student" ? (
        <div className="mt-6 grid gap-4 lg:grid-cols-3">
          <Card className="p-5">
            <h3 className="font-semibold text-navy-900">BASR queue</h3>
            <p className="mt-1 text-sm text-muted">{basrQueue.length} case{basrQueue.length === 1 ? "" : "s"} in BASR stages.</p>
            <Link href="/basr/queue" className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-emerald-700 hover:underline">Open approval queue <ArrowRight className="h-4 w-4" /></Link>
          </Card>
          <Card className="p-5">
            <h3 className="font-semibold text-navy-900">Research journey</h3>
            <p className="mt-1 text-sm text-muted">The 28-stage workflow condensed into 18 milestones — same engine, clearer view.</p>
            <Link href="/journey" className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-emerald-700 hover:underline">Open the journey <ArrowRight className="h-4 w-4" /></Link>
          </Card>
          <Card className="p-5">
            <h3 className="font-semibold text-navy-900">Audit trail</h3>
            <p className="mt-1 text-sm text-muted">{store.live ? "Decisions, transitions, role changes and denials are recorded in the server audit log." : `${store.audit.length} audit entries recorded in this demo session.`}</p>
            <Link href="/audit" className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-emerald-700 hover:underline">Open audit logs <ArrowRight className="h-4 w-4" /></Link>
          </Card>
        </div>
      ) : null}
    </Shell>
  );
}
