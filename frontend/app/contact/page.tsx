import Link from "next/link";

export default function ContactPage() {
  return (
    <div className="min-h-screen bg-paper">
      <div className="bg-gold px-3 py-1 text-center text-[11px] font-semibold leading-tight text-navy-950">Prototype — Proposed for Ghazi University.</div>
      <header className="mx-auto flex max-w-3xl items-center justify-between px-4 py-4">
        <Link href="/" className="text-lg font-bold text-navy-900">GU ThesisTrack</Link>
        <Link href="/login" className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white">Login</Link>
      </header>
      <main className="mx-auto max-w-3xl px-4 pb-16">
        <h1 className="text-3xl font-bold text-navy-900">Contact</h1>
        <div className="mt-4 space-y-4 rounded-xl border border-slate-200 bg-white p-6 text-sm leading-relaxed text-slate-700">
          <p><strong>GU ThesisTrack — pilot build.</strong> There is no live support desk yet. For questions about the pilot, use the Support Tickets page inside the app.</p>
          <p><strong>For the university:</strong> in a production deployment, contact details for the BASR office, ORIC and the Registrar would be listed here. None are published while this remains a prototype.</p>
          <p><strong>Pilot data:</strong> the database currently holds faculties, departments and admin accounts only. Do not enter real student personal information until Ghazi University formally adopts the system.</p>
        </div>
        <p className="mt-6 text-center text-xs text-muted"><Link href="/" className="text-emerald-700 hover:underline">Back to home</Link></p>
      </main>
    </div>
  );
}
