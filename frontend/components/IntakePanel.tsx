"use client";
// Intake: the way a case enters the live system.
// * Student with no active case: guided to complete My Profile first
//   (missing fields named by the API), then "Start my research case".
// * Coordinator/admin: New Case form over real student records and the
//   real supervisor directory.
// Live mode only; demo mode renders nothing. API errors verbatim.
import { useEffect, useState } from "react";
import Link from "next/link";
import { useStore } from "@/lib/store";
import {
  api, isLiveBackend,
  type IntakeStatus, type StudentRecord, type SupervisorDirectoryEntry,
} from "@/lib/api-client";
import { PROGRAM_LEVELS } from "@/lib/catalog";
import { Card, Btn, Field, inputCls } from "@/components/ui";
import { AlertTriangle, ArrowRight, CheckCircle2 } from "lucide-react";

function errText(e: unknown): string {
  return e instanceof Error ? e.message : "Something went wrong. Try again.";
}

export default function IntakePanel() {
  const store = useStore();
  const roles = store.user?.roles?.length ? store.user.roles : [store.user?.role ?? ""];
  const isStudent = roles.includes("student");
  const canManage = ["coordinator", "university_admin", "super_admin"]
    .some((r) => roles.includes(r));

  const [intake, setIntake] = useState<IntakeStatus | null>(null);
  const [students, setStudents] = useState<StudentRecord[]>([]);
  const [supervisors, setSupervisors] = useState<SupervisorDirectoryEntry[]>([]);
  const [loadError, setLoadError] = useState("");
  const [title, setTitle] = useState("");
  const [area, setArea] = useState("");
  const [program, setProgram] = useState("MPhil");
  const [studentId, setStudentId] = useState("");
  const [supervisorId, setSupervisorId] = useState("");
  const [coSupervisorId, setCoSupervisorId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState<{ id: string; ref: string } | null>(null);

  useEffect(() => {
    if (!isLiveBackend || (!isStudent && !canManage)) return;
    let cancelled = false;
    (async () => {
      try {
        if (isStudent) {
          const s = await api.intakeMe();
          if (!cancelled) setIntake(s);
        } else {
          const [stu, sup] = await Promise.all([
            api.listStudents(), api.listSupervisors(),
          ]);
          if (!cancelled) { setStudents(stu); setSupervisors(sup); }
        }
      } catch (e) {
        if (!cancelled) setLoadError(errText(e));
      }
    })();
    return () => { cancelled = true; };
  }, [isStudent, canManage]);

  if (!isLiveBackend || (!isStudent && !canManage)) return null;
  if (loadError) {
    return (
      <Card className="mb-6 p-5">
        <p className="flex items-center gap-1.5 text-sm text-red-700">
          <AlertTriangle className="h-4 w-4" /> {loadError}
        </p>
      </Card>
    );
  }

  const submit = async () => {
    setError(""); setCreated(null);
    if (!title.trim()) { setError("Enter the research title."); return; }
    if (canManage && !studentId) {
      setError("Choose the student this case belongs to.");
      return;
    }
    setBusy(true);
    try {
      const c = await api.createCase({
        title: title.trim(),
        research_area: area.trim() || null,
        program_level: program,
        ...(canManage
          ? {
              student_id: studentId,
              supervisor_id: supervisorId || null,
              co_supervisor_id: coSupervisorId || null,
            }
          : {}),
      });
      setCreated({ id: c.id, ref: c.case_ref });
      setTitle(""); setArea("");
      await store.syncLiveData();
      if (isStudent) setIntake(await api.intakeMe());
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const caseForm = (
    <div className="mt-4 grid gap-3 md:grid-cols-2">
      <Field label="Research title">
        <input className={inputCls} value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="e.g. Flood risk modelling in South Punjab" />
      </Field>
      <Field label="Research area">
        <input className={inputCls} value={area}
          onChange={(e) => setArea(e.target.value)}
          placeholder="e.g. Hydrology" />
      </Field>
      <Field label="Program">
        <select className={inputCls} value={program}
          onChange={(e) => setProgram(e.target.value)}>
          {PROGRAM_LEVELS.map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
      </Field>
      {canManage ? (
        <>
          <Field label="Student">
            <select className={inputCls} value={studentId}
              onChange={(e) => setStudentId(e.target.value)}>
              <option value="">Choose a student record…</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name ?? s.email} ({s.registration_no}
                  {s.department_name ? ` · ${s.department_name}` : ""})
                  {s.case_ref ? ` — active ${s.case_ref}` : ""}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Supervisor (optional)">
            <select className={inputCls} value={supervisorId}
              onChange={(e) => setSupervisorId(e.target.value)}>
              <option value="">Assign later</option>
              {supervisors.filter((s) => s.kind === "supervisor").map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}{s.designation ? ` — ${s.designation}` : ""}
                  {s.department_name ? ` · ${s.department_name}` : ""}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Co-supervisor (optional)">
            <select className={inputCls} value={coSupervisorId}
              onChange={(e) => setCoSupervisorId(e.target.value)}>
              <option value="">None</option>
              {supervisors.filter((s) => s.kind === "co_supervisor").map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}{s.designation ? ` — ${s.designation}` : ""}
                  {s.department_name ? ` · ${s.department_name}` : ""}
                </option>
              ))}
            </select>
          </Field>
        </>
      ) : null}
    </div>
  );

  const feedback = (
    <>
      {error ? (
        <p className="mt-3 flex items-center gap-1.5 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
          <AlertTriangle className="h-4 w-4 shrink-0" />{error}
        </p>
      ) : null}
      {created ? (
        <p className="mt-3 flex flex-wrap items-center gap-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
          <CheckCircle2 className="h-4 w-4" />
          Case {created.ref} started at stage 1.
          <Link href={`/cases/${created.id}`}
            className="inline-flex items-center gap-1 font-medium underline">
            Open case <ArrowRight className="h-4 w-4" />
          </Link>
        </p>
      ) : null}
    </>
  );

  if (isStudent) {
    const stu = intake?.student;
    if (!stu) return null; // still loading; dashboard content shows meanwhile
    if (stu.active_case_id && !created) return null; // case card already shows
    if (!stu.profile_complete) {
      return (
        <Card className="mb-6 p-6">
          <p className="text-base font-semibold text-navy-900">
            Start your research case
          </p>
          <p className="mt-1 text-sm text-muted">
            First complete your profile — still missing:{" "}
            <strong className="text-navy-900">
              {stu.missing_fields.join(", ")}
            </strong>
            . Once saved, your student record is created automatically and
            you can start your case here.
          </p>
          <Link href="/profile"
            className="mt-4 inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800">
            Complete My Profile <ArrowRight className="h-4 w-4" />
          </Link>
          {feedback}
        </Card>
      );
    }
    return (
      <Card className="mb-6 p-6">
        <p className="text-base font-semibold text-navy-900">
          Start my research case
        </p>
        <p className="mt-1 text-sm text-muted">
          Your student record is ready
          {stu.registration_no ? ` (${stu.registration_no}` : ""}
          {stu.department_name ? ` · ${stu.department_name}` : ""}
          {stu.registration_no ? ")" : ""}. Your case starts at stage 1 of
          28; the coordinator or HoD will assign your supervisor.
        </p>
        {caseForm}
        <div className="mt-4">
          <Btn disabled={busy} onClick={() => void submit()}>
            {busy ? "Starting…" : "Start my research case"}
          </Btn>
        </div>
        {feedback}
      </Card>
    );
  }

  // Coordinator / admin
  return (
    <Card className="mb-6 p-6">
      <p className="text-base font-semibold text-navy-900">New research case</p>
      <p className="mt-1 text-sm text-muted">
        Create a case for a student record and assign the supervisor.
        Student records appear here once students complete their profiles
        (registration number, faculty, department, semester).
      </p>
      {students.length === 0 ? (
        <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-[#A34E08]">
          No student records yet — ask students to complete My Profile
          first, then they will appear in the student list.
        </p>
      ) : null}
      {caseForm}
      <div className="mt-4">
        <Btn disabled={busy || students.length === 0}
          onClick={() => void submit()}>
          {busy ? "Creating…" : "Create case"}
        </Btn>
      </div>
      {feedback}
    </Card>
  );
}
