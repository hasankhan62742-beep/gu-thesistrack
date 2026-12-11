"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { Card, CardHeader, Badge } from "@/components/ui";
import { API_ENDPOINT_GROUPS, isLiveBackend, API_BASE } from "@/lib/api-client";
import { BookMarked, ShieldCheck, Rocket } from "lucide-react";

const TABLES: { name: string; cols: string }[] = [
  { name: "permissions", cols: "id, code, resource, action, description" },
  { name: "roles", cols: "id, name, label, description, is_system" },
  { name: "tenants", cols: "id, slug, name, short_name, country, domain, primary_color, secondary_color" },
  { name: "integration_settings", cols: "id, provider, is_configured, is_enabled, config, last_tested_at, last_test_status, tenant_id" },
  { name: "research_workflows", cols: "id, name, description, is_default, is_active, version, tenant_id, created_at" },
  { name: "role_permissions", cols: "role_id, permission_id" },
  { name: "system_settings", cols: "id, key, value, tenant_id, created_at, updated_at, deleted_at" },
  { name: "university_profiles", cols: "id, established_year, address, city, province, website, vice_chancellor, registrar" },
  { name: "users", cols: "id, email, password_hash, full_name, phone, is_active, is_verified, last_login_at" },
  { name: "audit_logs", cols: "id, tenant_id, actor_id, actor_email, action, resource_type, resource_id, details" },
  { name: "faculties", cols: "id, name, code, dean_user_id, tenant_id, created_at, updated_at, deleted_at" },
  { name: "notification_preferences", cols: "id, user_id, in_app_enabled, email_enabled, whatsapp_enabled, whatsapp_consent, whatsapp_phone, tenant_id" },
  { name: "user_profiles", cols: "id, user_id, designation, cnic_last4, office, bio, tenant_id, created_at" },
  { name: "user_roles", cols: "user_id, role_id, tenant_id, granted_by, granted_at" },
  { name: "workflow_stages", cols: "id, workflow_id, name, description, order_index, sla_days, owner_role, escalation_role" },
  { name: "departments", cols: "id, faculty_id, name, code, hod_user_id, coordinator_user_id, tenant_id, created_at" },
  { name: "co_supervisors", cols: "id, user_id, department_id, designation, tenant_id, created_at, updated_at, deleted_at" },
  { name: "programs", cols: "id, department_id, name, degree_level, duration_years, thesis_required, tenant_id, created_at" },
  { name: "supervisors", cols: "id, user_id, department_id, designation, max_students, is_hec_approved, tenant_id, created_at" },
  { name: "academic_sessions", cols: "id, program_id, label, start_date, end_date, academic_year, tenant_id, created_at" },
  { name: "compliance_rules", cols: "id, rule_code, description, program_id, effective_from, version, is_active, is_approved" },
  { name: "research_students", cols: "id, user_id, registration_no, program_id, session_id, department_id, enrollment_date, status" },
  { name: "research_cases", cols: "id, case_ref, student_id, supervisor_id, co_supervisor_id, title, title_urdu, research_area" },
  { name: "citation_records", cols: "id, case_id, raw_text, authors, year, title, journal, doi" },
  { name: "examiner_nominations", cols: "id, case_id, examiner_name, examiner_email, institution, expertise, nominated_by, status" },
  { name: "notifications", cols: "id, user_id, case_id, event_type, channel, title, body, status" },
  { name: "progress_reports", cols: "id, case_id, period_label, submitted_by, content, supervisor_feedback, status, submitted_at" },
  { name: "research_milestones", cols: "id, case_id, category, title, due_date, completed_date, status, progress_percent" },
  { name: "research_topics", cols: "id, case_id, title, version, submitted_by, status, tenant_id, created_at" },
  { name: "stage_approvals", cols: "id, case_id, stage_id, approver_id, decision, remarks, decided_at, tenant_id" },
  { name: "supervision_meetings", cols: "id, case_id, supervisor_id, meeting_date, mode, notes, next_action, tenant_id" },
  { name: "support_tickets", cols: "id, ticket_ref, user_id, case_id, subject, description, status, priority" },
  { name: "thesis_documents", cols: "id, case_id, category, file_name, mime_type, file_size_bytes, storage_key, storage_bucket" },
  { name: "viva_schedules", cols: "id, case_id, scheduled_at, venue, mode, committee, status, tenant_id" },
  { name: "workflow_instances", cols: "id, case_id, workflow_id, current_stage_id, status, started_at, completed_at, tenant_id" },
  { name: "basr_meetings", cols: "id, meeting_ref, meeting_date, venue, chairperson, status, minutes_document_id, tenant_id" },
  { name: "compliance_checks", cols: "id, case_id, document_id, rule_id, rule_version, result, evidence, explanation" },
  { name: "degree_processing", cols: "id, case_id, status, final_thesis_document_id, repository_submitted, degree_no, issued_date, tenant_id" },
  { name: "document_versions", cols: "id, document_id, version, storage_key, file_size_bytes, receipt_hash, uploaded_by, uploaded_at" },
  { name: "examiner_assignments", cols: "id, case_id, nomination_id, examiner_user_id, examiner_name, examiner_type, assigned_at, dispatch_date" },
  { name: "integrity_reports", cols: "id, case_id, document_id, provider, similarity_percent, report_date, report_document_id, reviewing_officer_id" },
  { name: "policy_documents", cols: "id, title, ref_no, issued_date, document_id, is_approved, approved_by, version" },
  { name: "synopsis_submissions", cols: "id, case_id, document_id, version, status, submitted_at, reviewed_by, review_comment" },
  { name: "thesis_submissions", cols: "id, case_id, document_id, version, submission_type, status, receipt_hash, submitted_at" },
  { name: "viva_results", cols: "id, viva_id, case_id, outcome, corrections_required, decided_at, recorded_by, tenant_id" },
  { name: "workflow_actions", cols: "id, instance_id, case_id, from_stage_id, to_stage_id, action, actor_id, comment" },
  { name: "basr_agenda_items", cols: "id, meeting_id, case_id, agenda_no, item_type, status, tenant_id, created_at" },
  { name: "correction_records", cols: "id, case_id, viva_result_id, description, status, due_date, submitted_at, verified_by" },
  { name: "evaluation_reports", cols: "id, assignment_id, case_id, document_id, recommendation, submitted_at, comments, tenant_id" },
  { name: "basr_decisions", cols: "id, agenda_item_id, case_id, meeting_id, decision_type, decision_date, approval_ref, decision_maker" },
];

export default function DocsPage() {
  const [tab, setTab] = useState<"schema" | "api" | "security" | "report">("schema");
  const [q, setQ] = useState("");
  const tables = TABLES.filter((t) => !q || t.name.includes(q.toLowerCase()));
  const groups = [...new Set(API_ENDPOINT_GROUPS.map((e) => e.group))];

  return (
    <Shell>
      <h1 className="text-[28px] leading-tight font-bold text-navy-900">Docs &amp; Schema</h1>
      <p className="mt-1 text-sm text-muted">Schema explorer, API documentation, security checklist and implementation report.</p>
      <p className="mt-2 inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-semibold">
        <Badge tone={isLiveBackend ? "green" : "amber"}>{isLiveBackend ? `Live backend connected: ${API_BASE}` : "Demo mode — local data; live backend NOT connected (set NEXT_PUBLIC_API_URL)"}</Badge>
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        {([
          { id: "schema", label: "Schema Explorer", icon: BookMarked },
          { id: "api", label: "API Docs", icon: BookMarked },
          { id: "security", label: "Security Checklist", icon: ShieldCheck },
          { id: "report", label: "Implementation Report", icon: Rocket },
        ] as const).map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)} className={`flex items-center gap-1.5 rounded-full px-4 py-2 text-sm font-medium ${tab === t.id ? "bg-emerald-700 text-white" : "border border-slate-300 bg-white text-navy-900 hover:bg-slate-50"}`}>
            <t.icon className="h-4 w-4" /> {t.label}
          </button>
        ))}
      </div>

      {tab === "schema" ? (
        <Card className="mt-4">
          <CardHeader title={`Database schema — ${TABLES.length} tables`} sub="From db/migrations/0001_initial.sql (key columns shown)"
            action={<input className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" placeholder="Filter tables…" value={q} onChange={(e) => setQ(e.target.value)} />} />
          <ul className="divide-y divide-slate-100 px-5">
            {tables.map((t) => (
              <li key={t.name} className="py-3">
                <p className="font-mono text-sm font-semibold text-navy-900">{t.name}</p>
                <p className="font-mono text-xs text-muted">{t.cols}</p>
              </li>
            ))}
            {tables.length === 0 ? <li className="py-4 text-sm text-muted">No tables match.</li> : null}
          </ul>
        </Card>
      ) : null}

      {tab === "api" ? (
        <Card className="mt-4">
          <CardHeader title="API — /api/v1 endpoint groups" sub={isLiveBackend ? "Live backend configured — the typed client in lib/api-client.ts calls these endpoints." : "The live backend is not connected in demo mode. These are the endpoints the FastAPI backend exposes (see backend/app/routers)."} />
          <div className="space-y-5 px-5 py-4">
            {groups.map((g) => (
              <div key={g}>
                <h3 className="font-semibold text-navy-900">{g}</h3>
                <ul className="mt-1 divide-y divide-slate-100">
                  {API_ENDPOINT_GROUPS.filter((e) => e.group === g).map((e) => (
                    <li key={e.method + e.path} className="py-2 text-sm">
                      <span className={`mr-2 rounded px-1.5 py-0.5 font-mono text-xs font-bold ${e.method === "GET" ? "bg-emerald-100 text-emerald-800" : "bg-emerald-100 text-emerald-800"}`}>{e.method}</span>
                      <span className="font-mono text-navy-900">{e.path}</span>
                      <span className="block text-muted">{e.description}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </Card>
      ) : null}

      {tab === "security" ? (
        <Card className="mt-4">
          <CardHeader title="Security checklist" sub="What is done in this demo build — and what is still required for production" />
          <ul className="divide-y divide-slate-100 px-5">
            {[
              { item: "Demo auth only, clearly labelled", done: true, note: "Client-side role selection with password demo123. NOT real authentication — must be replaced by the FastAPI JWT flow (lib/api-client.ts login) before any real use." },
              { item: "Role + tenant scoping enforced in the store", done: true, note: "Students see only their own cases; examiners only assigned cases; tenants are isolated. Denied actions are audit-logged." },
              { item: "No secrets in frontend code", done: true, note: "No API keys, tokens or credentials are hard-coded. The only env var is NEXT_PUBLIC_API_URL." },
              { item: "No real student records", done: true, note: "All data is fictional and DEMO-labelled." },
              { item: "Server-side authorization (FastAPI)", done: false, note: "STUBBED in this frontend: frontend checks are cosmetic. The backend must re-check every role/tenant on each request." },
              { item: "Rate limiting", done: false, note: "Not implemented in the backend yet (known gap from the backend build)." },
              { item: "Postgres row-level security (RLS)", done: false, note: "Not implemented yet; app-level isolation is tested in the backend." },
              { item: "MFA", done: false, note: "Not implemented." },
              { item: "Private object storage for documents", done: false, note: "Demo stores document metadata only. Production needs signed-URL uploads to a private bucket." },
              { item: "WhatsApp / Email / Turnitin credentials", done: false, note: "NOT CONFIGURED. Configure via the admin Integrations tab in a production deployment only." },
            ].map((s) => (
              <li key={s.item} className="flex items-start gap-3 py-3">
                <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-xs font-bold text-white ${s.done ? "bg-emerald-600" : "bg-[#FBF5E8]0"}`}>{s.done ? "✓" : "!"}</span>
                <div>
                  <p className="text-sm font-medium text-navy-900">{s.item} <Badge tone={s.done ? "green" : "amber"}>{s.done ? "Done (demo)" : "Required for production"}</Badge></p>
                  <p className="text-sm text-slate-600">{s.note}</p>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      {tab === "report" ? (
        <Card className="mt-4">
          <CardHeader title="Implementation Report" sub="What this frontend build delivers, what is partial, and what is still stubbed" />
          <div className="space-y-6 px-5 py-4">
            <div>
              <h3 className="font-semibold text-emerald-700">Completed</h3>
              <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
                <li>Next.js 15 + TypeScript + Tailwind frontend, 25 pages, app shell with role + tenant switchers.</li>
                <li>Seed data derived exactly from 0002_seed_demo.sql: 4 faculties, 27 departments (the real GU structure), 6 programs, 25 scholars, 8 supervisors, 15 cases, 28 stages, 10 compliance rules, 1 BASR meeting, 3 notifications.</li>
                <li>Client-side compliance engine mirroring backend compliance.py (BASR-01..10) and integrity engine mirroring integrity.py, running on real text.</li>
                <li>Role-scoped cases, tenant isolation (second fictional tenant), BASR decisions with generated refs, supervisor reviews, viva scheduling/outcomes, document metadata + versioning, submissions that move case stages, progress reports, tickets, notifications with DEMO—NOT SENT simulation, analytics computed from live state, CSV exports, audit log.</li>
                <li>In-browser QA page (/qa) running real checks.</li>
              </ul>
            </div>
            <div>
              <h3 className="font-semibold text-[#8A6D1B]">Partial</h3>
              <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
                <li>API client (lib/api-client.ts) is a typed contract; it calls the FastAPI backend only when NEXT_PUBLIC_API_URL is set — otherwise demo mode.</li>
                <li>Document uploads store metadata only; no file storage, no signed URLs, no private bucket.</li>
                <li>Monthly trend chart is derived from the current filtered total (demo approximation, labelled as such).</li>
                <li>Second-tenant cases are fictional additions (3 cases) created only to prove isolation — they are not in the SQL seed.</li>
              </ul>
            </div>
            <div>
              <h3 className="font-semibold text-red-700">Stubbed / not built</h3>
              <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
                <li>Live backend connection (no backend URL is set in this build).</li>
                <li>WhatsApp, Email, Turnitin and DOI/Crossref integrations — NOT CONFIGURED, adapter descriptions only.</li>
                <li>Real authentication (JWT), server-side authorization, rate limiting, Postgres RLS, MFA.</li>
                <li>Real file storage for documents.</li>
              </ul>
            </div>
            <div>
              <h3 className="font-semibold text-navy-900">Exact next deployment actions</h3>
              <ol className="mt-1 list-decimal space-y-1 pl-5 text-sm text-slate-700">
                <li>Deploy the FastAPI backend (backend/) to a host and note its public URL.</li>
                <li>Set <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs">NEXT_PUBLIC_API_URL=&lt;backend-url&gt;/api/v1</code> in the Vercel project environment variables.</li>
                <li>Push this frontend to GitHub and deploy to Vercel (handled by the deployment agent).</li>
                <li>Verify the Vercel app shows “Live backend connected” and that login goes through the backend JWT flow.</li>
                <li>Replace demo auth with real accounts before any real user access; configure integrations only with real credentials.</li>
              </ol>
            </div>
          </div>
        </Card>
      ) : null}
    </Shell>
  );
}
