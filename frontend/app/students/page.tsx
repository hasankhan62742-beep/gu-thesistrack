"use client";
import { useMemo, useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import { isLiveBackend } from "@/lib/api-client";
import { useStore } from "@/lib/store";
import { STUDENTS, DEPARTMENTS, PROGRAMS, CASES } from "@/lib/seed";
import { Card, Btn, Badge, Field, inputCls, Empty, LiveEmpty } from "@/components/ui";
import { downloadCsv } from "@/lib/store";
import { Download, Search } from "lucide-react";

const PAGE_SIZE = 10;

export default function StudentsPage() {
  const store = useStore();
  const isGu = store.tenantId === "gu-tenant-001";
  const students = isGu ? STUDENTS : [];
  const [q, setQ] = useState("");
  const [dept, setDept] = useState("all");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => students.filter((s) =>
    (dept === "all" || s.departmentId === dept) &&
    (!q || (s.name + s.registrationNo + s.email).toLowerCase().includes(q.toLowerCase()))), [students, q, dept]);
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const shown = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const caseOf = (studentId: string) => CASES.find((c) => c.studentId === studentId);

  if (isLiveBackend) {
    return (
      <Shell>
        <h1 className="text-[28px] leading-tight font-bold text-navy-900">Students</h1>
        <div className="mt-5"><LiveEmpty title="No records yet" sub="Student records will appear here once research cases are created in the live system. Accounts and roles are managed in Admin → Users & Roles." /></div>
      </Shell>
    );
  }
  return (
    <Shell>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[28px] leading-tight font-bold text-navy-900">Students</h1>
          <p className="mt-1 text-sm text-muted">{isGu ? `${filtered.length} of ${students.length} fictional scholars (demo seed)` : "The second (fictional) tenant has 3 demo scholars — see its cases instead."}</p>
        </div>
        <Btn variant="secondary" onClick={() => { downloadCsv("gu-thesistrack-students.csv", ["name", "registration_no", "email", "department", "program", "case_ref"], filtered.map((s) => [s.name, s.registrationNo, s.email, DEPARTMENTS.find((d) => d.id === s.departmentId)?.name ?? "", PROGRAMS.find((p) => p.id === s.programId)?.name ?? "", caseOf(s.id)?.caseRef ?? ""])); store.logAudit("csv_export", `Exported ${filtered.length} students to CSV.`); }}>
          <Download className="h-4 w-4" /> Export CSV
        </Btn>
      </div>
      <Card className="mt-5 p-4">
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Search">
            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted" />
              <input className={`${inputCls} pl-9`} value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="Name, registration no, email…" />
            </div>
          </Field>
          <Field label="Department">
            <select className={inputCls} value={dept} onChange={(e) => { setDept(e.target.value); setPage(1); }}>
              <option value="all">All departments</option>
              {DEPARTMENTS.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </Field>
        </div>
      </Card>
      {shown.length === 0 ? (
        <div className="mt-4"><Empty title="No students match" sub="Try a different search or department." /></div>
      ) : (
        <Card className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead>
              <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                <th className="px-5 py-3 font-semibold">Scholar</th><th className="px-5 py-3 font-semibold">Registration</th><th className="px-5 py-3 font-semibold">Department</th><th className="px-5 py-3 font-semibold">Program</th><th className="px-5 py-3 font-semibold">Case</th><th className="px-5 py-3 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((s) => {
                const c = caseOf(s.id);
                return (
                  <tr key={s.id} className="border-b border-line last:border-0 hover:bg-paper">
                    <td className="px-5 py-3"><span className="font-medium text-navy-900">{s.name}</span><span className="block text-xs text-muted">{s.email}</span></td>
                    <td className="tnum px-5 py-3 text-navy-900">{s.registrationNo}</td>
                    <td className="px-5 py-3">{DEPARTMENTS.find((d) => d.id === s.departmentId)?.name}</td>
                    <td className="px-5 py-3">{PROGRAMS.find((p) => p.id === s.programId)?.name}</td>
                    <td className="px-5 py-3">{c ? <Link href={`/cases/${c.id}`} className="font-medium text-emerald-700 hover:underline">{c.caseRef} · {c.progressPercent}%</Link> : <span className="text-muted">—</span>}</td>
                    <td className="px-5 py-3"><Badge tone="green">{s.status}</Badge></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}
      <div className="mt-4 flex items-center justify-between text-sm">
        <span className="text-muted">Page {page} of {pages}</span>
        <div className="flex gap-2">
          <Btn variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Btn>
          <Btn variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Btn>
        </div>
      </div>
    </Shell>
  );
}
