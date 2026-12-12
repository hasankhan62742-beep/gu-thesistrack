"use client";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import {
  api, isLiveBackend,
  type StudentRecord, type SupervisorDirectoryEntry,
} from "@/lib/api-client";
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

  // Live: real student records + supervisor directory from the API,
  // role-scoped by the server.
  const [liveStudents, setLiveStudents] = useState<StudentRecord[] | null>(null);
  const [liveSupervisors, setLiveSupervisors] =
    useState<SupervisorDirectoryEntry[]>([]);
  const [liveError, setLiveError] = useState("");
  useEffect(() => {
    if (!isLiveBackend) return;
    let cancelled = false;
    (async () => {
      try {
        const [stu, sup] = await Promise.all([
          api.listStudents(), api.listSupervisors(),
        ]);
        if (!cancelled) { setLiveStudents(stu); setLiveSupervisors(sup); }
      } catch (e) {
        if (!cancelled) {
          setLiveError(e instanceof Error ? e.message
            : "Could not load student records.");
          setLiveStudents([]);
        }
      }
    })();
    return () => { cancelled = true; };
  }, []);

  if (isLiveBackend) {
    const rows = (liveStudents ?? []).filter((s) =>
      !q || ((s.name ?? "") + s.registration_no + (s.email ?? ""))
        .toLowerCase().includes(q.toLowerCase()));
    return (
      <Shell>
        <h1 className="text-[28px] leading-tight font-bold text-navy-900">Students</h1>
        <p className="mt-1 text-sm text-muted">
          Real student records from completed profiles, scoped to your
          role. Accounts and roles are managed in Admin → Users &amp; Roles.
        </p>
        <Card className="mt-5 p-4">
          <Field label="Search">
            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted" />
              <input className={`${inputCls} pl-9`} value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Name, registration no, email…" />
            </div>
          </Field>
        </Card>
        {liveError ? (
          <p className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{liveError}</p>
        ) : liveStudents === null ? (
          <p className="mt-4 text-sm text-muted">Loading student records…</p>
        ) : rows.length === 0 ? (
          <div className="mt-4">
            <LiveEmpty title="No student records yet"
              sub="A record appears here automatically once a student completes My Profile (registration number, faculty, department, semester). Nothing is shown until real records exist." />
          </div>
        ) : (
          <Card className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead>
                <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                  <th className="px-5 py-3 font-semibold">Scholar</th>
                  <th className="px-5 py-3 font-semibold">Registration</th>
                  <th className="px-5 py-3 font-semibold">Department</th>
                  <th className="px-5 py-3 font-semibold">Semester</th>
                  <th className="px-5 py-3 font-semibold">Program</th>
                  <th className="px-5 py-3 font-semibold">Case</th>
                  <th className="px-5 py-3 font-semibold">Supervisor</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((s) => (
                  <tr key={s.id} className="border-b border-line last:border-0 hover:bg-paper">
                    <td className="px-5 py-3">
                      <span className="font-medium text-navy-900">{s.name ?? "—"}</span>
                      <span className="block text-xs text-muted">{s.email}</span>
                    </td>
                    <td className="tnum px-5 py-3 text-navy-900">{s.registration_no}</td>
                    <td className="px-5 py-3">{s.department_name ?? "—"}</td>
                    <td className="tnum px-5 py-3">{s.semester ?? "—"}</td>
                    <td className="px-5 py-3">{s.program_level ?? "—"}</td>
                    <td className="px-5 py-3">
                      {s.case_id ? (
                        <Link href={`/cases/${s.case_id}`}
                          className="font-medium text-emerald-700 hover:underline">
                          {s.case_ref} · Stage {s.case_stage_order}
                          {s.case_stage_name ? ` — ${s.case_stage_name}` : ""}
                        </Link>
                      ) : <span className="text-muted">No case yet</span>}
                    </td>
                    <td className="px-5 py-3">{s.supervisor_name ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}

        <h2 className="mt-8 text-[20px] font-semibold text-navy-900">Supervisors</h2>
        <p className="mt-1 text-sm text-muted">
          Supervisor and co-supervisor records from completed teacher
          profiles — these are the people who can be assigned to cases.
        </p>
        {liveSupervisors.length === 0 ? (
          <div className="mt-4">
            <LiveEmpty title="No supervisor records yet"
              sub="A record appears here once a user with the supervisor or co-supervisor role completes My Profile (designation and department). Admin grants those roles in Admin → Users & Roles." />
          </div>
        ) : (
          <Card className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead>
                <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                  <th className="px-5 py-3 font-semibold">Name</th>
                  <th className="px-5 py-3 font-semibold">Role</th>
                  <th className="px-5 py-3 font-semibold">Designation</th>
                  <th className="px-5 py-3 font-semibold">Department</th>
                </tr>
              </thead>
              <tbody>
                {liveSupervisors.map((s) => (
                  <tr key={`${s.kind}-${s.id}`} className="border-b border-line last:border-0 hover:bg-paper">
                    <td className="px-5 py-3 font-medium text-navy-900">{s.name ?? "—"}</td>
                    <td className="px-5 py-3">
                      <Badge tone={s.kind === "supervisor" ? "green" : "indigo"}>
                        {s.kind === "supervisor" ? "Supervisor" : "Co-supervisor"}
                      </Badge>
                    </td>
                    <td className="px-5 py-3">{s.designation ?? "—"}</td>
                    <td className="px-5 py-3">{s.department_name ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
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
