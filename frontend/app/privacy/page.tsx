import Link from "next/link";

function PublicPage({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-paper">
      <div className="bg-gold px-3 py-1 text-center text-[11px] font-semibold leading-tight text-navy-950">
        Prototype — Proposed for Ghazi University.
      </div>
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

export default function PrivacyPage() {
  return (
    <PublicPage title="Privacy — Pilot Build">
      <p><strong>Pilot build.</strong> GU ThesisTrack is a prototype proposed for Ghazi University and now runs on a live pilot database. It holds the university faculty and department structure and user accounts created with email verification; thesis records are entered only as the pilot progresses.</p>
      <p><strong>What is stored:</strong> account details, case records entered by authorised users, document metadata, support tickets and audit entries are stored in the pilot database (Supabase, Singapore). Access is through the role-based API only, and users can access only the records their role permits.</p>
      <p><strong>What is not collected:</strong> no advertising cookies, analytics or tracking. Passwords are stored only as secure hashes, never in plain text.</p>
      <p><strong>Account changes:</strong> ask the university admin to correct or remove your account. Audit entries record actions taken in the system and cannot be edited.</p>
      <p><strong>Production note:</strong> a production deployment must add a real privacy policy covering real personal data, lawful basis, retention, access controls and the university&apos;s data-protection obligations before any real user data is entered.</p>
    </PublicPage>
  );
}
