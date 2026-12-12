// Research Journey timeline — 18 milestones mapped from the 28-stage engine.
// Status is always shown as label + icon, never colour alone.
"use client";
import Link from "next/link";
import { JOURNEY, milestoneStatus, milestoneStages, milestoneOwner, milestoneDeadlineDays, type JourneyStatus } from "@/lib/journey";
import { Badge } from "@/components/ui";
import { CheckCircle2, Circle, Clock, AlertTriangle, FileText, MessageSquare } from "lucide-react";
import type { ResearchCase } from "@/lib/catalog";
import { useStore } from "@/lib/store";

function statusTone(s: JourneyStatus): "green" | "indigo" | "amber" | "red" | "slate" {
  return s === "Completed" || s === "Approved" ? "green" : s === "In Progress" || s === "Under Review" || s === "Submitted" ? "indigo" : s === "Revision Required" || s === "Overdue" ? "red" : s === "Rejected" ? "red" : s === "On Hold" ? "amber" : "slate";
}
function statusIcon(s: JourneyStatus) {
  if (s === "Completed" || s === "Approved") return <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-success" />;
  if (s === "In Progress" || s === "Under Review" || s === "Submitted") return <Clock className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700" />;
  if (s === "Revision Required" || s === "Overdue" || s === "Rejected") return <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-danger" />;
  return <Circle className="mt-0.5 h-5 w-5 shrink-0 text-slate-300" />;
}

export default function JourneyTimeline({ c, linkCases = false }: { c: ResearchCase; linkCases?: boolean }) {
  const store = useStore();
  const curOrder = store.stages.find((s) => s.id === c.currentStageId)?.order ?? 1;
  const docs = store.documents.filter((d) => d.caseId === c.id);
  const comments = store.comments.filter((x) => x.caseId === c.id);
  const decisions = store.basrDecisions.filter((d) => d.caseId === c.id);
  const nextMilestone = JOURNEY.find((m) => milestoneStatus(curOrder, m) === "In Progress");

  return (
    <div>
      {nextMilestone ? (
        <p className="mb-4 rounded-lg border border-line bg-emerald-50 px-4 py-3 text-sm text-navy-900">
          <strong>Next action:</strong> Milestone {nextMilestone.order} — {nextMilestone.name} (owner: {milestoneOwner(nextMilestone)}). Required documents: {nextMilestone.requiredDocs.join(", ")}.
        </p>
      ) : null}
      <ol className="relative space-y-0 border-l-2 border-line pl-0">
        {JOURNEY.map((m) => {
          const status = milestoneStatus(curOrder, m);
          const stages = milestoneStages(m);
          const active = status === "In Progress";
          return (
            <li key={m.id} className={`relative ml-6 pb-6 ${active ? "" : ""}`}>
              <span className="absolute -left-[34px] flex h-6 w-6 items-center justify-center rounded-full border-2 border-white bg-paper text-[11px] font-bold text-navy-900 shadow">
                {m.order}
              </span>
              <div className={`rounded-xl border px-4 py-3 ${active ? "border-emerald-200 bg-emerald-50" : "border-line bg-white"}`}>
                <div className="flex flex-wrap items-center gap-2">
                  {statusIcon(status)}
                  <span className="text-[15px] font-semibold text-navy-900">{m.name}</span>
                  <Badge tone={statusTone(status)}>{status}</Badge>
                  {active ? <Badge tone="indigo">current</Badge> : null}
                </div>
                <p className="mt-1 text-[13px] text-muted">
                  Owner: {milestoneOwner(m)} · SLA: {milestoneDeadlineDays(m)} days total · Covers stages {stages.map((s) => s.order).join(", ")}: {stages.map((s) => s.name).join(" → ")}
                </p>
                <p className="mt-1 flex flex-wrap items-center gap-1 text-[13px] text-muted">
                  <FileText className="h-3.5 w-3.5" /> Required docs: {m.requiredDocs.join(", ")}
                </p>
                {m.name === "BASR Approval" && decisions.length > 0 ? (
                  <p className="mt-1 text-[13px] text-muted">
                    <MessageSquare className="mr-1 inline h-3.5 w-3.5" />
                    Previous decision: {decisions[0].decision.replace(/_/g, " ")} ({decisions[0].approvalRef}, {decisions[0].date}) — {decisions[0].remarks}
                  </p>
                ) : null}
                {active && docs.length > 0 ? (
                  <p className="mt-1 text-[13px] text-muted">Documents on file for this case: {docs.map((d) => d.name).join(", ")}</p>
                ) : null}
                {active && comments.length > 0 ? (
                  <p className="mt-1 text-[13px] text-muted">Latest comment: “{comments[0].text}” — {comments[0].by}</p>
                ) : null}
                {linkCases ? (
                  <Link href={`/cases/${c.id}`} className="mt-2 inline-block text-sm font-medium text-emerald-700 hover:underline">Open case detail</Link>
                ) : null}
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
