import Link from "next/link";

function PublicPage({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-paper">
      <div className="bg-gold px-3 py-1 text-center text-[11px] font-semibold leading-tight text-navy-950">Prototype — Proposed for Ghazi University.</div>
      <header className="mx-auto flex max-w-3xl items-center justify-between px-4 py-4">
        <Link href="/" className="text-lg font-bold text-navy-900">GU ThesisTrack</Link>
        <Link href="/login" className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white">Login</Link>
      </header>
      <main className="mx-auto max-w-3xl px-4 pb-16">
        <h1 className="text-3xl font-bold text-navy-900">{title}</h1>
        <div className="mt-4 space-y-4 rounded-xl border border-slate-200 bg-white p-6 text-sm leading-relaxed text-slate-700">{children}</div>
        <p className="mt-6 text-center text-xs text-muted"><Link href="/" className="text-emerald-700 hover:underline">Back to home</Link></p>
      </main>
    </div>
  );
}

export default function TermsPage() {
  return (
    <PublicPage title="Terms — Pilot Build">
      <p><strong>Prototype only.</strong> GU ThesisTrack is a prototype proposed for Ghazi University. It is not an official university system, and nothing shown here is a real university decision, approval or record.</p>
      <p><strong>Pilot data:</strong> the pilot starts with the faculty and department structure and no student records. Any records added during evaluation are pilot/evaluation data unless Ghazi University formally adopts the system.</p>
      <p><strong>Login:</strong> access uses real role-based login. You create your own account with an emailed verification code; the university admin grants roles (BASR, supervisor, etc.) from inside the app. Keep your password private.</p>
      <p><strong>Integrations:</strong> WhatsApp, email notifications, Turnitin and DOI/Crossref are NOT configured yet, and nothing is sent through them.</p>
      <p><strong>Compliance and integrity scores:</strong> informational indicators only. They are never official approvals, and a human verification step is always required.</p>
      <p><strong>Liability:</strong> the pilot is provided as-is for evaluation. Production use requires formal Ghazi University approval, a data-protection review and configured integrations.</p>
    </PublicPage>
  );
}
