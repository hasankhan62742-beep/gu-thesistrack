"use client";
import { useMemo, useState } from "react";
import Link from "next/link";
import Shell from "@/components/Shell";
import IntakePanel from "@/components/IntakePanel";
import { useStore, visibleCases, stageOf, downloadCsv } from "@/lib/store";
import { DEPARTMENTS, PROGRAMS, PROGRAM_LEVELS } from "@/lib/catalog";
import { Card, Btn, Badge, Field, inputCls, Empty, ProgressBar } from "@/components/ui";
import { Download, Search } from "lucide-react";

const PAGE_SIZE = 10;

export default function CasesPage() {
  const store = useStore();
  const all = visibleCases(store);
  const [q, setQ] = useState("");
  const [dept, setDept] = useState("all");
  const [prog, setProg] = useState("all");
  const [stage, setStage] = useState("all");
  const [sort, setSort] = useState<"progress-desc" | "progress-asc" | "title" | "ref">("progress-desc");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    let list = all.filter((c) => {
      if (q && !(c.title + c.caseRef + c.studentName + c.researchArea).toLowerCase().includes(q.toLowerCase())) return false;
      if (dept !== "all" && c.departmentId !== dept) return false;
      if (prog !== "all" && (c.programLevel ?? PROGRAMS.find((p) => p.id === c.programId)?.name) !== prog) return false;
      if (stage !== "all" && c.currentStageId !== stage) return false;
      return true;
    });
    list = [...list].sort((a, b) =>
      sort === "progress-desc" ? b.progressPercent - a.progressPercent :
      sort === "progress-asc" ? a.progressPercent - b.progressPercent :
      sort === "title" ? a.title.localeCompare(b.title) : a.caseRef.localeCompare(b.caseRef));
    return list;
  }, [all, q, dept, prog, stage, sort]);

  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const shown = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const isStudent = (store.user?.roles?.length ? store.user.roles : [store.user?.role ?? ""]).includes("student");
  const title = isStudent && !(store.user?.roles?.length && store.user.roles.length > 1) ? "My Research" : "Research Cases";

  const exportCsv = () => {
    downloadCsv("gu-thesistrack-cases.csv",
      ["case_ref", "title", "student", "registration_no", "supervisor", "department", "program", "stage", "progress_percent"],
      filtered.map((c) => [c.caseRef, c.title, c.studentName, c.registrationNo, c.supervisorName,
        DEPARTMENTS.find((d) => d.id === c.departmentId)?.name ?? c.departmentId,
        c.programLevel ?? PROGRAMS.find((p) => p.id === c.programId)?.name ?? c.programId,
        stageOf(store, c.currentStageId)?.name ?? c.currentStageId, c.progressPercent]));
    store.logAudit("csv_export", `Exported ${filtered.length} cases to CSV.`);
  };

  return (
    <Shell>
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[28px] leading-tight font-bold text-navy-900">{title}</h1>
          <p className="mt-1 text-sm text-muted">
            {isStudent
              ? "Only your own case(s) are visible to the student role."
              : "All cases visible to your role in the current tenant."}{" "}
            {filtered.length} of {all.length} shown.
          </p>
        </div>
        <Btn variant="secondary" onClick={exportCsv}><Download className="h-4 w-4" /> Export CSV</Btn>
      </div>

      {store.live ? <IntakePanel /> : null}

      <Card className="mb-4 p-4">
        <div className="grid gap-3 md:grid-cols-5">
          <Field label="Search">
            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input className={`${inputCls} pl-9`} value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="Title, ref, scholar…" />
            </div>
          </Field>
          <Field label="Department">
            <select className={inputCls} value={dept} onChange={(e) => { setDept(e.target.value); setPage(1); }}>
              <option value="all">All departments</option>
              {DEPARTMENTS.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </Field>
          <Field label="Program">
            <select className={inputCls} value={prog} onChange={(e) => { setProg(e.target.value); setPage(1); }}>
              <option value="all">All programs</option>
              {PROGRAM_LEVELS.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
          </Field>
          <Field label="Stage">
            <select className={inputCls} value={stage} onChange={(e) => { setStage(e.target.value); setPage(1); }}>
              <option value="all">All stages</option>
              {store.stages.map((s) => <option key={s.id} value={s.id}>Stage {s.order} — {s.name}</option>)}
            </select>
          </Field>
          <Field label="Sort">
            <select className={inputCls} value={sort} onChange={(e) => setSort(e.target.value as typeof sort)}>
              <option value="progress-desc">Progress: high → low</option>
              <option value="progress-asc">Progress: low → high</option>
              <option value="title">Title A–Z</option>
              <option value="ref">Case ref</option>
            </select>
          </Field>
        </div>
      </Card>

      {shown.length === 0 ? (
        <Empty title="No cases match these filters" sub="Try clearing the search or choosing a different department, program or stage." />
      ) : (
        <div className="space-y-3">
          {shown.map((c) => {
            const st = stageOf(store, c.currentStageId);
            return (
              <Link key={c.id} href={`/cases/${c.id}`}>
                <Card className="mb-3 p-5 transition hover:border-emerald-200 hover:shadow">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="font-semibold text-navy-900">{c.title}</p>
                      <p className="mt-1 text-sm text-muted">
                        {c.caseRef} · {c.studentName} ({c.registrationNo}) · Supervisor: {c.supervisorName}
                      </p>
                      <p className="mt-1 text-xs text-muted">
                        {c.departmentName ?? DEPARTMENTS.find((d) => d.id === c.departmentId)?.name} · {c.programLevel ?? PROGRAMS.find((p) => p.id === c.programId)?.name} · {c.researchArea}
                      </p>
                    </div>
                    <div className="w-48 shrink-0">
                      <div className="mb-1 flex items-center justify-between text-xs">
                        <Badge tone="indigo">Stage {st?.order}: {st?.name}</Badge>
                        <span className="font-semibold text-navy-900">{c.progressPercent}%</span>
                      </div>
                      <ProgressBar value={c.progressPercent} />
                    </div>
                  </div>
                </Card>
              </Link>
            );
          })}
        </div>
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
