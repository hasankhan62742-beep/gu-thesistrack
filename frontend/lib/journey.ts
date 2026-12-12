// Research Journey — the signature 18-stage milestone presentation of the
// same 28-stage workflow engine. The 28 stages in lib/seed.ts are intact;
// each milestone maps onto one or more of them. Nothing is deleted.
import { STAGES, type WorkflowStage } from "./catalog";

export interface JourneyMilestone {
  id: string;
  order: number;
  name: string;
  stageIds: string[];
  requiredDocs: string[];
}

export const JOURNEY: JourneyMilestone[] = [
  { id: "j-01", order: 1, name: "Registration", stageIds: ["stage-01"], requiredDocs: ["Admission letter", "Registration form"] },
  { id: "j-02", order: 2, name: "Topic", stageIds: ["stage-02"], requiredDocs: ["Research topic proposal"] },
  { id: "j-03", order: 3, name: "Supervisor", stageIds: ["stage-03"], requiredDocs: ["Supervisor assignment letter"] },
  { id: "j-04", order: 4, name: "Synopsis", stageIds: ["stage-04"], requiredDocs: ["Synopsis document"] },
  { id: "j-05", order: 5, name: "Supervisor Review", stageIds: ["stage-05"], requiredDocs: ["Supervisor review remarks"] },
  { id: "j-06", order: 6, name: "Departmental Review", stageIds: ["stage-06", "stage-07"], requiredDocs: ["Departmental committee minutes", "Departmental recommendation"] },
  { id: "j-07", order: 7, name: "BASR Submission", stageIds: ["stage-08"], requiredDocs: ["BASR submission form"] },
  { id: "j-08", order: 8, name: "BASR Approval", stageIds: ["stage-09", "stage-10"], requiredDocs: ["BASR decision letter"] },
  { id: "j-09", order: 9, name: "Research Progress", stageIds: ["stage-11", "stage-12"], requiredDocs: ["Progress reports", "Meeting records"] },
  { id: "j-10", order: 10, name: "Thesis Submission", stageIds: ["stage-13", "stage-14", "stage-17"], requiredDocs: ["Thesis draft", "Final thesis"] },
  { id: "j-11", order: 11, name: "Compliance", stageIds: ["stage-15", "stage-16"], requiredDocs: ["Compliance check report", "Integrity review"] },
  { id: "j-12", order: 12, name: "Examiner Nomination", stageIds: ["stage-18", "stage-19"], requiredDocs: ["Examiner nomination form"] },
  { id: "j-13", order: 13, name: "External Evaluation", stageIds: ["stage-20"], requiredDocs: ["Examiner evaluation report"] },
  { id: "j-14", order: 14, name: "Viva", stageIds: ["stage-21", "stage-22", "stage-23"], requiredDocs: ["Viva schedule", "Viva result"] },
  { id: "j-15", order: 15, name: "Corrections", stageIds: ["stage-24"], requiredDocs: ["Correction record"] },
  { id: "j-16", order: 16, name: "Final Approval", stageIds: ["stage-25"], requiredDocs: ["Final approval letter"] },
  { id: "j-17", order: 17, name: "Repository", stageIds: ["stage-26"], requiredDocs: ["Repository submission receipt"] },
  { id: "j-18", order: 18, name: "Degree Processing", stageIds: ["stage-27", "stage-28"], requiredDocs: ["Degree notification"] },
];

export type JourneyStatus =
  | "Completed" | "In Progress" | "Submitted" | "Under Review" | "Revision Required"
  | "Approved" | "Rejected" | "On Hold" | "Overdue" | "Not Started";

export function milestoneStages(m: JourneyMilestone): WorkflowStage[] {
  return m.stageIds.map((id) => STAGES.find((s) => s.id === id)!).filter(Boolean);
}

export function milestoneStatus(currentStageOrder: number, m: JourneyMilestone): JourneyStatus {
  const orders = milestoneStages(m).map((s) => s.order);
  const first = Math.min(...orders);
  const last = Math.max(...orders);
  if (currentStageOrder > last) return "Completed";
  if (currentStageOrder >= first && currentStageOrder <= last) return "In Progress";
  return "Not Started";
}

export function milestoneOwner(m: JourneyMilestone): string {
  return milestoneStages(m)[0]?.ownerRole ?? "coordinator";
}

export function milestoneDeadlineDays(m: JourneyMilestone): number {
  return milestoneStages(m).reduce((a, s) => a + s.slaDays, 0);
}
