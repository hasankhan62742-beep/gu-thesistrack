// GU ThesisTrack — production catalogue (configuration, NOT demo data):
// the real Ghazi University structure (4 faculties, 27 departments),
// degree programmes, the 28-stage workflow, BASR compliance rules and
// the policy document reference. Safe to ship in the production bundle.
export type RoleId = 'super_admin' | 'university_admin' | 'basr_director' | 'oric_admin' | 'dean' | 'hod' | 'coordinator' | 'supervisor' | 'co_supervisor' | 'external_examiner' | 'student' | 'coe_staff';

export interface Tenant { id: string; name: string; shortName: string; }
export interface Faculty { id: string; name: string; code: string; }
export interface Department { id: string; facultyId: string; name: string; code: string; }
export interface Program { id: string; departmentId: string; name: string; degreeLevel: string; }
export interface Student { id: string; userId: string; name: string; email: string; registrationNo: string; programId: string; sessionId: string; departmentId: string; status: string; }
export interface Supervisor { id: string; userId: string; name: string; email: string; departmentId: string; designation: string; maxStudents: number; }
export interface WorkflowStage { id: string; name: string; order: number; slaDays: number; ownerRole: string; escalationRole: string; mandatoryApproval: boolean; }
export interface ResearchCase { id: string; caseRef: string; studentId: string; studentName: string; registrationNo: string; supervisorId: string; supervisorName: string; title: string; researchArea: string; currentStageId: string; status: string; progressPercent: number; departmentId: string; programId: string; departmentName?: string; stageEnteredAt?: string | null; basrRef?: string | null; programLevel?: string | null; coSupervisorId?: string; coSupervisorName?: string; studentEmail?: string | null; }
export interface ComplianceRule { id: string; code: string; description: string; effectiveFrom: string; version: number; isActive: boolean; isApproved: boolean; approvedBy: string; sourceRef: string; }
export interface SeedNotification { id: string; userId: string; caseId: string; eventType: string; channel: string; title: string; body: string; status: string; }

export const FACULTIES: Faculty[] = [
  {
    "id": "fac-sci",
    "name": "Faculty of Sciences",
    "code": "SCI"
  },
  {
    "id": "fac-arts",
    "name": "Faculty of Arts",
    "code": "ARTS"
  },
  {
    "id": "fac-agri",
    "name": "Faculty of Agricultural Sciences",
    "code": "AGRI"
  },
  {
    "id": "fac-mgmt",
    "name": "Faculty of Management & Social Sciences",
    "code": "MGMT"
  }
];
export const DEPARTMENTS: Department[] = [
  {
    "id": "dept-math",
    "facultyId": "fac-sci",
    "name": "Mathematics",
    "code": "MATH"
  },
  {
    "id": "dept-bot",
    "facultyId": "fac-sci",
    "name": "Botany",
    "code": "BOT"
  },
  {
    "id": "dept-chem",
    "facultyId": "fac-sci",
    "name": "Chemistry",
    "code": "CHEM"
  },
  {
    "id": "dept-cs",
    "facultyId": "fac-sci",
    "name": "Computer Science & IT",
    "code": "CS"
  },
  {
    "id": "dept-phys",
    "facultyId": "fac-sci",
    "name": "Physics",
    "code": "PHYS"
  },
  {
    "id": "dept-stats",
    "facultyId": "fac-sci",
    "name": "Statistics",
    "code": "STAT"
  },
  {
    "id": "dept-zoo",
    "facultyId": "fac-sci",
    "name": "Zoology",
    "code": "ZOO"
  },
  {
    "id": "dept-english",
    "facultyId": "fac-arts",
    "name": "English",
    "code": "ENG"
  },
  {
    "id": "dept-hist",
    "facultyId": "fac-arts",
    "name": "History & Political Science",
    "code": "HIST"
  },
  {
    "id": "dept-islamic",
    "facultyId": "fac-arts",
    "name": "Islamic Studies",
    "code": "ISL"
  },
  {
    "id": "dept-saraiki",
    "facultyId": "fac-arts",
    "name": "Saraiki and Balochi",
    "code": "SAR"
  },
  {
    "id": "dept-urdu",
    "facultyId": "fac-arts",
    "name": "Urdu",
    "code": "URDU"
  },
  {
    "id": "dept-agri-eng",
    "facultyId": "fac-agri",
    "name": "Agri. Engineering and Technology",
    "code": "AGRIENG"
  },
  {
    "id": "dept-agri-ext",
    "facultyId": "fac-agri",
    "name": "Agri. Extension & Education",
    "code": "AGRIEXT"
  },
  {
    "id": "dept-agronomy",
    "facultyId": "fac-agri",
    "name": "Agronomy",
    "code": "AGRO"
  },
  {
    "id": "dept-animal",
    "facultyId": "fac-agri",
    "name": "Animal Sciences",
    "code": "ANIM"
  },
  {
    "id": "dept-food",
    "facultyId": "fac-agri",
    "name": "Food Science & Technology",
    "code": "FOOD"
  },
  {
    "id": "dept-forestry",
    "facultyId": "fac-agri",
    "name": "Forestry, Range And Wildlife",
    "code": "FOR"
  },
  {
    "id": "dept-hort",
    "facultyId": "fac-agri",
    "name": "Horticulture",
    "code": "HORT"
  },
  {
    "id": "dept-pbg",
    "facultyId": "fac-agri",
    "name": "Plant Breeding and Genetics",
    "code": "PBG"
  },
  {
    "id": "dept-plant-path",
    "facultyId": "fac-agri",
    "name": "Plant Pathology",
    "code": "PPATH"
  },
  {
    "id": "dept-plant-prot",
    "facultyId": "fac-agri",
    "name": "Plant Protection",
    "code": "PPROT"
  },
  {
    "id": "dept-soil",
    "facultyId": "fac-agri",
    "name": "Soil and Environmental Sciences",
    "code": "SOIL"
  },
  {
    "id": "dept-bba",
    "facultyId": "fac-mgmt",
    "name": "Business Administration",
    "code": "BBA"
  },
  {
    "id": "dept-eco",
    "facultyId": "fac-mgmt",
    "name": "Economics",
    "code": "ECO"
  },
  {
    "id": "dept-edu",
    "facultyId": "fac-mgmt",
    "name": "Education",
    "code": "EDU"
  },
  {
    "id": "dept-soc",
    "facultyId": "fac-mgmt",
    "name": "Sociology",
    "code": "SOC"
  }
];
export const PROGRAMS: Program[] = [
  {
    "id": "prog-mphil",
    "departmentId": "dept-math",
    "name": "MPhil",
    "degreeLevel": "MPhil"
  },
  {
    "id": "prog-phd",
    "departmentId": "dept-math",
    "name": "PhD",
    "degreeLevel": "PhD"
  },
  {
    "id": "prog-ms",
    "departmentId": "dept-cs",
    "name": "MS",
    "degreeLevel": "MS"
  },
  {
    "id": "prog-mphil-eng",
    "departmentId": "dept-english",
    "name": "MPhil",
    "degreeLevel": "MPhil"
  },
  {
    "id": "prog-phd-eng",
    "departmentId": "dept-english",
    "name": "PhD",
    "degreeLevel": "PhD"
  },
  {
    "id": "prog-ms-eng",
    "departmentId": "dept-english",
    "name": "MS",
    "degreeLevel": "MS"
  }
];

/** Unique program names for filter dropdowns. PROGRAMS itself is
 *  per-department (Mathematics MPhil, English MPhil, …), so rendering
 *  PROGRAMS directly in a filter shows each name once per department —
 *  the duplicate "MPhil, PhD, MS, MPhil, PhD, MS" bug. */
export const PROGRAM_LEVELS: string[] = [...new Set(PROGRAMS.map((p) => p.name))];

export const STAGES: WorkflowStage[] = [
  {
    "id": "stage-01",
    "name": "Student Registration",
    "order": 1,
    "slaDays": 7,
    "ownerRole": "coordinator",
    "escalationRole": "hod",
    "mandatoryApproval": true
  },
  {
    "id": "stage-02",
    "name": "Research Topic Submission",
    "order": 2,
    "slaDays": 14,
    "ownerRole": "student",
    "escalationRole": "supervisor",
    "mandatoryApproval": true
  },
  {
    "id": "stage-03",
    "name": "Supervisor Assignment",
    "order": 3,
    "slaDays": 10,
    "ownerRole": "hod",
    "escalationRole": "dean",
    "mandatoryApproval": true
  },
  {
    "id": "stage-04",
    "name": "Synopsis Preparation",
    "order": 4,
    "slaDays": 30,
    "ownerRole": "student",
    "escalationRole": "supervisor",
    "mandatoryApproval": true
  },
  {
    "id": "stage-05",
    "name": "Supervisor Review",
    "order": 5,
    "slaDays": 14,
    "ownerRole": "supervisor",
    "escalationRole": "hod",
    "mandatoryApproval": true
  },
  {
    "id": "stage-06",
    "name": "Departmental Committee Review",
    "order": 6,
    "slaDays": 14,
    "ownerRole": "hod",
    "escalationRole": "dean",
    "mandatoryApproval": true
  },
  {
    "id": "stage-07",
    "name": "Departmental Recommendation",
    "order": 7,
    "slaDays": 7,
    "ownerRole": "hod",
    "escalationRole": "dean",
    "mandatoryApproval": true
  },
  {
    "id": "stage-08",
    "name": "BASR Submission",
    "order": 8,
    "slaDays": 7,
    "ownerRole": "coordinator",
    "escalationRole": "basr_director",
    "mandatoryApproval": true
  },
  {
    "id": "stage-09",
    "name": "BASR Review",
    "order": 9,
    "slaDays": 21,
    "ownerRole": "basr_director",
    "escalationRole": "basr_director",
    "mandatoryApproval": true
  },
  {
    "id": "stage-10",
    "name": "BASR Approval / Revision / Rejection",
    "order": 10,
    "slaDays": 30,
    "ownerRole": "basr_director",
    "escalationRole": "university_admin",
    "mandatoryApproval": true
  },
  {
    "id": "stage-11",
    "name": "Research Progress Monitoring",
    "order": 11,
    "slaDays": 90,
    "ownerRole": "student",
    "escalationRole": "supervisor",
    "mandatoryApproval": true
  },
  {
    "id": "stage-12",
    "name": "Progress Review",
    "order": 12,
    "slaDays": 14,
    "ownerRole": "supervisor",
    "escalationRole": "hod",
    "mandatoryApproval": true
  },
  {
    "id": "stage-13",
    "name": "Thesis Draft Submission",
    "order": 13,
    "slaDays": 30,
    "ownerRole": "student",
    "escalationRole": "supervisor",
    "mandatoryApproval": true
  },
  {
    "id": "stage-14",
    "name": "Supervisor Review (Thesis)",
    "order": 14,
    "slaDays": 21,
    "ownerRole": "supervisor",
    "escalationRole": "hod",
    "mandatoryApproval": true
  },
  {
    "id": "stage-15",
    "name": "Thesis Compliance Verification",
    "order": 15,
    "slaDays": 14,
    "ownerRole": "coordinator",
    "escalationRole": "hod",
    "mandatoryApproval": true
  },
  {
    "id": "stage-16",
    "name": "Research Integrity Review",
    "order": 16,
    "slaDays": 14,
    "ownerRole": "coordinator",
    "escalationRole": "basr_director",
    "mandatoryApproval": true
  },
  {
    "id": "stage-17",
    "name": "Final Thesis Submission",
    "order": 17,
    "slaDays": 7,
    "ownerRole": "student",
    "escalationRole": "supervisor",
    "mandatoryApproval": true
  },
  {
    "id": "stage-18",
    "name": "Examiner Nomination",
    "order": 18,
    "slaDays": 14,
    "ownerRole": "hod",
    "escalationRole": "basr_director",
    "mandatoryApproval": true
  },
  {
    "id": "stage-19",
    "name": "Examiner Assignment",
    "order": 19,
    "slaDays": 15,
    "ownerRole": "basr_director",
    "escalationRole": "university_admin",
    "mandatoryApproval": true
  },
  {
    "id": "stage-20",
    "name": "External Evaluation",
    "order": 20,
    "slaDays": 45,
    "ownerRole": "external_examiner",
    "escalationRole": "basr_director",
    "mandatoryApproval": true
  },
  {
    "id": "stage-21",
    "name": "Viva Voce Scheduling",
    "order": 21,
    "slaDays": 21,
    "ownerRole": "coordinator",
    "escalationRole": "hod",
    "mandatoryApproval": true
  },
  {
    "id": "stage-22",
    "name": "Viva Examination",
    "order": 22,
    "slaDays": 7,
    "ownerRole": "coe_staff",
    "escalationRole": "basr_director",
    "mandatoryApproval": true
  },
  {
    "id": "stage-23",
    "name": "Viva Decision",
    "order": 23,
    "slaDays": 7,
    "ownerRole": "basr_director",
    "escalationRole": "university_admin",
    "mandatoryApproval": true
  },
  {
    "id": "stage-24",
    "name": "Corrections and Revisions",
    "order": 24,
    "slaDays": 30,
    "ownerRole": "student",
    "escalationRole": "supervisor",
    "mandatoryApproval": true
  },
  {
    "id": "stage-25",
    "name": "Final Thesis Approval",
    "order": 25,
    "slaDays": 14,
    "ownerRole": "supervisor",
    "escalationRole": "hod",
    "mandatoryApproval": true
  },
  {
    "id": "stage-26",
    "name": "Repository Submission",
    "order": 26,
    "slaDays": 7,
    "ownerRole": "coordinator",
    "escalationRole": "university_admin",
    "mandatoryApproval": true
  },
  {
    "id": "stage-27",
    "name": "Degree Processing",
    "order": 27,
    "slaDays": 14,
    "ownerRole": "coe_staff",
    "escalationRole": "university_admin",
    "mandatoryApproval": true
  },
  {
    "id": "stage-28",
    "name": "Completed",
    "order": 28,
    "slaDays": 0,
    "ownerRole": "coe_staff",
    "escalationRole": "university_admin",
    "mandatoryApproval": true
  }
];

export const COMPLIANCE_RULES: ComplianceRule[] = [
  {
    "id": "rule-BASR-01",
    "code": "BASR-01",
    "description": "Abstract is contextualised",
    "effectiveFrom": "2026-11-19",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "Director BASR",
    "sourceRef": "GU-BASR/109/26"
  },
  {
    "id": "rule-BASR-02",
    "code": "BASR-02",
    "description": "Keywords present",
    "effectiveFrom": "2026-11-19",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "Director BASR",
    "sourceRef": "GU-BASR/109/26"
  },
  {
    "id": "rule-BASR-03",
    "code": "BASR-03",
    "description": "Supervisory committee on title page",
    "effectiveFrom": "2026-11-19",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "Director BASR",
    "sourceRef": "GU-BASR/109/26"
  },
  {
    "id": "rule-BASR-04",
    "code": "BASR-04",
    "description": "Future tense in abstract & methods",
    "effectiveFrom": "2026-11-19",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "Director BASR",
    "sourceRef": "GU-BASR/109/26"
  },
  {
    "id": "rule-BASR-05",
    "code": "BASR-05",
    "description": "Capitalised title; italic scientific names",
    "effectiveFrom": "2026-11-19",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "Director BASR",
    "sourceRef": "GU-BASR/109/26"
  },
  {
    "id": "rule-BASR-06",
    "code": "BASR-06",
    "description": "Contemporary references",
    "effectiveFrom": "2026-11-19",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "Director BASR",
    "sourceRef": "GU-BASR/109/26"
  },
  {
    "id": "rule-BASR-07",
    "code": "BASR-07",
    "description": "Standard abstract layout",
    "effectiveFrom": "2026-11-19",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "Director BASR",
    "sourceRef": "GU-BASR/109/26"
  },
  {
    "id": "rule-BASR-08",
    "code": "BASR-08",
    "description": "Single References heading",
    "effectiveFrom": "2026-11-19",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "Director BASR",
    "sourceRef": "GU-BASR/109/26"
  },
  {
    "id": "rule-BASR-09",
    "code": "BASR-09",
    "description": "Supervisor verifies citations",
    "effectiveFrom": "2026-11-19",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "Director BASR",
    "sourceRef": "GU-BASR/109/26"
  },
  {
    "id": "rule-BASR-10",
    "code": "BASR-10",
    "description": "Departmental approval for 1.5-year exit pathway",
    "effectiveFrom": "2026-11-19",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "Director BASR",
    "sourceRef": "GU-BASR/109/26"
  }
];

export const POLICY_DOC = { title: 'BASR General Instructions', refNo: 'GU-BASR/109/26', issuedDate: '2026-11-19', version: 1, approvedBy: 'Director BASR' };
