import Link from "next/link";

function PublicPage({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-paper">
      <div className="bg-gold px-4 py-1.5 text-center text-xs font-semibold text-navy-900">
        DEMO — fictional data, demo auth only.
      </div>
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

export default function PrivacyPage() {
  return (
    <PublicPage title="Privacy — Demo Build">
      <p><strong>This is a demonstration build.</strong> GU ThesisTrack (demo) contains only fictional data: fictional scholars, supervisors, cases and decisions. No real student records, no real personal data and no real university approvals exist in this build.</p>
      <p><strong>What is stored:</strong> demo state (your role choice, case actions, uploaded document metadata, tickets, audit entries) is stored only in your own browser via localStorage under the key <code className="rounded bg-slate-100 px-1 font-mono text-xs">gu-thesistrack-v1</code>. Nothing is sent to any server while the live backend is not connected.</p>
      <p><strong>What is not collected:</strong> no analytics, no tracking, no cookies for advertising, no real names, no contact details. The demo login (password <code className="rounded bg-slate-100 px-1 font-mono text-xs">demo123</code>) is not real authentication.</p>
      <p><strong>Reset:</strong> use the reset button in the app top bar to clear all demo state from your browser at any time.</p>
      <p><strong>Production note:</strong> a production deployment must add a real privacy policy covering real personal data, lawful basis, retention, access controls and the university&apos;s data-protection obligations before any real user data is entered.</p>
    </PublicPage>
  );
}
