"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { useStore, visibleCases } from "@/lib/store";
import { api, isLiveBackend } from "@/lib/api-client";
import { runComplianceCheck, FLAWED_SAMPLE, CORRECTED_SAMPLE, type ComplianceReport } from "@/lib/compliance";
import { POLICY_DOC } from "@/lib/catalog";
import { Card, CardHeader, Btn, Badge, Field, inputCls, ProgressBar } from "@/components/ui";
import { ShieldCheck, Upload, CheckCircle2, AlertTriangle, XCircle, MinusCircle, Info, Eye } from "lucide-react";

// Finding labels (spec): Verified / Needs Attention / Not Verified /
// Missing Information / Manual Review Required. Status is never colour alone.
function findingLabel(r: string): { label: string; tone: "green" | "amber" | "red" | "slate" } {
  if (r === "pass") return { label: "Verified", tone: "green" };
  if (r === "warning") return { label: "Needs Attention", tone: "amber" };
  if (r === "fail") return { label: "Not Verified", tone: "red" };
  if (r === "not_configured") return { label: "Missing Information", tone: "slate" };
  return { label: "Manual Review Required", tone: "slate" };
}
function ResultIcon({ r }: { r: string }) {
  if (r === "pass") return <CheckCircle2 className="h-5 w-5 shrink-0 text-success" />;
  if (r === "fail") return <XCircle className="h-5 w-5 shrink-0 text-danger" />;
  if (r === "warning") return <AlertTriangle className="h-5 w-5 shrink-0 text-[#B95A0E]" />;
  if (r === "not_applicable") return <MinusCircle className="h-5 w-5 shrink-0 text-muted" />;
  return <Info className="h-5 w-5 shrink-0 text-muted" />;
}

export default function CompliancePage() {
  const store = useStore();
  const [text, setText] = useState("");
  const [report, setReport] = useState<ComplianceReport | null>(null);
  const [verified, setVerified] = useState(false);
  const [meta, setMeta] = useState({ hasToc: false, hasChapters: false, hasPageNumbers: false, hasDeclarations: false, hasAnnexures: false, fileFormat: "" });
  const [useMeta, setUseMeta] = useState(false);
  const [msg, setMsg] = useState("");
  const cases = visibleCases(store);
  const roles = store.user?.roles ?? [store.user?.role ?? ""];
  const isAdmin = roles.some((r) => ["university_admin", "super_admin"].includes(r));
  const [liveRules, setLiveRules] = useState<{ rule_id: string; description: string; version: number; source_ref: string; is_active: boolean }[] | null>(null);
  const [caseIdRaw, setCaseId] = useState("");
  const caseId = caseIdRaw || cases[0]?.id || "";
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!isLiveBackend) return;
    api.listComplianceRules().then(setLiveRules).catch(() => setLiveRules(null));
  }, []);

  const run = async () => {
    if (!text.trim()) { setMsg("Paste text or load a sample first."); return; }
    if (isLiveBackend) {
      if (!caseId) { setMsg("Choose a case first — the live checker records against a real case."); return; }
      setBusy(true);
      try {
        const rep = await api.runCompliance(caseId, text,
          useMeta ? { has_toc: meta.hasToc, has_chapters: meta.hasChapters, has_page_numbers: meta.hasPageNumbers, has_declarations: meta.hasDeclarations, has_annexures: meta.hasAnnexures, file_format: meta.fileFormat || undefined } : undefined);
        setReport({
          results: rep.results.map((r) => ({ ruleId: r.rule_id, description: r.rule_description, result: r.result, evidence: r.evidence, explanation: r.explanation, recommendation: r.recommendation, version: r.rule_version })),
          scorePercent: rep.score_percent, passed: rep.passed, failed: rep.failed,
          warnings: rep.warnings, notConfigured: rep.not_configured, scoreNote: rep.score_note,
        } as ComplianceReport);
        setVerified(false); setMsg("");
      } catch (e) { setMsg(e instanceof Error ? e.message : "Compliance check failed."); }
      finally { setBusy(false); }
      return;
    }
    const rep = runComplianceCheck(text, store.rules.map((r) => ({ code: r.code, version: r.version, isActive: r.isActive, isApproved: r.isApproved })),
      useMeta ? { ...meta, fileFormat: meta.fileFormat || undefined } : null);
    setReport(rep);
    setVerified(false);
    store.logAudit("compliance_run", `Compliance check run on pasted text: ${rep.passed} pass, ${rep.failed} fail, ${rep.warnings} warning, score ${rep.scorePercent}% (informational only).`);
    setMsg("");
  };

  const loadFile = async (f: File | undefined) => {
    if (!f) return;
    if (!/\.txt$|\.md$/i.test(f.name)) { setMsg("Only .txt and .md files are accepted for the text checker."); return; }
    setText(await f.text());
    setMsg(`Loaded ${f.name} (${f.size} bytes) into the checker.`);
  };

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Compliance Assistant</h1>
      <p className="mt-1 text-sm text-muted">
        Checks a synopsis / thesis draft against the 10 configurable BASR rules from {POLICY_DOC.title} ({POLICY_DOC.refNo}, {POLICY_DOC.issuedDate}).
        The score is informational only — never an official approval, never an auto-approve or auto-reject. A human must verify.
      </p>
      <p className="mt-2 rounded-lg border border-[#F3C48F] bg-[#FDF1E4] px-4 py-2.5 text-sm text-[#A34E08]">
        AI disclaimer: this checker applies the published BASR rules to the text you supply. It does not use Turnitin, does not verify DOIs,
        and its findings are assistance for a human reviewer — not a decision.
      </p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}

      <Card className="mt-5">
        <CardHeader title="Rules (configurable)" sub={isLiveBackend ? (isAdmin ? "Admins may activate/deactivate a rule — the change is saved and audit-logged" : "Rule activation is controlled by the university admin") : "Toggle active state here; full editing lives in Administration → Policy Manager"} />
        <ul className="grid gap-x-6 px-5 py-2 md:grid-cols-2">
          {(isLiveBackend && liveRules ? liveRules.map((r) => ({ code: r.rule_id, description: r.description, version: r.version, sourceRef: r.source_ref, approvedBy: "BASR", isActive: r.is_active })) : store.rules).map((r) => (
            <li key={r.code} className="flex items-center justify-between gap-3 border-b border-line py-3 last:border-0">
              <div>
                <p className="text-sm font-medium text-navy-900">{r.code} <span className="font-normal text-muted">— {r.description}</span></p>
                <p className="text-xs text-muted">v{r.version} · Source {r.sourceRef} · Approved by {r.approvedBy}</p>
              </div>
              <button disabled={isLiveBackend && !isAdmin} title={isLiveBackend && !isAdmin ? "Only the university admin can change rule activation" : undefined}
                onClick={async () => {
                  if (isLiveBackend) {
                    try {
                      await api.toggleComplianceRule(r.code, !r.isActive);
                      setLiveRules(await api.listComplianceRules());
                      setMsg(`Rule ${r.code} ${!r.isActive ? "activated" : "deactivated"} — saved and audit-logged.`);
                    } catch (e) { setMsg(e instanceof Error ? e.message : "Could not change the rule."); }
                  } else store.updateRule(r.code, { isActive: !r.isActive });
                }}
                className={`relative h-6 w-11 shrink-0 rounded-full transition ${r.isActive ? "bg-emerald-700" : "bg-slate-300"}`} aria-label={`Toggle ${r.code}`}>
                <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white transition-all ${r.isActive ? "left-[22px]" : "left-0.5"}`} />
              </button>
            </li>
          ))}
        </ul>
      </Card>

      {/* Split-screen: document left, findings right */}
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card className="flex flex-col">
          <CardHeader title="Document" sub="Paste text, upload a .txt/.md file, or load a sample" />
          <div className="flex flex-1 flex-col space-y-4 px-5 py-4">
            {isLiveBackend ? (
              <Field label="Case (the check is recorded against this case)">
                <select className={inputCls} value={caseId} onChange={(e) => setCaseId(e.target.value)}>
                  {cases.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title}</option>)}
                  {cases.length === 0 ? <option value="">No cases visible yet</option> : null}
                </select>
              </Field>
            ) : null}
            <Field label="Draft text">
              <textarea className={`${inputCls} font-mono text-[13px]`} rows={16} value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste the synopsis / thesis text here…" />
            </Field>
            <div className="flex flex-wrap gap-2">
              <Btn variant="secondary" onClick={() => setText(FLAWED_SAMPLE)}>Load flawed sample</Btn>
              <Btn variant="secondary" onClick={() => setText(CORRECTED_SAMPLE)}>Load corrected sample</Btn>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-line bg-white px-3.5 py-2 text-sm font-medium text-navy-900 hover:bg-paper">
                <Upload className="h-4 w-4" /> Upload .txt / .md
                <input type="file" accept=".txt,.md" className="hidden" onChange={(e) => loadFile(e.target.files?.[0])} />
              </label>
            </div>
            <div className="rounded-lg border border-line p-3">
              <label className="flex items-center gap-2 text-sm font-medium text-navy-900">
                <input type="checkbox" checked={useMeta} onChange={(e) => setUseMeta(e.target.checked)} className="accent-emerald-700" />
                Also check document structure (from metadata I supply)
              </label>
              {useMeta ? (
                <div className="mt-3 grid grid-cols-2 gap-2 text-sm">
                  {(["hasToc", "hasChapters", "hasPageNumbers", "hasDeclarations", "hasAnnexures"] as const).map((k) => (
                    <label key={k} className="flex items-center gap-2 text-muted">
                      <input type="checkbox" checked={meta[k]} onChange={(e) => setMeta({ ...meta, [k]: e.target.checked })} className="accent-emerald-700" />
                      {k === "hasToc" ? "Table of contents" : k === "hasChapters" ? "Chapter headings" : k === "hasPageNumbers" ? "Page numbers" : k === "hasDeclarations" ? "Declarations" : "Annexures"}
                    </label>
                  ))}
                  <label className="col-span-2 flex items-center gap-2 text-muted">
                    File format
                    <select className={`${inputCls} w-auto`} value={meta.fileFormat} onChange={(e) => setMeta({ ...meta, fileFormat: e.target.value })}>
                      <option value="">Not supplied</option><option value="pdf">PDF</option><option value="docx">DOCX</option><option value="txt">TXT</option>
                    </select>
                  </label>
                </div>
              ) : null}
            </div>
            <div><Btn onClick={run} disabled={busy}><ShieldCheck className="h-4 w-4" /> {busy ? "Checking…" : "Run compliance check"}</Btn></div>
          </div>
        </Card>

        <Card className="flex flex-col">
          <CardHeader title="Findings" sub={report ? report.scoreNote : "Run a check to see per-rule findings with evidence."}
            action={report ? <Badge tone={report.scorePercent >= 80 ? "green" : report.scorePercent >= 50 ? "amber" : "red"}>{report.scorePercent}% informational score</Badge> : undefined} />
          <div className="flex-1 px-5 py-4">
            {!report ? (
              <div className="flex h-full flex-col items-center justify-center rounded-lg border border-dashed border-line px-6 py-12 text-center">
                <Eye className="h-6 w-6 text-muted" />
                <p className="mt-2 font-medium text-navy-900">No findings yet</p>
                <p className="mt-1 text-sm text-muted">Load a sample or paste a draft on the left, then run the check. Findings appear here with evidence and a recommended correction for each rule.</p>
              </div>
            ) : (
              <>
                <div className="mb-4 flex flex-wrap gap-4 text-sm">
                  <span><strong className="text-success">{report.passed}</strong> verified</span>
                  <span><strong className="text-danger">{report.failed}</strong> not verified</span>
                  <span><strong className="text-[#B95A0E]">{report.warnings}</strong> need attention</span>
                  <span><strong className="text-muted">{report.notConfigured}</strong> missing information</span>
                </div>
                <ProgressBar value={report.scorePercent} />
                <ul className="mt-4 divide-y divide-slate-100">
                  {report.results.map((r) => {
                    const f = findingLabel(r.result);
                    return (
                      <li key={r.ruleId} className="flex items-start gap-3 py-3">
                        <ResultIcon r={r.result} />
                        <div className="min-w-0 flex-1">
                          <p className="text-sm font-medium text-navy-900">{r.ruleId} — {r.description} <Badge tone={f.tone}>{f.label}</Badge> <span className="text-xs text-muted">v{r.version}</span></p>
                          <p className="text-sm text-muted"><strong>Evidence:</strong> {r.evidence || r.explanation}</p>
                          {r.recommendation ? <p className="text-sm text-muted"><strong>Recommended correction:</strong> {r.recommendation}</p> : null}
                        </div>
                      </li>
                    );
                  })}
                </ul>
                <label className="mt-4 flex items-start gap-2 rounded-lg border border-line bg-paper px-4 py-3 text-sm text-navy-900">
                  <input type="checkbox" checked={verified} onChange={async (e) => {
                    const checked = e.target.checked;
                    setVerified(checked);
                    if (!checked) return;
                    if (isLiveBackend) {
                      try { await api.verifyCompliance(caseId); setMsg("Human verification recorded in the server audit log."); }
                      catch (err) { setVerified(false); setMsg(err instanceof Error ? err.message : "Could not record verification."); }
                    } else store.logAudit("compliance_human_verified", "A human verified the compliance check results (informational score acknowledged).");
                  }} className="mt-0.5 accent-emerald-700" />
                  <span><strong>Human verification sign-off:</strong> I have reviewed these results and understand the score is informational only — it is not an official approval.</span>
                </label>
                {verified ? <p className="mt-2 text-sm text-success">Human verification recorded{isLiveBackend ? " in the server audit log" : " in the audit log"}.</p> : null}
              </>
            )}
          </div>
        </Card>
      </div>
    </Shell>
  );
}
