"use client";
import Shell from "@/components/Shell";
import { useStore, visibleCases } from "@/lib/store";
import { DEPARTMENTS, PROGRAMS, PROGRAM_LEVELS } from "@/lib/catalog";
import { isLiveBackend } from "@/lib/api-client";
import { Card, CardHeader, Badge } from "@/components/ui";

export default function OricPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const deptCounts = DEPARTMENTS.map((d) => ({ dept: d, n: cases.filter((c) => c.departmentId === d.id).length }));
  const programCounts = PROGRAM_LEVELS.map((level) => ({ prog: { id: level, name: level, degreeLevel: level }, n: cases.filter((c) => (c.programLevel ?? PROGRAMS.find((p) => p.id === c.programId)?.name) === level).length }));
  const workload = Object.values(cases.reduce<Record<string, { name: string; n: number }>>((acc, c) => {
    const name = c.supervisorName || "Unassigned";
    acc[name] = acc[name] ?? { name, n: 0 };
    acc[name].n += 1;
    return acc;
  }, {})).sort((a, b) => b.n - a.n);

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">ORIC Workspace</h1>
      <p className="mt-1 text-sm text-muted">Office of Research, Innovation &amp; Commercialization — portfolio overview computed from live records.</p>

      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: "Active research cases", value: String(cases.length) },
          { label: "Departments", value: String(DEPARTMENTS.length) },
          { label: "Programmes", value: String(PROGRAM_LEVELS.length) },
          { label: "Avg. progress", value: cases.length ? `${Math.round(cases.reduce((a, c) => a + c.progressPercent, 0) / cases.length)}%` : "—" },
        ].map((m) => (
          <Card key={m.label} className="p-5">
            <p className="text-[28px] leading-tight font-bold text-navy-900">{m.value}</p>
            <p className="text-sm text-muted">{m.label}</p>
          </Card>
        ))}
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Portfolio by department" sub="Cases per department (visible tenant)" />
          <ul className="divide-y divide-slate-100 px-5">
            {deptCounts.map(({ dept, n }) => (
              <li key={dept.id} className="flex items-center justify-between py-3 text-sm">
                <span className="text-navy-900">{dept.name}</span><Badge tone="indigo">{n} case{n === 1 ? "" : "s"}</Badge>
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <CardHeader title="Portfolio by program" sub="Cases per degree program" />
          <ul className="divide-y divide-slate-100 px-5">
            {programCounts.map(({ prog, n }) => (
              <li key={prog.id} className="flex items-center justify-between py-3 text-sm">
                <span className="text-navy-900">{prog.name}</span><Badge tone="indigo">{n} case{n === 1 ? "" : "s"}</Badge>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Supervisor workload" sub="Assigned cases per supervisor" />
        {workload.length === 0 ? (
          <p className="px-5 py-4 text-sm text-muted">No cases yet — workload appears here once cases exist and supervisors are assigned.</p>
        ) : (
          <ul className="divide-y divide-slate-100 px-5">
            {workload.map((w) => (
              <li key={w.name} className="flex items-center justify-between py-3 text-sm">
                <span className="text-navy-900">{w.name}</span><Badge tone="indigo">{w.n} case{w.n === 1 ? "" : "s"}</Badge>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card className="mt-4">
        <CardHeader title="Publications metadata" sub="No publications recorded yet" />
        <p className="px-5 py-4 text-sm text-slate-600">
          No publication records exist in the live system yet. In production, publications
          linked to each case (title, journal, year, DOI) would appear here, with DOI verification only via a configured
          metadata service — a DOI alone never proves authenticity.
        </p>
      </Card>
    </Shell>
  );
}
