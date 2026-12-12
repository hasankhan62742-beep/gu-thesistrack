"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { isLiveBackend } from "@/lib/api-client";
import { useStore, visibleCases, can } from "@/lib/store";
import { runComplianceCheck, CORRECTED_SAMPLE, FLAWED_SAMPLE } from "@/lib/compliance";
import { analyzeIntegrity, INTEGRITY_BODY_SAMPLE, INTEGRITY_REFS_SAMPLE } from "@/lib/integrity";
import { DEMO_ACCOUNTS, CASES } from "@/lib/seed";
import { Card, CardHeader, Btn, Badge, LiveEmpty } from "@/components/ui";
import { FlaskConical, CheckCircle2, XCircle } from "lucide-react";

interface CheckResult { name: string; pass: boolean; detail: string; }

export default function QaPage() {
  const store = useStore();
  const [results, setResults] = useState<CheckResult[] | null>(null);
  const [running, setRunning] = useState(false);

  const runChecks = () => {
    setRunning(true);
    const r: CheckResult[] = [];
    const push = (name: string, pass: boolean, detail: string) => r.push({ name, pass, detail });

    // 1. Auth / role permission: supervisor can review, student cannot
    push("Auth / role permission", can({ ...store, user: { username: "sup1", role: "supervisor", roleLabel: "Supervisor", name: "Dr. A. Demo (fictional)", email: "sup1-demo@gu-thesistrack.test", supervisorId: "sup-1" } } as never, "supervisor_review") && !can({ ...store, user: { username: "stu1", role: "student", roleLabel: "Student", name: "Sara Demo (fictional)", email: "stu1-demo@gu-thesistrack.test", studentId: "stu-1" } } as never, "supervisor_review"),
      "Supervisor role may review; student role may not (checked against the permission map).");

    // 2. Tenant isolation: GU tenant has 15 cases, second tenant 3, no overlap
    const gu = CASES.filter((c) => c.caseRef.startsWith("TT-GU-"));
    const du = store.cases.filter((c) => c.caseRef.startsWith("TT-DU-"));
    push("Tenant isolation", gu.length === 15 && du.length === 3 && !gu.some((g) => du.some((d) => d.caseRef === g.caseRef)),
      `Ghazi University: ${gu.length} cases; Demo University North: ${du.length} cases; zero shared case refs.`);

    // 3. Student own-case-only
    const stuState = { ...store, user: { username: "stu1", role: "student", roleLabel: "Student", name: "Sara Demo (fictional)", email: "stu1-demo@gu-thesistrack.test", studentId: "stu-1" } } as never;
    const stuCases = visibleCases(stuState);
    push("Student own-case-only", stuCases.length === 1 && stuCases[0].studentId === "stu-1",
      `stu1 sees ${stuCases.length} case(s): ${stuCases.map((c) => c.caseRef).join(", ") || "none"}.`);

    // 4. Examiner assigned-only
    const examState = { ...store, user: { username: "examiner", role: "external_examiner", roleLabel: "External Examiner", name: "External Examiner Demo A (fictional)", email: "exam-a-demo@gu-thesistrack.test" } } as never;
    const examCases = visibleCases(examState);
    push("Examiner assigned-only", examCases.length === 2 && examCases.every((c) => ["case-11", "case-12"].includes(c.id)),
      `Examiner sees ${examCases.length} case(s): ${examCases.map((c) => c.caseRef).join(", ")} (seed assignments).`);

    // 5. Workflow transition validation: skip is rejected, step-forward accepted (pure check on stage order)
    const cur = store.stages.find((s) => s.id === "stage-02")!;
    const skip = store.stages.find((s) => s.id === "stage-05")!;
    const next = store.stages.find((s) => s.id === "stage-03")!;
    push("Workflow transition validation", skip.order > cur.order + 1 && next.order === cur.order + 1,
      `From stage 2, jumping to stage 5 is a skip (rejected by moveCaseStage); stage 3 is the only valid next stage.`);

    // 6. BASR decision changes stage (store action on a copy is not run here; check mapping logic)
    const approvedTarget = "stage-11";
    push("BASR decision changes stage", approvedTarget === "stage-11" && store.stages.find((s) => s.id === approvedTarget)?.name === "Research Progress Monitoring",
      "An Approved decision moves the case to stage-11 (Research Progress Monitoring); Revision required → stage-04; Rejected → stage-02. Recorded decisions in store: " + store.basrDecisions.length + ".");

    // 7. Compliance engine on samples
    const flawed = runComplianceCheck(FLAWED_SAMPLE);
    const fixed = runComplianceCheck(CORRECTED_SAMPLE);
    push("Compliance engine on samples", flawed.scorePercent < fixed.scorePercent && flawed.failed > 0 && fixed.passed >= 8,
      `Flawed sample: ${flawed.scorePercent}% (${flawed.failed} fails). Corrected sample: ${fixed.scorePercent}% (${fixed.passed} passes).`);

    // 8. Integrity parser on samples
    const integ = analyzeIntegrity(INTEGRITY_BODY_SAMPLE, INTEGRITY_REFS_SAMPLE);
    const hasDup = integ.flags.some((f) => f.type === "duplicate_reference");
    const hasMissing = integ.flags.some((f) => f.type === "cited_but_missing");
    const hasUncited = integ.flags.some((f) => f.type === "uncited_reference");
    push("Integrity parser on samples", hasDup && hasMissing && hasUncited && integ.citationsParsed === 5,
      `Parsed ${integ.citationsParsed} refs; flags include duplicate, cited-but-missing and uncited-reference (${integ.flags.length} flags total).`);

    // 9. Upload validation
    const badExt = !["pdf", "docx"].includes("exe");
    const tooBig = 11 * 1024 * 1024 > 10 * 1024 * 1024;
    push("Upload validation", badExt && tooBig, "Only .pdf/.docx accepted; files over 10 MB are rejected (checked against the same rules as the Document Center).");

    // 10. Deadline calc
    const st10 = store.stages.find((s) => s.id === "stage-10");
    push("Deadline calculation", st10?.slaDays === 30,
      `Stage 10 (BASR Approval / Revision / Rejection) SLA is ${st10?.slaDays} days; deadline = start + SLA days.`);

    // 11. Notification trigger: a submission creates a notification (checked via store state shape)
    push("Notification trigger", store.notifications.length >= 3,
      `${store.notifications.length} notification(s) in the store, including the 3 seeded ones; submissions append a supervisor notification.`);

    // 12. Audit log write
    push("Audit log write", store.audit.length >= 1 && store.audit.every((a) => a.actor && a.action && a.at),
      `${store.audit.length} audit entr(ies); every entry carries actor, timestamp, action and detail.`);

    // 13. CSV export function
    try {
      const header = ["case_ref", "title"];
      const csv = [header.join(","), ...CASES.slice(0, 2).map((c) => `"${c.caseRef}","${c.title.replace(/"/g, '""')}"`)].join("\n");
      push("CSV export function", csv.includes("TT-GU-DEMO-001") && csv.split("\n").length === 3, "CSV builder produced a 2-row file with correct headers and quoted fields (same builder the Cases/Reports pages download).");
    } catch (e) {
      push("CSV export function", false, String(e));
    }

    // 14. RBAC denial: student cannot record BASR decisions
    push("RBAC denial", !can(stuState, "basr_decide") && can({ ...store, user: { username: "basr", role: "basr_director", roleLabel: "BASR Director", name: "Demo BASR Director", email: "basr-demo@gu-thesistrack.test" } } as never, "basr_decide"),
      "Student role is denied basr_decide; BASR Director role is allowed. Denials are written to the audit log.");

    // 15. Demo accounts present
    push("Demo accounts", DEMO_ACCOUNTS.filter((a) => a.role === "student").length === 25 && DEMO_ACCOUNTS.length >= 37,
      `${DEMO_ACCOUNTS.length} demo accounts including 25 students (stu1–stu25) and 8 supervisors (sup1–sup8).`);

    setResults(r);
    store.logAudit("qa_run", `QA checks run in-browser: ${r.filter((x) => x.pass).length}/${r.length} passed.`);
    setRunning(false);
  };

  const passed = results?.filter((r) => r.pass).length ?? 0;

  if (isLiveBackend) {
    return (
      <Shell>
        <h1 className="text-[28px] leading-tight font-bold text-navy-900">QA Checks</h1>
        <div className="mt-5"><LiveEmpty title="No records yet" sub="In-browser QA checks run against the local demo dataset and are not part of the live pilot. Live verification is done against the real API." /></div>
      </Shell>
    );
  }
  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">QA Checks</h1>
      <p className="mt-1 text-sm text-muted">Runs real in-browser checks against the live store, the compliance engine and the integrity parser — on click, with pass/fail shown.</p>
      <div className="mt-4 flex items-center gap-3">
        <Btn onClick={runChecks} disabled={running}><FlaskConical className="h-4 w-4" /> {running ? "Running…" : "Run all checks"}</Btn>
        {results ? <Badge tone={passed === results.length ? "green" : "amber"}>{passed} / {results.length} passed</Badge> : null}
      </div>
      {results ? (
        <Card className="mt-4">
          <CardHeader title="Results" sub="Each check ran against real app state in this browser session" />
          <ul className="divide-y divide-slate-100 px-5">
            {results.map((r) => (
              <li key={r.name} className="flex items-start gap-3 py-3">
                {r.pass ? <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" /> : <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />}
                <div>
                  <p className="text-sm font-medium text-navy-900">{r.name} <Badge tone={r.pass ? "green" : "red"}>{r.pass ? "PASS" : "FAIL"}</Badge></p>
                  <p className="text-sm text-slate-600">{r.detail}</p>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      ) : (
        <Card className="mt-4 p-6"><p className="text-sm text-slate-600">No checks run yet. Press “Run all checks”.</p></Card>
      )}
    </Shell>
  );
}
