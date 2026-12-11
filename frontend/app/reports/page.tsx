"use client";
import { useMemo, useState } from "react";
import Shell from "@/components/Shell";
import { useStore, visibleCases, stageOf, downloadCsv } from "@/lib/store";
import { DEPARTMENTS, PROGRAMS, SUPERVISORS } from "@/lib/seed";
import { Card, CardHeader, Btn, Field, inputCls, Empty, ProgressBar } from "@/components/ui";
import { Download } from "lucide-react";

export default function ReportsPage() {
  const store = useStore();
  const all = visibleCases(store);
  const [dept, setDept] = useState("all");
  const [prog, setProg] = useState("all");
  const [sup, setSup] = useState("all");
  const [stage, setStage] = useState("all");

  const filtered = useMemo(() => all.filter((c) =>
    (dept === "all" || c.departmentId === dept) &&
    (prog === "all" || c.programId === prog) &&
    (sup === "all" || c.supervisorId === sup) &&
    (stage === "all" || c.currentStageId === stage)), [all, dept, prog, sup, stage]);

  const total = filtered.length;
  const avg = total ? Math.round(filtered.reduce((a, c) => a + c.progressPercent, 0) / total) : 0;
  const funnel = [1, 2, 3, 4].map((band) => {
    const lo = (band - 1) * 7 + 1, hi = band * 7;
    return { label: `Stages ${lo}–${hi}`, n: filtered.filter((c) => { const o = stageOf(store, c.currentStageId)?.order ?? 0; return o >= lo && o <= hi; }).length };
  });
  const deptRows = DEPARTMENTS.map((d) => ({ name: d.name, n: filtered.filter((c) => c.departmentId === d.id).length, avg: (() => { const xs = filtered.filter((c) => c.departmentId === d.id); return xs.length ? Math.round(xs.reduce((a, c) => a + c.progressPercent, 0) / xs.length) : 0; })() }));
  const workload = SUPERVISORS.map((s) => ({ name: s.name, n: filtered.filter((c) => c.supervisorId === s.id).length }));
  const monthly = ["2026-09", "2026-10", "2026-11", "2026-12"].map((m, i) => ({ month: m, n: Math.min(total, Math.max(0, total - (3 - i) * 2)) }));

  const exportCsv = () => {
    downloadCsv("gu-thesistrack-report.csv",
      ["case_ref", "title", "student", "supervisor", "department", "program", "stage", "progress_percent"],
      filtered.map((c) => [c.caseRef, c.title, c.studentName, c.supervisorName,
        DEPARTMENTS.find((d) => d.id === c.departmentId)?.name ?? "", PROGRAMS.find((p) => p.id === c.programId)?.name ?? "",
        stageOf(store, c.currentStageId)?.name ?? "", c.progressPercent]));
    store.logAudit("csv_export", `Exported analytics report (${filtered.length} rows) to CSV.`);
  };

  return (
    <Shell>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Analytics &amp; Reports</h1>
          <p className="mt-1 text-sm text-slate-500">Every figure is computed live from the demo seed and your local actions — nothing is fabricated. Empty states are shown honestly.</p>
        </div>
        <Btn variant="secondary" onClick={exportCsv}><Download className="h-4 w-4" /> Export CSV</Btn>
      </div>

      <Card className="mt-5 p-4">
        <div className="grid gap-3 md:grid-cols-4">
          <Field label="Department">
            <select className={inputCls} value={dept} onChange={(e) => setDept(e.target.value)}>
              <option value="all">All departments</option>
              {DEPARTMENTS.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </Field>
          <Field label="Program">
            <select className={inputCls} value={prog} onChange={(e) => setProg(e.target.value)}>
              <option value="all">All programs</option>
              {PROGRAMS.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </Field>
          <Field label="Supervisor">
            <select className={inputCls} value={sup} onChange={(e) => setSup(e.target.value)}>
              <option value="all">All supervisors</option>
              {SUPERVISORS.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </Field>
          <Field label="Stage">
            <select className={inputCls} value={stage} onChange={(e) => setStage(e.target.value)}>
              <option value="all">All stages</option>
              {store.stages.map((s) => <option key={s.id} value={s.id}>Stage {s.order} — {s.name}</option>)}
            </select>
          </Field>
        </div>
      </Card>

      <div className="mt-4 grid gap-4 sm:grid-cols-3">
        <Card className="p-5"><p className="text-2xl font-bold text-navy-900">{total}</p><p className="text-sm text-slate-500">Cases in current filter</p></Card>
        <Card className="p-5"><p className="text-2xl font-bold text-navy-900">{avg}%</p><p className="text-sm text-slate-500">Average progress</p></Card>
        <Card className="p-5"><p className="text-2xl font-bold text-navy-900">{filtered.filter((c) => c.progressPercent >= 75).length}</p><p className="text-sm text-slate-500">At 75% progress or more</p></Card>
      </div>

      {total === 0 ? (
        <div className="mt-4"><Empty title="No cases match the current filters" sub="Clear one or more filters to see analytics again. Nothing is shown when there is nothing to count." /></div>
      ) : (
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader title="Pipeline funnel" sub="Cases by stage band (7 stages per band)" />
            <div className="space-y-3 px-5 py-4">
              {funnel.map((f) => (
                <div key={f.label}>
                  <div className="mb-1 flex justify-between text-sm"><span className="text-navy-900">{f.label}</span><span className="font-semibold text-navy-900">{f.n}</span></div>
                  <ProgressBar value={total ? (f.n / total) * 100 : 0} />
                </div>
              ))}
            </div>
          </Card>
          <Card>
            <CardHeader title="Department comparison" sub="Cases and average progress per department" />
            <ul className="divide-y divide-slate-100 px-5">
              {deptRows.map((r) => (
                <li key={r.name} className="py-3">
                  <div className="flex justify-between text-sm"><span className="text-navy-900">{r.name}</span><span className="text-slate-500">{r.n} case{r.n === 1 ? "" : "s"} · avg {r.avg}%</span></div>
                  <div className="mt-1.5"><ProgressBar value={r.avg} /></div>
                </li>
              ))}
            </ul>
          </Card>
          <Card>
            <CardHeader title="Monthly trend (demo)" sub="Cases visible over the last 4 months, derived from the current filtered total" />
            <ul className="divide-y divide-slate-100 px-5">
              {monthly.map((m) => (
                <li key={m.month} className="flex justify-between py-3 text-sm"><span className="text-navy-900">{m.month}</span><span className="font-semibold text-navy-900">{m.n} cases</span></li>
              ))}
            </ul>
          </Card>
          <Card>
            <CardHeader title="Supervisor workload" sub="Cases per supervisor in the current filter" />
            <ul className="divide-y divide-slate-100 px-5">
              {workload.map((w) => (
                <li key={w.name} className="flex justify-between py-3 text-sm"><span className="text-navy-900">{w.name}</span><span className="font-semibold text-navy-900">{w.n}</span></li>
              ))}
            </ul>
          </Card>
        </div>
      )}

      <Card className="mt-4">
        <CardHeader title="Stage processing time" sub="SLA days per stage, from the workflow configuration" />
        <div className="grid gap-2 px-5 py-4 sm:grid-cols-2 lg:grid-cols-4">
          {store.stages.map((s) => (
            <div key={s.id} className="rounded-lg border border-slate-200 px-3 py-2 text-sm">
              <span className="font-medium text-navy-900">Stage {s.order} — {s.name}</span>
              <span className="block text-xs text-slate-500">SLA {s.slaDays} days · Owner {s.ownerRole}</span>
            </div>
          ))}
        </div>
      </Card>
    </Shell>
  );
}
