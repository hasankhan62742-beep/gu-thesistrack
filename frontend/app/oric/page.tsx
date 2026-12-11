"use client";
import Shell from "@/components/Shell";
import { useStore, visibleCases } from "@/lib/store";
import { DEPARTMENTS, PROGRAMS, SUPERVISORS, STUDENTS } from "@/lib/seed";
import { Card, CardHeader, Badge } from "@/components/ui";

export default function OricPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const deptCounts = DEPARTMENTS.map((d) => ({ dept: d, n: cases.filter((c) => c.departmentId === d.id).length }));
  const programCounts = PROGRAMS.map((p) => ({ prog: p, n: cases.filter((c) => c.programId === p.id).length }));
  const workload = SUPERVISORS.map((s) => ({ sup: s, n: cases.filter((c) => c.supervisorId === s.id).length }));
  const activeScholars = store.tenantId === "gu-tenant-001" ? STUDENTS.length : 3;

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">ORIC Workspace</h1>
      <p className="mt-1 text-sm text-muted">Office of Research, Innovation &amp; Commercialization — portfolio overview computed live from the demo seed and local state.</p>

      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: "Active research cases", value: String(cases.length) },
          { label: "Active scholars (demo)", value: String(activeScholars) },
          { label: "Supervisors (demo)", value: String(SUPERVISORS.length) },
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
                <span className="text-navy-900">{prog.name} ({prog.degreeLevel})</span><Badge tone="indigo">{n} case{n === 1 ? "" : "s"}</Badge>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Supervisor workload" sub="Assigned cases per supervisor (max 8 in the demo seed)" />
        <ul className="divide-y divide-slate-100 px-5">
          {workload.map(({ sup, n }) => (
            <li key={sup.id} className="flex items-center justify-between py-3 text-sm">
              <span className="text-navy-900">{sup.name} — {sup.designation}</span>
              <span className="text-muted">{n} / {sup.maxStudents} scholars</span>
            </li>
          ))}
        </ul>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Publications metadata" sub="Demo note — no real publications are recorded in the seed" />
        <p className="px-5 py-4 text-sm text-slate-600">
          The demo seed contains no publication records, so this section honestly shows none. In production, publications
          linked to each case (title, journal, year, DOI) would appear here, with DOI verification only via a configured
          metadata service — a DOI alone never proves authenticity.
        </p>
      </Card>
    </Shell>
  );
}
