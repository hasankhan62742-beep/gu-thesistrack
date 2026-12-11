import Link from "next/link";

export default function ContactPage() {
  return (
    <div className="min-h-screen bg-paper">
      <div className="bg-gold px-4 py-1.5 text-center text-xs font-semibold text-navy-900">DEMO — fictional data, demo auth only.</div>
      <header className="mx-auto flex max-w-3xl items-center justify-between px-4 py-4">
        <Link href="/" className="text-lg font-bold text-navy-900">GU ThesisTrack</Link>
        <Link href="/login" className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white">Demo login</Link>
      </header>
      <main className="mx-auto max-w-3xl px-4 pb-16">
        <h1 className="text-3xl font-bold text-navy-900">Contact</h1>
        <div className="mt-4 space-y-4 rounded-xl border border-slate-200 bg-white p-6 text-sm leading-relaxed text-slate-700">
          <p><strong>GU ThesisTrack — demo build.</strong> There is no live support desk behind this demonstration. For questions about the demo itself, use the Support Tickets page inside the app (tickets are stored locally in your browser).</p>
          <p><strong>For the university:</strong> in a production deployment, contact details for the BASR office, ORIC and the Registrar would be listed here. None are published in this demo because no real contact channel is connected — email is NOT configured.</p>
          <p><strong>Demo data:</strong> all scholars, supervisors and cases shown are fictional. Do not send real personal information through this demo.</p>
        </div>
        <p className="mt-6 text-center text-xs text-muted"><Link href="/" className="text-emerald-700 hover:underline">Back to home</Link></p>
      </main>
    </div>
  );
}
