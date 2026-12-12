import Link from "next/link";
import Image from "next/image";
import { STAGES } from "@/lib/catalog";
import { ArrowRight, ShieldCheck, Fingerprint, Landmark, Bell, BarChart3, FileText, AlertTriangle, GraduationCap } from "lucide-react";

export default function LandingPage() {
  const preview = STAGES.slice(0, 8);
  return (
    <div className="min-h-screen bg-paper">
      <div className="bg-gold px-3 py-1 text-center text-[11px] font-semibold leading-tight text-navy-950">
        Prototype — Proposed for Ghazi University.
      </div>
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4">
        <div className="flex items-center gap-3">
          <Image src="/gu-logo.png" alt="Ghazi University emblem — authentic logo from gudgk.edu.pk" width={48} height={44} className="h-11 w-auto object-contain" />
          <span>
            <span className="block text-lg font-bold leading-tight text-navy-900">GU ThesisTrack</span>
            <span className="block text-xs text-muted">Research Lifecycle &amp; Thesis Governance</span>
            <span className="mt-0.5 inline-block rounded bg-gold/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#A34E08]">Prototype — Proposed for Ghazi University</span>
          </span>
        </div>
        <nav className="flex items-center gap-2">
          <Link href="/docs" className="rounded-lg px-3 py-2 text-sm font-medium text-navy-900 hover:bg-slate-200">Docs</Link>
          <Link href="/login" className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800">Login</Link>
        </nav>
      </header>

      <main className="mx-auto max-w-6xl px-4 pb-16">
        <section className="rounded-2xl bg-navy-900 px-6 py-14 text-white md:px-12">
          <p className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-gold-light">
            <GraduationCap className="h-4 w-4" /> Prototype — Proposed for Ghazi University · Pilot build · live database
          </p>
          <h1 className="mt-5 max-w-3xl font-serif text-4xl font-bold leading-tight md:text-5xl">
            From Research Proposal to Degree — Every Stage, Accountable and Traceable
          </h1>
          <p className="mt-4 max-w-2xl text-slate-300">
            GU ThesisTrack follows every postgraduate thesis at Ghazi University through a 28-stage
            pipeline — topic, synopsis, BASR decision, research, examination, viva and degree —
            with the people, documents and decisions recorded at each step.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href="/login" className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-5 py-3 text-sm font-semibold text-white hover:bg-emerald-600">
              Open ThesisTrack <ArrowRight className="h-4 w-4" />
            </Link>
            <Link href="/docs" className="rounded-lg border border-white/30 px-5 py-3 text-sm font-semibold text-white hover:bg-white/10">Read the docs &amp; schema</Link>
          </div>
          <div className="mt-10 grid grid-cols-2 gap-4 md:grid-cols-4">
            {[
              { n: String(STAGES.length), l: "Workflow stages" },
              { n: "27", l: "Departments · 4 faculties" },
              { n: "12", l: "User roles" },
              { n: "4", l: "Faculties" },
            ].map((s) => (
              <div key={s.l} className="rounded-xl bg-white/5 px-4 py-3">
                <p className="text-[28px] leading-tight font-bold text-gold-light">{s.n}</p>
                <p className="text-xs text-slate-300">{s.l}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="mt-10">
          <h2 className="text-[20px] font-semibold text-navy-900">What it does</h2>
          <div className="mt-4 grid gap-4 md:grid-cols-3">
            {[
              { icon: Landmark, title: "BASR workspace", text: "A decision queue with days-pending, meetings and human-only decisions — Approved, Approved with conditions, Revision required, Deferred, Rejected — each with a generated reference number. No auto-approve path." },
              { icon: ShieldCheck, title: "Compliance assistant", text: "Runs the 10 configurable BASR rules (GU-BASR/109/26) on real pasted text: abstract, keywords, committee, tense, references, citations. Informational score only; a human verifies." },
              { icon: Fingerprint, title: "Research integrity", text: "Parses bibliographies for real: DOI extraction, duplicate references, missing fields, uncited entries and in-text citations with no matching reference." },
              { icon: FileText, title: "Documents & submissions", text: "Versioned document metadata, synopsis / thesis submission forms that move the case stage and notify the supervisor." },
              { icon: Bell, title: "Notifications & escalation", text: "In-app notifications with configurable escalation thresholds. Email is configured for account verification codes; notification email and WhatsApp sends are not enabled yet — in-app notifications only." },
              { icon: BarChart3, title: "Analytics & audit", text: "Pipeline funnel, department comparison and stage timing computed live from your institution's data — plus a full audit log of every action." },
            ].map((f) => (
              <div key={f.title} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <f.icon className="h-6 w-6 text-emerald-700" />
                <h3 className="mt-3 font-semibold text-navy-900">{f.title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-slate-600">{f.text}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="mt-10">
          <h2 className="text-[20px] font-semibold text-navy-900">28-stage pipeline preview</h2>
          <p className="mt-1 text-sm text-muted">The configurable default workflow — not an official GU-approved sequence. Full list inside the app.</p>
          <ol className="mt-4 grid gap-2 md:grid-cols-2">
            {preview.map((s) => (
              <li key={s.id} className="flex items-center gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-xs font-bold text-emerald-700">{s.order}</span>
                <span className="text-sm font-medium text-navy-900">{s.name}</span>
                <span className="ml-auto text-xs text-slate-400">SLA {s.slaDays}d · {s.ownerRole}</span>
              </li>
            ))}
          </ol>
          <p className="mt-3 text-sm text-muted">…and 20 more stages, ending at Completed (stage 28).</p>
        </section>

        <section className="mt-10 rounded-xl border border-[#F3C48F] bg-[#FDF1E4] p-6">
          <h2 className="flex items-center gap-2 text-lg font-bold text-navy-900"><AlertTriangle className="h-5 w-5 text-[#B95A0E]" /> Honest limits of this pilot</h2>
          <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-700">
            <li>Real login is live (JWT, role-based access, audit log). Students and teachers create their own account with an email verification code; roles are granted by the university admin.</li>
            <li>WhatsApp, notification email and Turnitin are NOT configured yet (email verification and password-reset codes do work). WhatsApp needs Meta business verification; Turnitin needs a university licence.</li>
            <li>The live backend and database are connected (pilot). The system is a prototype proposed for Ghazi University — it is not yet an official university system.</li>
            <li>Document uploads are content-verified and kept in private storage; downloads use short-lived signed links only. If storage is ever unconfigured, uploads are refused — never faked.</li>
            <li>4 faculties and 27 departments are configured. Create your account with an emailed verification code; roles are granted by the admin.</li>
          </ul>
          <div className="mt-4 flex flex-wrap gap-3">
            <Link href="/login" className="rounded-lg bg-navy-900 px-4 py-2 text-sm font-medium text-white">Open ThesisTrack</Link>
            <Link href="/privacy" className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-navy-900">Privacy</Link>
            <Link href="/terms" className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-navy-900">Terms</Link>
            <Link href="/contact" className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-navy-900">Contact</Link>
          </div>
        </section>
      </main>
      <footer className="border-t border-slate-200 bg-white px-4 py-4 text-center text-xs text-muted">
        GU ThesisTrack — Research Lifecycle &amp; Thesis Governance · Prototype — Proposed for Ghazi University · Pilot build — live database. BASR rules source: GU-BASR/109/26 (19 Nov 2026).
      </footer>
    </div>
  );
}
