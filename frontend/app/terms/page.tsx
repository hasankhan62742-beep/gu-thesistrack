import Link from "next/link";

function PublicPage({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-paper">
      <div className="bg-gold px-4 py-1.5 text-center text-xs font-semibold text-navy-900">DEMO — fictional data, demo auth only.</div>
      <header className="mx-auto flex max-w-3xl items-center justify-between px-4 py-4">
        <Link href="/" className="text-lg font-bold text-navy-900">GU ThesisTrack</Link>
        <Link href="/login" className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white">Demo login</Link>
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
    <PublicPage title="Terms — Demo Build">
      <p><strong>Demonstration only.</strong> This build of GU ThesisTrack is a prototype for evaluation. It is not an official system of Ghazi University, and nothing shown here is a real university decision, approval or record.</p>
      <p><strong>Fictional data:</strong> every scholar, supervisor, case, meeting and decision is fictional and labelled DEMO. Do not rely on any of it for real academic, administrative or legal purposes.</p>
      <p><strong>Demo auth:</strong> the login is a client-side demonstration with a shared demo password. It provides no security and must not be used with real accounts or real data.</p>
      <p><strong>Integrations:</strong> WhatsApp, Email, Turnitin and DOI/Crossref are NOT configured. Any “send” in this demo is simulated and labelled DEMO — NOT SENT.</p>
      <p><strong>Compliance and integrity scores:</strong> informational indicators only. They are never official approvals, and a human verification step is always required.</p>
      <p><strong>Liability:</strong> the demo is provided as-is for evaluation. A production deployment requires real authentication, server-side authorization, data protection, and formal university approval.</p>
    </PublicPage>
  );
}
