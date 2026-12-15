"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { useStore, visibleCases } from "@/lib/store";
import { api, isLiveBackend } from "@/lib/api-client";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty } from "@/components/ui";
import { Upload, FileText, Download } from "lucide-react";

const CATEGORIES = ["Synopsis", "Thesis draft", "Final thesis", "Corrected thesis", "Similarity report", "Evaluation report", "Viva result", "Topic proposal", "Recommendation letter", "Progress report", "Declaration", "Annexure", "Minutes", "Other"];
/** UI label -> API category. Every workflow required-document kind is
 *  uploadable here; only "Other" has no API category. */
const API_CATEGORY: Record<string, string> = {
  Synopsis: "synopsis", "Thesis draft": "thesis", "Final thesis": "thesis",
  "Corrected thesis": "corrected_thesis",
  Declaration: "declaration", Annexure: "annexure",
  "Similarity report": "similarity_report", Minutes: "minutes",
  "Evaluation report": "evaluation_report", "Viva result": "viva_result",
  "Topic proposal": "topic_proposal",
  "Recommendation letter": "recommendation_letter",
  "Progress report": "progress_report",
};
const MAX_MB_LIVE = 25;
const MAX_MB_DEMO = 10;

export default function DocumentsPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const [caseIdRaw, setCaseId] = useState("");
  const caseId = caseIdRaw || cases[0]?.id || "";
  const [name, setName] = useState("");
  // An external examiner may upload only their evaluation report, and
  // only for a case they are assigned to (server-enforced) — default
  // and restrict the category list so the upload cannot bounce.
  const roles = store.user?.roles?.length ? store.user.roles : (store.user?.role ? [store.user.role] : []);
  const examinerOnly = roles.includes("external_examiner")
    && !roles.some((r) => ["student", "supervisor", "co_supervisor", "coordinator", "university_admin", "super_admin"].includes(r));
  const [category, setCategory] = useState(CATEGORIES[0]);
  useEffect(() => { if (examinerOnly) setCategory("Evaluation report"); }, [examinerOnly]);
  const [file, setFile] = useState<File | null>(null);
  const [fileName, setFileName] = useState("");
  const [fileType, setFileType] = useState("");
  const [sizeKb, setSizeKb] = useState(0);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [filter, setFilter] = useState("all");
  const [busy, setBusy] = useState(false);
  const [storageConfigured, setStorageConfigured] = useState<boolean | null>(null);

  useEffect(() => {
    if (!isLiveBackend) return;
    let cancelled = false;
    api.storageStatus()
      .then((s) => { if (!cancelled) setStorageConfigured(s.configured); })
      .catch(() => { if (!cancelled) setStorageConfigured(null); });
    return () => { cancelled = true; };
  }, []);
  const maxMb = isLiveBackend ? MAX_MB_LIVE : MAX_MB_DEMO;

  const docs = store.documents.filter((d) => (filter === "all" || d.status === filter) && cases.some((c) => c.id === d.caseId));

  const onFile = (f: File | undefined) => {
    setError(""); setMsg("");
    if (!f) return;
    const ext = f.name.split(".").pop()?.toLowerCase() ?? "";
    if (!["pdf", "docx"].includes(ext)) { setError(`Only PDF and DOCX files are accepted. “${f.name}” is a .${ext} file.`); return; }
    if (f.size > maxMb * 1024 * 1024) { setError(`File is ${(f.size / 1024 / 1024).toFixed(1)} MB — the limit is ${maxMb} MB.`); return; }
    setFile(f);
    setFileName(f.name); setFileType(ext.toUpperCase()); setSizeKb(Math.round(f.size / 1024));
    if (!name) setName(f.name);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(""); setMsg("");
    const c = cases.find((x) => x.id === caseId);
    if (!c) { setError("Choose a case first."); return; }
    if (!name.trim()) { setError("Enter a document name."); return; }
    if (!fileName || !file) { setError("Choose a PDF or DOCX file first."); return; }
    if (isLiveBackend) {
      const apiCategory = API_CATEGORY[category];
      if (!apiCategory) { setError(`“${category}” has no document category on the live API — choose Synopsis, Thesis draft, Final thesis, Declaration or Annexure for a live upload.`); return; }
      setBusy(true);
      const r = await store.uploadDocumentLive(file, c.id, apiCategory);
      setBusy(false);
      if (!r.ok) { setError(r.error ?? "Upload failed."); return; }
      await store.syncLiveData();
      setMsg(`“${name.trim()}” uploaded for ${c.caseRef}. Downloads use short-lived signed URLs only.`);
      setName(""); setFile(null); setFileName(""); setFileType(""); setSizeKb(0);
      return;
    }
    store.submitDocument({ caseId: c.id, caseRef: c.caseRef, name: name.trim(), category, fileType, sizeKb, uploadedBy: store.user?.name ?? "Demo user" });
    setMsg(`Document metadata for “${name.trim()}” saved (version recorded). Files are not stored in demo mode — only metadata is kept.`);
    setName(""); setFile(null); setFileName(""); setFileType(""); setSizeKb(0);
  };

  const download = async (id: string, fileName: string) => {
    setError("");
    try {
      const { download_url } = await api.downloadDocument(id);
      window.open(download_url, "_blank", "noopener");
    } catch (e) {
      setError(e instanceof Error ? e.message : `Could not create a download link for ${fileName}.`);
    }
  };

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Document Center</h1>
      <p className="mt-1 text-sm text-muted">{isLiveBackend
        ? storageConfigured === false
          ? "Uploads are content-verified server-side (PDF / DOCX only, 25 MB limit). Private file storage is not configured yet in this pilot, so uploads will be refused until it is. Downloads use short-lived signed URLs only."
          : "Uploads are content-verified server-side (PDF / DOCX only, 25 MB limit) and kept in private storage. Downloads use short-lived signed URLs only — there are no public links."
        : "Upload metadata + versioning, persisted in this browser (localStorage). PDF / DOCX only, 10 MB limit. Files themselves are not stored in demo mode."}</p>

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Upload a document" sub={isLiveBackend ? "Staged upload: the server verifies size, checksum and content of the stored bytes before the document record is created — a failed check creates nothing" : "Metadata is recorded; the file itself is not uploaded to any server in demo mode"} />
          <form onSubmit={submit} className="space-y-4 px-5 py-4">
            <Field label="Case">
              <select className={inputCls} value={caseId} onChange={(e) => setCaseId(e.target.value)}>
                {cases.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title}</option>)}
              </select>
            </Field>
            <Field label="Document name">
              <input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Synopsis — final draft" />
            </Field>
            <Field label="Category" hint={examinerOnly ? "As the assigned external examiner you can upload your evaluation report for this case." : undefined}>
              <select className={inputCls} value={category} onChange={(e) => setCategory(e.target.value)}>
                {(examinerOnly ? ["Evaluation report"] : isLiveBackend ? CATEGORIES.filter((c) => API_CATEGORY[c]) : CATEGORIES).map((c) => <option key={c}>{c}</option>)}
              </select>
            </Field>
            <Field label={`File (PDF or DOCX, max ${maxMb} MB)`} hint={fileName ? `Selected: ${fileName} (${fileType}, ${sizeKb} KB)` : "No file selected yet"}>
              <input type="file" accept=".pdf,.docx" className={inputCls} onChange={(e) => onFile(e.target.files?.[0])} />
            </Field>
            {error ? <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
            {msg ? <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{msg}</p> : null}
            <Btn type="submit" disabled={busy}><Upload className="h-4 w-4" /> {isLiveBackend ? (busy ? "Uploading…" : "Upload document") : "Save document metadata"}</Btn>
          </form>
        </Card>

        <Card>
          <CardHeader title="Uploaded documents" sub={`${docs.length} record(s) visible to you`}
            action={<select className="rounded-lg border border-slate-300 px-2 py-1.5 text-xs" value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="all">All statuses</option>
              <option value="pending_review">Pending review</option>
              <option value="approved">Approved</option>
              <option value="revision_requested">Revision requested</option>
            </select>} />
          <ul className="divide-y divide-slate-100 px-5">
            {docs.map((d) => (
              <li key={d.id} className="flex items-start gap-3 py-3">
                <FileText className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700" />
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-navy-900">{d.name} <Badge tone={d.status === "approved" ? "green" : d.status === "revision_requested" ? "red" : "amber"}>{d.status.replace("_", " ")}</Badge></p>
                  <p className="text-xs text-muted">{d.caseRef} · v{d.version} · {d.category} · {d.fileType} · {d.sizeKb} KB · by {d.uploadedBy} · {d.uploadedAt.slice(0, 10)}</p>
                </div>
                {isLiveBackend ? (
                  <button type="button" onClick={() => download(d.id, d.name)} className="flex shrink-0 items-center gap-1 rounded-lg border border-line px-2 py-1 text-xs font-medium text-emerald-700 hover:bg-paper" aria-label={`Download ${d.name}`}>
                    <Download className="h-3.5 w-3.5" /> Download
                  </button>
                ) : null}
              </li>
            ))}
            {docs.length === 0 ? <li className="py-4"><Empty title="No documents yet" sub="Upload your first document metadata with the form." /></li> : null}
          </ul>
        </Card>
      </div>
    </Shell>
  );
}
