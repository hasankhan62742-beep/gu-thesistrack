"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { useStore, visibleCases } from "@/lib/store";
import { analyzeIntegrity, parseBibliography, INTEGRITY_BODY_SAMPLE, INTEGRITY_REFS_SAMPLE, type IntegrityReport } from "@/lib/integrity";
import { Card, CardHeader, Btn, Badge, Field, inputCls } from "@/components/ui";
import { Fingerprint, Upload, AlertTriangle, Info } from "lucide-react";

export default function IntegrityPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const [body, setBody] = useState("");
  const [refs, setRefs] = useState("");
  const [report, setReport] = useState<IntegrityReport | null>(null);
  const [msg, setMsg] = useState("");

  const [caseId, setCaseId] = useState(cases[0]?.id ?? "");
  const [provider, setProvider] = useState("Uploaded report (provider name)");
  const [percent, setPercent] = useState(12);
  const [simDate, setSimDate] = useState("");
  const [officer, setOfficer] = useState("");
  const [decision, setDecision] = useState("under_review");

  const run = () => {
    if (!refs.trim()) { setMsg("Paste or upload a bibliography (reference list) first."); return; }
    const rep = analyzeIntegrity(body, refs);
    setReport(rep);
    store.logAudit("integrity_analysis", `Integrity analysis: ${rep.citationsParsed} references parsed, ${rep.inTextCitations} in-text citations, ${rep.duplicates} duplicate(s), ${rep.flags.length} flag(s). Flags are assistance only, not misconduct findings.`);
    setMsg("");
  };

  const loadFile = async (setter: (v: string) => void, f: File | undefined) => {
    if (!f) return;
    if (!/\.txt$|\.md$/i.test(f.name)) { setMsg("Only .txt and .md files are accepted."); return; }
    setter(await f.text());
    setMsg(`Loaded ${f.name}.`);
  };

  const saveSimilarity = (e: React.FormEvent) => {
    e.preventDefault();
    const c = cases.find((x) => x.id === caseId);
    if (!c || !simDate || !officer.trim()) { setMsg("Choose a case, a report date and the reviewing officer."); return; }
    store.addSimilarityReport({ caseId: c.id, caseRef: c.caseRef, provider: provider.trim(), percent, date: simDate, officer: officer.trim(), decision });
    setMsg(`Similarity report recorded for ${c.caseRef}: ${provider.trim()}, ${percent}%, ${simDate}, reviewed by ${officer.trim()}. This is an uploaded report — it is NOT a Turnitin run.`);
  };

  const parsed = report ? parseBibliography(refs) : [];

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Research Integrity</h1>
      <p className="mt-1 text-sm text-muted">Bibliography parser and citation checker. Flags are pre-submission assistance only — never misconduct findings. DOIs are reported unverified unless a metadata service is configured (none is).</p>
      {msg ? <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</p> : null}

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Body text (in-text citations)" sub="Paste the chapter / section text" />
          <div className="space-y-3 px-5 py-4">
            <textarea className={inputCls} rows={8} value={body} onChange={(e) => setBody(e.target.value)} placeholder="Paste body text with citations like (Khan, 2024)…" />
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-navy-900 hover:bg-slate-50">
              <Upload className="h-4 w-4" /> Upload .txt / .md
              <input type="file" accept=".txt,.md" className="hidden" onChange={(e) => loadFile(setBody, e.target.files?.[0])} />
            </label>
          </div>
        </Card>
        <Card>
          <CardHeader title="Reference list (bibliography)" sub="One reference per line, e.g. Author, A. (2024). Title. Journal, 1(1), 1-9." />
          <div className="space-y-3 px-5 py-4">
            <textarea className={inputCls} rows={8} value={refs} onChange={(e) => setRefs(e.target.value)} placeholder="Paste the bibliography…" />
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-navy-900 hover:bg-slate-50">
              <Upload className="h-4 w-4" /> Upload .txt / .md
              <input type="file" accept=".txt,.md" className="hidden" onChange={(e) => loadFile(setRefs, e.target.files?.[0])} />
            </label>
          </div>
        </Card>
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        <Btn variant="secondary" onClick={() => { setBody(INTEGRITY_BODY_SAMPLE); setRefs(INTEGRITY_REFS_SAMPLE); }}>Load sample with known issues</Btn>
        <Btn onClick={run}><Fingerprint className="h-4 w-4" /> Analyze integrity</Btn>
      </div>

      {report ? (
        <Card className="mt-4">
          <CardHeader title="Analysis results" sub={report.note}
            action={<span className="text-sm text-slate-600">{report.citationsParsed} refs parsed · {report.inTextCitations} in-text citations · {report.duplicates} duplicate(s)</span>} />
          <div className="px-5 py-4">
            {report.doisFound.length > 0 ? (
              <p className="mb-3 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">
                DOIs found (UNVERIFIED — no metadata service configured): {report.doisFound.join(", ")}
              </p>
            ) : null}
            <ul className="divide-y divide-slate-100">
              {report.flags.map((f, i) => (
                <li key={i} className="flex items-start gap-3 py-3">
                  {f.severity === "fix_first" ? <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" /> : <Info className="mt-0.5 h-5 w-5 shrink-0 text-[#B95A0E]" />}
                  <div>
                    <p className="text-sm font-medium text-navy-900">{f.message} <Badge tone={f.severity === "fix_first" ? "red" : f.severity === "check" ? "amber" : "slate"}>{f.severity.replace("_", " ")} · {f.type.replace(/_/g, " ")}</Badge></p>
                    <p className="text-xs text-muted">{f.detail}</p>
                  </div>
                </li>
              ))}
              {report.flags.length === 0 ? <li className="py-3 text-sm text-emerald-700">No flags. The bibliography parses cleanly against the body text.</li> : null}
            </ul>
            <h3 className="mt-4 font-semibold text-navy-900">Parsed references</h3>
            <ul className="mt-2 divide-y divide-slate-100">
              {parsed.map((c, i) => (
                <li key={i} className="py-2 text-sm">
                  <span className="text-navy-900">{c.raw}</span>
                  <span className="block text-xs text-muted">
                    Authors: {c.authors || "—"} · Year: {c.year ?? "—"} · Title: {c.title || "—"} · Journal: {c.journal || "—"} · DOI: {c.doi ?? "none"}
                    {c.missingFields.length ? ` · Missing: ${c.missingFields.join(", ")}` : ""}{c.isDuplicate ? " · DUPLICATE" : ""}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </Card>
      ) : null}

      <Card className="mt-4">
        <CardHeader title="Similarity report (uploaded report only)" sub="Record a similarity report that was produced elsewhere. This is NEVER a Turnitin run — Turnitin is NOT configured." />
        <form onSubmit={saveSimilarity} className="grid gap-3 px-5 py-4 md:grid-cols-3">
          <Field label="Case">
            <select className={inputCls} value={caseId} onChange={(e) => setCaseId(e.target.value)}>
              {cases.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title}</option>)}
            </select>
          </Field>
          <Field label="Provider / source of the report"><input className={inputCls} value={provider} onChange={(e) => setProvider(e.target.value)} /></Field>
          <Field label="Similarity %"><input className={inputCls} type="number" min={0} max={100} value={percent} onChange={(e) => setPercent(Number(e.target.value))} /></Field>
          <Field label="Report date"><input className={inputCls} type="date" value={simDate} onChange={(e) => setSimDate(e.target.value)} /></Field>
          <Field label="Reviewing officer"><input className={inputCls} value={officer} onChange={(e) => setOfficer(e.target.value)} placeholder="Officer name" /></Field>
          <Field label="Decision">
            <select className={inputCls} value={decision} onChange={(e) => setDecision(e.target.value)}>
              <option value="under_review">Under review</option><option value="accepted">Accepted</option><option value="revision_required">Revision required</option><option value="rejected">Rejected</option>
            </select>
          </Field>
          <div className="flex items-end"><Btn type="submit">Record uploaded report</Btn></div>
        </form>
        <ul className="divide-y divide-slate-100 px-5">
          {store.similarityReports.map((r) => (
            <li key={r.id} className="py-3 text-sm">
              <span className="font-medium text-navy-900">{r.caseRef} — {r.provider}, {r.percent}%</span>{" "}
              <Badge tone={r.decision === "accepted" ? "green" : r.decision === "rejected" ? "red" : "amber"}>{r.decision.replace("_", " ")}</Badge>
              <span className="block text-xs text-muted">Report date {r.date} · Reviewing officer {r.officer} · Recorded {r.uploadedAt.slice(0, 10)} · Uploaded report only, NOT a Turnitin run.</span>
            </li>
          ))}
          {store.similarityReports.length === 0 ? <li className="py-4 text-sm text-muted">No similarity reports recorded yet.</li> : null}
        </ul>
      </Card>
    </Shell>
  );
}
