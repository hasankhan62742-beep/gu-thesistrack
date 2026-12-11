"use client";
import Link from "next/link";
import Shell from "@/components/Shell";
import { useStore, visibleCases, stageOf } from "@/lib/store";
import { DEPARTMENTS, FACULTIES, SUPERVISORS } from "@/lib/seed";
import { Card, CardHeader, Badge, ProgressBar } from "@/components/ui";

export default function DepartmentsPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const isGu = store.tenantId === "gu-tenant-001";

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Departments</h1>
      <p className="mt-1 text-sm text-muted">
        {isGu ? "27 departments across 4 faculties — the real Ghazi University structure. Case counts and average progress are computed live from the demo seed; departments with no demo cases show an honest empty state." : "The second (fictional) tenant shows its own departments; the GU seed departments do not appear here — tenant isolation."}
      </p>
      {isGu ? FACULTIES.map((f) => {
        const fdepts = DEPARTMENTS.filter((d) => d.facultyId === f.id);
        return (
          <section key={f.id} className="mt-6">
            <h2 className="text-lg font-bold text-navy-900">{f.name}</h2>
            <p className="text-sm text-muted">{fdepts.length} department{fdepts.length === 1 ? "" : "s"} · Code {f.code}</p>
            <div className="mt-3 grid gap-4 lg:grid-cols-2">
              {fdepts.map((d) => {
                const dcases = cases.filter((c) => c.departmentId === d.id);
                const avg = dcases.length ? Math.round(dcases.reduce((a, c) => a + c.progressPercent, 0) / dcases.length) : 0;
                const sups = SUPERVISORS.filter((s) => s.departmentId === d.id);
                return (
                  <Card key={d.id}>
                    <CardHeader title={d.name} sub={`${f.name} · Code ${d.code}`} action={<Badge tone="indigo">{dcases.length} case{dcases.length === 1 ? "" : "s"}</Badge>} />
                    <div className="space-y-3 px-5 py-4">
                      <div>
                        <div className="mb-1 flex justify-between text-sm"><span className="text-navy-900">Average progress</span><span className="tnum font-semibold text-navy-900">{avg}%</span></div>
                        <ProgressBar value={avg} />
                      </div>
                      <p className="text-sm text-muted">Supervisors: {sups.length ? sups.map((s) => s.name).join(", ") : "none in seed"}</p>
                      <ul className="divide-y divide-slate-100">
                        {dcases.map((c) => (
                          <li key={c.id} className="py-2 text-sm">
                            <Link href={`/cases/${c.id}`} className="font-medium text-navy-900 hover:text-emerald-700">{c.title}</Link>
                            <span className="block text-xs text-muted">{c.caseRef} · {c.studentName} · Stage {stageOf(store, c.currentStageId)?.order} — {stageOf(store, c.currentStageId)?.name} · {c.progressPercent}%</span>
                          </li>
                        ))}
                        {dcases.length === 0 ? <li className="py-2 text-sm text-muted">No demo cases in this department</li> : null}
                      </ul>
                    </div>
                  </Card>
                );
              })}
            </div>
          </section>
        );
      }) : (
        <div className="mt-5 grid gap-4 lg:grid-cols-2">
          <Card className="p-6">
            <p className="font-semibold text-navy-900">Demo University — North Campus (fictional)</p>
            <p className="mt-1 text-sm text-muted">3 fictional cases across Environmental Science, Computer Science and English. Switch the tenant (top bar) back to Ghazi University to see the 27 seed departments.</p>
            <ul className="mt-3 divide-y divide-slate-100">
              {cases.map((c) => (
                <li key={c.id} className="py-2 text-sm"><Link href={`/cases/${c.id}`} className="font-medium text-navy-900 hover:text-emerald-700">{c.title}</Link><span className="block text-xs text-muted">{c.caseRef} · {c.researchArea} · {c.progressPercent}%</span></li>
              ))}
            </ul>
          </Card>
        </div>
      )}
    </Shell>
  );
}
