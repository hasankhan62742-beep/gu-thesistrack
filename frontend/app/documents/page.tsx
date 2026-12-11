"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { useStore, visibleCases } from "@/lib/store";
import { Card, CardHeader, Btn, Badge, Field, inputCls, Empty } from "@/components/ui";
import { Upload, FileText } from "lucide-react";

const CATEGORIES = ["Synopsis", "Thesis draft", "Final thesis", "Progress report", "Declaration", "Annexure", "Other"];
const MAX_KB = 10 * 1024;

export default function DocumentsPage() {
  const store = useStore();
  const cases = visibleCases(store);
  const [caseId, setCaseId] = useState(cases[0]?.id ?? "");
  const [name, setName] = useState("");
  const [category, setCategory] = useState(CATEGORIES[0]);
  const [fileName, setFileName] = useState("");
  const [fileType, setFileType] = useState("");
  const [sizeKb, setSizeKb] = useState(0);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [filter, setFilter] = useState("all");

  const docs = store.documents.filter((d) => (filter === "all" || d.status === filter) && cases.some((c) => c.id === d.caseId));

  const onFile = (f: File | undefined) => {
    setError(""); setMsg("");
    if (!f) return;
    const ext = f.name.split(".").pop()?.toLowerCase() ?? "";
    if (!["pdf", "docx"].includes(ext)) { setError(`Only PDF and DOCX files are accepted. “${f.name}” is a .${ext} file.`); return; }
    if (f.size > MAX_KB * 1024) { setError(`File is ${(f.size / 1024 / 1024).toFixed(1)} MB — the limit is 10 MB.`); return; }
    setFileName(f.name); setFileType(ext.toUpperCase()); setSizeKb(Math.round(f.size / 1024));
    if (!name) setName(f.name);
  };

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    setError(""); setMsg("");
    const c = cases.find((x) => x.id === caseId);
    if (!c) { setError("Choose a case first."); return; }
    if (!name.trim()) { setError("Enter a document name."); return; }
    if (!fileName) { setError("Choose a PDF or DOCX file first."); return; }
    store.submitDocument({ caseId: c.id, caseRef: c.caseRef, name: name.trim(), category, fileType, sizeKb, uploadedBy: store.user?.name ?? "Demo user" });
    setMsg(`Document metadata for “${name.trim()}” saved (version recorded). Files are not stored in demo mode — only metadata is kept.`);
    setName(""); setFileName(""); setFileType(""); setSizeKb(0);
  };

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Document Center</h1>
      <p className="mt-1 text-sm text-muted">Upload metadata + versioning, persisted in this browser (localStorage). PDF / DOCX only, 10 MB limit. Files themselves are not stored in demo mode.</p>

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Upload a document" sub="Metadata is recorded; the file itself is not uploaded to any server in demo mode" />
          <form onSubmit={submit} className="space-y-4 px-5 py-4">
            <Field label="Case">
              <select className={inputCls} value={caseId} onChange={(e) => setCaseId(e.target.value)}>
                {cases.map((c) => <option key={c.id} value={c.id}>{c.caseRef} — {c.title}</option>)}
              </select>
            </Field>
            <Field label="Document name">
              <input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Synopsis — final draft" />
            </Field>
            <Field label="Category">
              <select className={inputCls} value={category} onChange={(e) => setCategory(e.target.value)}>
                {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
              </select>
            </Field>
            <Field label="File (PDF or DOCX, max 10 MB)" hint={fileName ? `Selected: ${fileName} (${fileType}, ${sizeKb} KB)` : "No file selected yet"}>
              <input type="file" accept=".pdf,.docx" className={inputCls} onChange={(e) => onFile(e.target.files?.[0])} />
            </Field>
            {error ? <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
            {msg ? <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{msg}</p> : null}
            <Btn type="submit"><Upload className="h-4 w-4" /> Save document metadata</Btn>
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
              </li>
            ))}
            {docs.length === 0 ? <li className="py-4"><Empty title="No documents yet" sub="Upload your first document metadata with the form." /></li> : null}
          </ul>
        </Card>
      </div>
    </Shell>
  );
}
