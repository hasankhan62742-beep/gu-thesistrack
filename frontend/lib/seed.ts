// GU ThesisTrack — DEMO seed data, derived EXACTLY from
// db/migrations/0002_seed_demo.sql. All rows are fictional, DEMO-labelled.
// No real student records, no real university approvals.

export type RoleId = 'super_admin' | 'university_admin' | 'basr_director' | 'oric_admin' | 'dean' | 'hod' | 'coordinator' | 'supervisor' | 'co_supervisor' | 'external_examiner' | 'student' | 'coe_staff';

export interface Tenant { id: string; name: string; shortName: string; }
export interface Faculty { id: string; name: string; code: string; }
export interface Department { id: string; facultyId: string; name: string; code: string; }
export interface Program { id: string; departmentId: string; name: string; degreeLevel: string; }
export interface Student { id: string; userId: string; name: string; email: string; registrationNo: string; programId: string; sessionId: string; departmentId: string; status: string; }
export interface Supervisor { id: string; userId: string; name: string; email: string; departmentId: string; designation: string; maxStudents: number; }
export interface WorkflowStage { id: string; name: string; order: number; slaDays: number; ownerRole: string; escalationRole: string; mandatoryApproval: boolean; }
export interface ResearchCase { id: string; caseRef: string; studentId: string; studentName: string; registrationNo: string; supervisorId: string; supervisorName: string; title: string; researchArea: string; currentStageId: string; status: string; progressPercent: number; departmentId: string; programId: string; }
export interface ComplianceRule { id: string; code: string; description: string; effectiveFrom: string; version: number; isActive: boolean; isApproved: boolean; approvedBy: string; sourceRef: string; }
export interface SeedNotification { id: string; userId: string; caseId: string; eventType: string; channel: string; title: string; body: string; status: string; }

export const TENANTS: Tenant[] = [
  { id: 'gu-tenant-001', name: 'Ghazi University', shortName: 'GU' },
  { id: 'demo-tenant-002', name: 'Demo University — North Campus (fictional)', shortName: 'DU-NC' },
];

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
export const STUDENTS: Student[] = [
  {
    "id": "stu-1",
    "userId": "user-stu1",
    "name": "Sara Demo (fictional)",
    "email": "stu1-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-001",
    "programId": "prog-mphil",
    "sessionId": "sess-f24",
    "departmentId": "dept-math",
    "status": "active"
  },
  {
    "id": "stu-2",
    "userId": "user-stu2",
    "name": "Ali Demo (fictional)",
    "email": "stu2-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-002",
    "programId": "prog-mphil",
    "sessionId": "sess-f24",
    "departmentId": "dept-bot",
    "status": "active"
  },
  {
    "id": "stu-3",
    "userId": "user-stu3",
    "name": "Fatima Demo (fictional)",
    "email": "stu3-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-003",
    "programId": "prog-phd",
    "sessionId": "sess-f24",
    "departmentId": "dept-eco",
    "status": "active"
  },
  {
    "id": "stu-4",
    "userId": "user-stu4",
    "name": "Usman Demo (fictional)",
    "email": "stu4-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-004",
    "programId": "prog-mphil-eng",
    "sessionId": "sess-f24",
    "departmentId": "dept-english",
    "status": "active"
  },
  {
    "id": "stu-5",
    "userId": "user-stu5",
    "name": "Maryam Demo (fictional)",
    "email": "stu5-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-005",
    "programId": "prog-mphil",
    "sessionId": "sess-f24",
    "departmentId": "dept-zoo",
    "status": "active"
  },
  {
    "id": "stu-6",
    "userId": "user-stu6",
    "name": "Bilal Demo (fictional)",
    "email": "stu6-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-006",
    "programId": "prog-ms",
    "sessionId": "sess-f24",
    "departmentId": "dept-cs",
    "status": "active"
  },
  {
    "id": "stu-7",
    "userId": "user-stu7",
    "name": "Ayesha Demo (fictional)",
    "email": "stu7-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-007",
    "programId": "prog-mphil",
    "sessionId": "sess-f24",
    "departmentId": "dept-bot",
    "status": "active"
  },
  {
    "id": "stu-8",
    "userId": "user-stu8",
    "name": "Hassan Demo (fictional)",
    "email": "stu8-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-008",
    "programId": "prog-phd",
    "sessionId": "sess-f24",
    "departmentId": "dept-math",
    "status": "active"
  },
  {
    "id": "stu-9",
    "userId": "user-stu9",
    "name": "Zainab Demo (fictional)",
    "email": "stu9-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-009",
    "programId": "prog-phd-eng",
    "sessionId": "sess-f24",
    "departmentId": "dept-english",
    "status": "active"
  },
  {
    "id": "stu-10",
    "userId": "user-stu10",
    "name": "Omar Demo (fictional)",
    "email": "stu10-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-010",
    "programId": "prog-phd",
    "sessionId": "sess-f24",
    "departmentId": "dept-math",
    "status": "active"
  },
  {
    "id": "stu-11",
    "userId": "user-stu11",
    "name": "Hira Demo (fictional)",
    "email": "stu11-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-011",
    "programId": "prog-phd",
    "sessionId": "sess-f24",
    "departmentId": "dept-bot",
    "status": "active"
  },
  {
    "id": "stu-12",
    "userId": "user-stu12",
    "name": "Danish Demo (fictional)",
    "email": "stu12-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-012",
    "programId": "prog-mphil",
    "sessionId": "sess-f24",
    "departmentId": "dept-eco",
    "status": "active"
  },
  {
    "id": "stu-13",
    "userId": "user-stu13",
    "name": "Noor Demo (fictional)",
    "email": "stu13-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-013",
    "programId": "prog-mphil",
    "sessionId": "sess-f24",
    "departmentId": "dept-cs",
    "status": "active"
  },
  {
    "id": "stu-14",
    "userId": "user-stu14",
    "name": "Kiran Demo (fictional)",
    "email": "stu14-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-014",
    "programId": "prog-phd",
    "sessionId": "sess-f24",
    "departmentId": "dept-zoo",
    "status": "active"
  },
  {
    "id": "stu-15",
    "userId": "user-stu15",
    "name": "Ahmed Demo (fictional)",
    "email": "stu15-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-015",
    "programId": "prog-ms",
    "sessionId": "sess-f24",
    "departmentId": "dept-bot",
    "status": "active"
  },
  {
    "id": "stu-16",
    "userId": "user-stu16",
    "name": "Mahnoor Demo (fictional)",
    "email": "stu16-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-016",
    "programId": "prog-mphil",
    "sessionId": "sess-f24",
    "departmentId": "dept-math",
    "status": "active"
  },
  {
    "id": "stu-17",
    "userId": "user-stu17",
    "name": "Saad Demo (fictional)",
    "email": "stu17-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-017",
    "programId": "prog-phd-eng",
    "sessionId": "sess-f24",
    "departmentId": "dept-english",
    "status": "active"
  },
  {
    "id": "stu-18",
    "userId": "user-stu18",
    "name": "Laiba Demo (fictional)",
    "email": "stu18-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-018",
    "programId": "prog-ms-eng",
    "sessionId": "sess-f24",
    "departmentId": "dept-english",
    "status": "active"
  },
  {
    "id": "stu-19",
    "userId": "user-stu19",
    "name": "Hamza Demo (fictional)",
    "email": "stu19-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-019",
    "programId": "prog-mphil",
    "sessionId": "sess-f24",
    "departmentId": "dept-math",
    "status": "active"
  },
  {
    "id": "stu-20",
    "userId": "user-stu20",
    "name": "Iqra Demo (fictional)",
    "email": "stu20-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-020",
    "programId": "prog-mphil",
    "sessionId": "sess-f24",
    "departmentId": "dept-bot",
    "status": "active"
  },
  {
    "id": "stu-21",
    "userId": "user-stu21",
    "name": "Taha Demo (fictional)",
    "email": "stu21-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-021",
    "programId": "prog-phd",
    "sessionId": "sess-f24",
    "departmentId": "dept-eco",
    "status": "active"
  },
  {
    "id": "stu-22",
    "userId": "user-stu22",
    "name": "Amna Demo (fictional)",
    "email": "stu22-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-022",
    "programId": "prog-phd",
    "sessionId": "sess-f24",
    "departmentId": "dept-cs",
    "status": "active"
  },
  {
    "id": "stu-23",
    "userId": "user-stu23",
    "name": "Farhan Demo (fictional)",
    "email": "stu23-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-023",
    "programId": "prog-phd",
    "sessionId": "sess-f24",
    "departmentId": "dept-bot",
    "status": "active"
  },
  {
    "id": "stu-24",
    "userId": "user-stu24",
    "name": "Sana Demo (fictional)",
    "email": "stu24-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2025-024",
    "programId": "prog-mphil",
    "sessionId": "sess-f24",
    "departmentId": "dept-zoo",
    "status": "active"
  },
  {
    "id": "stu-25",
    "userId": "user-stu25",
    "name": "Yasir Demo (fictional)",
    "email": "stu25-demo@gu-thesistrack.test",
    "registrationNo": "GU-DEMO-2024-025",
    "programId": "prog-ms",
    "sessionId": "sess-f24",
    "departmentId": "dept-math",
    "status": "active"
  }
];
export const SUPERVISORS: Supervisor[] = [
  {
    "id": "sup-1",
    "userId": "user-sup1",
    "name": "Dr. A. Demo (fictional)",
    "email": "sup1-demo@gu-thesistrack.test",
    "departmentId": "dept-math",
    "designation": "Professor (demo)",
    "maxStudents": 8
  },
  {
    "id": "sup-2",
    "userId": "user-sup2",
    "name": "Dr. B. Demo (fictional)",
    "email": "sup2-demo@gu-thesistrack.test",
    "departmentId": "dept-bot",
    "designation": "Professor (demo)",
    "maxStudents": 8
  },
  {
    "id": "sup-3",
    "userId": "user-sup3",
    "name": "Dr. C. Demo (fictional)",
    "email": "sup3-demo@gu-thesistrack.test",
    "departmentId": "dept-eco",
    "designation": "Professor (demo)",
    "maxStudents": 8
  },
  {
    "id": "sup-4",
    "userId": "user-sup4",
    "name": "Dr. D. Demo (fictional)",
    "email": "sup4-demo@gu-thesistrack.test",
    "departmentId": "dept-english",
    "designation": "Professor (demo)",
    "maxStudents": 8
  },
  {
    "id": "sup-5",
    "userId": "user-sup5",
    "name": "Dr. E. Demo (fictional)",
    "email": "sup5-demo@gu-thesistrack.test",
    "departmentId": "dept-zoo",
    "designation": "Professor (demo)",
    "maxStudents": 8
  },
  {
    "id": "sup-6",
    "userId": "user-sup6",
    "name": "Dr. F. Demo (fictional)",
    "email": "sup6-demo@gu-thesistrack.test",
    "departmentId": "dept-cs",
    "designation": "Professor (demo)",
    "maxStudents": 8
  },
  {
    "id": "sup-7",
    "userId": "user-sup7",
    "name": "Dr. G. Demo (fictional)",
    "email": "sup7-demo@gu-thesistrack.test",
    "departmentId": "dept-math",
    "designation": "Professor (demo)",
    "maxStudents": 8
  },
  {
    "id": "sup-8",
    "userId": "user-sup8",
    "name": "Dr. H. Demo (fictional)",
    "email": "sup8-demo@gu-thesistrack.test",
    "departmentId": "dept-bot",
    "designation": "Professor (demo)",
    "maxStudents": 8
  }
];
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
export const CASES: ResearchCase[] = [
  {
    "id": "case-01",
    "caseRef": "TT-GU-DEMO-001",
    "studentId": "stu-1",
    "studentName": "Sara Demo (fictional)",
    "registrationNo": "GU-DEMO-2024-001",
    "supervisorId": "sup-1",
    "supervisorName": "Dr. A. Demo (fictional)",
    "title": "Stability Analysis of Fractional-Order Epidemic Models",
    "researchArea": "Mathematics",
    "currentStageId": "stage-02",
    "status": "in_progress",
    "progressPercent": 4,
    "departmentId": "dept-math",
    "programId": "prog-mphil"
  },
  {
    "id": "case-02",
    "caseRef": "TT-GU-DEMO-002",
    "studentId": "stu-2",
    "studentName": "Ali Demo (fictional)",
    "registrationNo": "GU-DEMO-2025-002",
    "supervisorId": "sup-2",
    "supervisorName": "Dr. B. Demo (fictional)",
    "title": "Drought Tolerance in Triticum aestivum under Canal-Water Shortage",
    "researchArea": "Botany",
    "currentStageId": "stage-03",
    "status": "in_progress",
    "progressPercent": 7,
    "departmentId": "dept-bot",
    "programId": "prog-mphil"
  },
  {
    "id": "case-03",
    "caseRef": "TT-GU-DEMO-003",
    "studentId": "stu-3",
    "studentName": "Fatima Demo (fictional)",
    "registrationNo": "GU-DEMO-2024-003",
    "supervisorId": "sup-3",
    "supervisorName": "Dr. C. Demo (fictional)",
    "title": "Microfinance Access and Household Income in South Punjab",
    "researchArea": "Economics",
    "currentStageId": "stage-05",
    "status": "in_progress",
    "progressPercent": 14,
    "departmentId": "dept-eco",
    "programId": "prog-phd"
  },
  {
    "id": "case-04",
    "caseRef": "TT-GU-DEMO-004",
    "studentId": "stu-4",
    "studentName": "Usman Demo (fictional)",
    "registrationNo": "GU-DEMO-2025-004",
    "supervisorId": "sup-4",
    "supervisorName": "Dr. D. Demo (fictional)",
    "title": "Saraiki-Urdu Code-Switching in Dera Ghazi Khan Classrooms",
    "researchArea": "English",
    "currentStageId": "stage-06",
    "status": "in_progress",
    "progressPercent": 18,
    "departmentId": "dept-english",
    "programId": "prog-mphil-eng"
  },
  {
    "id": "case-05",
    "caseRef": "TT-GU-DEMO-005",
    "studentId": "stu-5",
    "studentName": "Maryam Demo (fictional)",
    "registrationNo": "GU-DEMO-2024-005",
    "supervisorId": "sup-5",
    "supervisorName": "Dr. E. Demo (fictional)",
    "title": "Seasonal Variation of Indus River Fish Diversity near Taunsa",
    "researchArea": "Zoology",
    "currentStageId": "stage-08",
    "status": "in_progress",
    "progressPercent": 25,
    "departmentId": "dept-zoo",
    "programId": "prog-mphil"
  },
  {
    "id": "case-06",
    "caseRef": "TT-GU-DEMO-006",
    "studentId": "stu-6",
    "studentName": "Bilal Demo (fictional)",
    "registrationNo": "GU-DEMO-2025-006",
    "supervisorId": "sup-6",
    "supervisorName": "Dr. F. Demo (fictional)",
    "title": "Urdu Handwriting Recognition with Lightweight CNN Models",
    "researchArea": "Computer Science",
    "currentStageId": "stage-10",
    "status": "in_progress",
    "progressPercent": 32,
    "departmentId": "dept-cs",
    "programId": "prog-ms"
  },
  {
    "id": "case-07",
    "caseRef": "TT-GU-DEMO-007",
    "studentId": "stu-7",
    "studentName": "Ayesha Demo (fictional)",
    "registrationNo": "GU-DEMO-2024-007",
    "supervisorId": "sup-7",
    "supervisorName": "Dr. G. Demo (fictional)",
    "title": "Green Synthesis of Silver Nanoparticles from Local Plant Extracts",
    "researchArea": "Chemistry",
    "currentStageId": "stage-11",
    "status": "in_progress",
    "progressPercent": 36,
    "departmentId": "dept-bot",
    "programId": "prog-mphil"
  },
  {
    "id": "case-08",
    "caseRef": "TT-GU-DEMO-008",
    "studentId": "stu-8",
    "studentName": "Hassan Demo (fictional)",
    "registrationNo": "GU-DEMO-2025-008",
    "supervisorId": "sup-8",
    "supervisorName": "Dr. H. Demo (fictional)",
    "title": "Solar Irradiance Forecasting for South Punjab Using Machine Learning",
    "researchArea": "Physics",
    "currentStageId": "stage-13",
    "status": "in_progress",
    "progressPercent": 43,
    "departmentId": "dept-math",
    "programId": "prog-phd"
  },
  {
    "id": "case-09",
    "caseRef": "TT-GU-DEMO-009",
    "studentId": "stu-9",
    "studentName": "Zainab Demo (fictional)",
    "registrationNo": "GU-DEMO-2024-009",
    "supervisorId": "sup-1",
    "supervisorName": "Dr. A. Demo (fictional)",
    "title": "Narrative Techniques in Contemporary Pakistani Fiction",
    "researchArea": "English",
    "currentStageId": "stage-15",
    "status": "in_progress",
    "progressPercent": 50,
    "departmentId": "dept-english",
    "programId": "prog-phd-eng"
  },
  {
    "id": "case-10",
    "caseRef": "TT-GU-DEMO-010",
    "studentId": "stu-10",
    "studentName": "Omar Demo (fictional)",
    "registrationNo": "GU-DEMO-2025-010",
    "supervisorId": "sup-2",
    "supervisorName": "Dr. B. Demo (fictional)",
    "title": "Numerical Solutions of Nonlinear Boundary Value Problems",
    "researchArea": "Mathematics",
    "currentStageId": "stage-17",
    "status": "in_progress",
    "progressPercent": 57,
    "departmentId": "dept-math",
    "programId": "prog-phd"
  },
  {
    "id": "case-11",
    "caseRef": "TT-GU-DEMO-011",
    "studentId": "stu-11",
    "studentName": "Hira Demo (fictional)",
    "registrationNo": "GU-DEMO-2024-011",
    "supervisorId": "sup-3",
    "supervisorName": "Dr. C. Demo (fictional)",
    "title": "Salt Tolerance Mechanisms in Cotton Cultivars of South Punjab",
    "researchArea": "Botany",
    "currentStageId": "stage-19",
    "status": "in_progress",
    "progressPercent": 64,
    "departmentId": "dept-bot",
    "programId": "prog-phd"
  },
  {
    "id": "case-12",
    "caseRef": "TT-GU-DEMO-012",
    "studentId": "stu-12",
    "studentName": "Danish Demo (fictional)",
    "registrationNo": "GU-DEMO-2025-012",
    "supervisorId": "sup-4",
    "supervisorName": "Dr. D. Demo (fictional)",
    "title": "Remittances and Rural Household Welfare in Muzaffargarh",
    "researchArea": "Economics",
    "currentStageId": "stage-20",
    "status": "in_progress",
    "progressPercent": 68,
    "departmentId": "dept-eco",
    "programId": "prog-mphil"
  },
  {
    "id": "case-13",
    "caseRef": "TT-GU-DEMO-013",
    "studentId": "stu-13",
    "studentName": "Noor Demo (fictional)",
    "registrationNo": "GU-DEMO-2024-013",
    "supervisorId": "sup-5",
    "supervisorName": "Dr. E. Demo (fictional)",
    "title": "Federated Learning for Privacy-Preserving Health Records",
    "researchArea": "Computer Science",
    "currentStageId": "stage-22",
    "status": "in_progress",
    "progressPercent": 75,
    "departmentId": "dept-cs",
    "programId": "prog-mphil"
  },
  {
    "id": "case-14",
    "caseRef": "TT-GU-DEMO-014",
    "studentId": "stu-14",
    "studentName": "Kiran Demo (fictional)",
    "registrationNo": "GU-DEMO-2025-014",
    "supervisorId": "sup-6",
    "supervisorName": "Dr. F. Demo (fictional)",
    "title": "Avian Diversity of the Indus Floodplain Wetlands",
    "researchArea": "Zoology",
    "currentStageId": "stage-24",
    "status": "in_progress",
    "progressPercent": 82,
    "departmentId": "dept-zoo",
    "programId": "prog-phd"
  },
  {
    "id": "case-15",
    "caseRef": "TT-GU-DEMO-015",
    "studentId": "stu-15",
    "studentName": "Ahmed Demo (fictional)",
    "registrationNo": "GU-DEMO-2024-015",
    "supervisorId": "sup-7",
    "supervisorName": "Dr. G. Demo (fictional)",
    "title": "Wastewater Treatment Using Biochar from Sugarcane Bagasse",
    "researchArea": "Chemistry",
    "currentStageId": "stage-27",
    "status": "in_progress",
    "progressPercent": 93,
    "departmentId": "dept-bot",
    "programId": "prog-ms"
  }
];
export const COMPLIANCE_RULES: ComplianceRule[] = [
  {
    "id": "rule-BASR-01",
    "code": "BASR-01",
    "description": "Abstract is contextualised",
    "effectiveFrom": "'2026-11-19'",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "'Director BASR",
    "sourceRef": "demo"
  },
  {
    "id": "rule-BASR-02",
    "code": "BASR-02",
    "description": "Keywords present",
    "effectiveFrom": "'2026-11-19'",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "'Director BASR",
    "sourceRef": "demo"
  },
  {
    "id": "rule-BASR-03",
    "code": "BASR-03",
    "description": "Supervisory committee on title page",
    "effectiveFrom": "'2026-11-19'",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "'Director BASR",
    "sourceRef": "demo"
  },
  {
    "id": "rule-BASR-04",
    "code": "BASR-04",
    "description": "Future tense in abstract & methods",
    "effectiveFrom": "'2026-11-19'",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "'Director BASR",
    "sourceRef": "demo"
  },
  {
    "id": "rule-BASR-05",
    "code": "BASR-05",
    "description": "Capitalised title; italic scientific names",
    "effectiveFrom": "'2026-11-19'",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "'Director BASR",
    "sourceRef": "demo"
  },
  {
    "id": "rule-BASR-06",
    "code": "BASR-06",
    "description": "Contemporary references",
    "effectiveFrom": "'2026-11-19'",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "'Director BASR",
    "sourceRef": "demo"
  },
  {
    "id": "rule-BASR-07",
    "code": "BASR-07",
    "description": "Standard abstract layout",
    "effectiveFrom": "'2026-11-19'",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "'Director BASR",
    "sourceRef": "demo"
  },
  {
    "id": "rule-BASR-08",
    "code": "BASR-08",
    "description": "Single References heading",
    "effectiveFrom": "'2026-11-19'",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "'Director BASR",
    "sourceRef": "demo"
  },
  {
    "id": "rule-BASR-09",
    "code": "BASR-09",
    "description": "Supervisor verifies citations",
    "effectiveFrom": "'2026-11-19'",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "'Director BASR",
    "sourceRef": "demo"
  },
  {
    "id": "rule-BASR-10",
    "code": "BASR-10",
    "description": "Departmental approval for 1.5-year exit pathway",
    "effectiveFrom": "'2026-11-19'",
    "version": 1,
    "isActive": true,
    "isApproved": true,
    "approvedBy": "'Director BASR",
    "sourceRef": "demo"
  }
];
export const SEED_NOTIFICATIONS: SeedNotification[] = [
  {
    "id": "notif-001",
    "userId": "user-stu1",
    "caseId": "case-01",
    "eventType": "synopsis_submitted",
    "channel": "in_app",
    "title": "Synopsis submitted",
    "body": "Demo notification: synopsis for TT-GU-DEMO-001 was submitted.",
    "status": "sent"
  },
  {
    "id": "notif-002",
    "userId": "user-sup1",
    "caseId": "case-01",
    "eventType": "supervisor_review_pending",
    "channel": "in_app",
    "title": "Supervisor review pending",
    "body": "Demo notification: a synopsis awaits your review.",
    "status": "sent"
  },
  {
    "id": "notif-003",
    "userId": "user-stu2",
    "caseId": "case-02",
    "eventType": "deadline_approaching",
    "channel": "in_app",
    "title": "Deadline approaching",
    "body": "Demo notification: stage deadline in 3 days.",
    "status": "sent"
  }
];

export const BASR_MEETING = { id: 'basr-mtg-001', meetingRef: 'BASR-DEMO-2026-01', meetingDate: '2026-11-19', venue: 'BASR Office, Ghazi University (demo)', chairperson: 'Director BASR (demo)', status: 'held' };
export const POLICY_DOC = { title: 'BASR General Instructions', refNo: 'GU-BASR/109/26', issuedDate: '2026-11-19', version: 1, approvedBy: 'Director BASR (demo)' };

// Second (fictional) tenant cases — prove tenant isolation. Not in the SQL seed;
// clearly labelled fictional, owned by demo-tenant-002 only.
export const SECOND_TENANT_CASES: ResearchCase[] = [
  { id: 'case-du-01', caseRef: 'TT-DU-DEMO-001', studentId: 'stu-du-1', studentName: 'Amina Demo (fictional)', registrationNo: 'DU-DEMO-2025-001', supervisorId: 'sup-du-1', supervisorName: 'Dr. North Demo (fictional)', title: 'Groundwater Quality Mapping in the North Campus District (Demo)', researchArea: 'Environmental Science', currentStageId: 'stage-05', status: 'in_progress', progressPercent: 14, departmentId: 'dept-du-env', programId: 'prog-mphil' },
  { id: 'case-du-02', caseRef: 'TT-DU-DEMO-002', studentId: 'stu-du-2', studentName: 'Bilal Demo North (fictional)', registrationNo: 'DU-DEMO-2025-002', supervisorId: 'sup-du-1', supervisorName: 'Dr. North Demo (fictional)', title: 'Small-Business Credit Scoring with Tabular Models (Demo)', researchArea: 'Computer Science', currentStageId: 'stage-13', status: 'in_progress', progressPercent: 43, departmentId: 'dept-du-cs', programId: 'prog-ms' },
  { id: 'case-du-03', caseRef: 'TT-DU-DEMO-003', studentId: 'stu-du-3', studentName: 'Hina Demo North (fictional)', registrationNo: 'DU-DEMO-2024-003', supervisorId: 'sup-du-2', supervisorName: 'Dr. South Demo (fictional)', title: 'Bilingual Reading Habits in Primary Schools (Demo)', researchArea: 'English', currentStageId: 'stage-20', status: 'in_progress', progressPercent: 68, departmentId: 'dept-du-eng', programId: 'prog-phd' },
];

// Examiner assignments (demo): 2 assignments.
export const EXAMINER_ASSIGNMENTS = [
  { id: 'exam-assign-01', caseId: 'case-11', examinerName: 'External Examiner Demo A (fictional)', examinerEmail: 'exam-a-demo@gu-thesistrack.test', status: 'assigned' },
  { id: 'exam-assign-02', caseId: 'case-12', examinerName: 'External Examiner Demo B (fictional)', examinerEmail: 'exam-b-demo@gu-thesistrack.test', status: 'assigned' },
];

export const DEMO_ACCOUNTS: { username: string; role: RoleId; roleLabel: string; name: string; email: string; studentId?: string; supervisorId?: string }[] = [
  { username: 'superadmin', role: 'super_admin', roleLabel: 'Super Admin', name: 'Demo Super Admin', email: 'superadmin-demo@gu-thesistrack.test' },
  { username: 'admin', role: 'university_admin', roleLabel: 'University Admin', name: 'Demo University Admin', email: 'admin-demo@gu-thesistrack.test' },
  { username: 'basr', role: 'basr_director', roleLabel: 'BASR Director', name: 'Demo BASR Director', email: 'basr-demo@gu-thesistrack.test' },
  { username: 'oric', role: 'oric_admin', roleLabel: 'ORIC Admin', name: 'Demo ORIC Admin', email: 'oric-demo@gu-thesistrack.test' },
  { username: 'dean', role: 'dean', roleLabel: 'Dean', name: 'Demo Dean (Sciences)', email: 'dean-demo@gu-thesistrack.test' },
  { username: 'hod', role: 'hod', roleLabel: 'Head of Department', name: 'Demo HoD (Mathematics)', email: 'hod-demo@gu-thesistrack.test' },
  { username: 'coord', role: 'coordinator', roleLabel: 'Research Coordinator', name: 'Demo Research Coordinator', email: 'coord-demo@gu-thesistrack.test' },
  { username: 'sup1', role: 'supervisor', roleLabel: 'Supervisor', name: 'Dr. A. Demo (fictional)', email: 'sup1-demo@gu-thesistrack.test', supervisorId: 'sup-1' },
  { username: 'sup2', role: 'supervisor', roleLabel: 'Supervisor', name: 'Dr. B. Demo (fictional)', email: 'sup2-demo@gu-thesistrack.test', supervisorId: 'sup-2' },
  { username: 'sup3', role: 'supervisor', roleLabel: 'Supervisor', name: 'Dr. C. Demo (fictional)', email: 'sup3-demo@gu-thesistrack.test', supervisorId: 'sup-3' },
  { username: 'sup4', role: 'supervisor', roleLabel: 'Supervisor', name: 'Dr. D. Demo (fictional)', email: 'sup4-demo@gu-thesistrack.test', supervisorId: 'sup-4' },
  { username: 'sup5', role: 'supervisor', roleLabel: 'Supervisor', name: 'Dr. E. Demo (fictional)', email: 'sup5-demo@gu-thesistrack.test', supervisorId: 'sup-5' },
  { username: 'sup6', role: 'supervisor', roleLabel: 'Supervisor', name: 'Dr. F. Demo (fictional)', email: 'sup6-demo@gu-thesistrack.test', supervisorId: 'sup-6' },
  { username: 'sup7', role: 'supervisor', roleLabel: 'Supervisor', name: 'Dr. G. Demo (fictional)', email: 'sup7-demo@gu-thesistrack.test', supervisorId: 'sup-7' },
  { username: 'sup8', role: 'supervisor', roleLabel: 'Supervisor', name: 'Dr. H. Demo (fictional)', email: 'sup8-demo@gu-thesistrack.test', supervisorId: 'sup-8' },
  { username: 'cosup', role: 'co_supervisor', roleLabel: 'Co-Supervisor', name: 'Demo Co-Supervisor', email: 'cosup-demo@gu-thesistrack.test' },
  { username: 'examiner', role: 'external_examiner', roleLabel: 'External Examiner', name: 'External Examiner Demo A (fictional)', email: 'exam-a-demo@gu-thesistrack.test' },
  { username: 'coe', role: 'coe_staff', roleLabel: 'CoE Staff', name: 'Demo CoE Staff', email: 'coe-demo@gu-thesistrack.test' },
  { username: 'stu1', role: 'student', roleLabel: 'Student', name: 'Sara Demo (fictional)', email: 'stu1-demo@gu-thesistrack.test', studentId: 'stu-1' },
  { username: 'stu2', role: 'student', roleLabel: 'Student', name: 'Ali Demo (fictional)', email: 'stu2-demo@gu-thesistrack.test', studentId: 'stu-2' },
  { username: 'stu3', role: 'student', roleLabel: 'Student', name: 'Fatima Demo (fictional)', email: 'stu3-demo@gu-thesistrack.test', studentId: 'stu-3' },
  { username: 'stu4', role: 'student', roleLabel: 'Student', name: 'Usman Demo (fictional)', email: 'stu4-demo@gu-thesistrack.test', studentId: 'stu-4' },
  { username: 'stu5', role: 'student', roleLabel: 'Student', name: 'Maryam Demo (fictional)', email: 'stu5-demo@gu-thesistrack.test', studentId: 'stu-5' },
  { username: 'stu6', role: 'student', roleLabel: 'Student', name: 'Bilal Demo (fictional)', email: 'stu6-demo@gu-thesistrack.test', studentId: 'stu-6' },
  { username: 'stu7', role: 'student', roleLabel: 'Student', name: 'Ayesha Demo (fictional)', email: 'stu7-demo@gu-thesistrack.test', studentId: 'stu-7' },
  { username: 'stu8', role: 'student', roleLabel: 'Student', name: 'Hassan Demo (fictional)', email: 'stu8-demo@gu-thesistrack.test', studentId: 'stu-8' },
  { username: 'stu9', role: 'student', roleLabel: 'Student', name: 'Zainab Demo (fictional)', email: 'stu9-demo@gu-thesistrack.test', studentId: 'stu-9' },
  { username: 'stu10', role: 'student', roleLabel: 'Student', name: 'Omar Demo (fictional)', email: 'stu10-demo@gu-thesistrack.test', studentId: 'stu-10' },
  { username: 'stu11', role: 'student', roleLabel: 'Student', name: 'Hira Demo (fictional)', email: 'stu11-demo@gu-thesistrack.test', studentId: 'stu-11' },
  { username: 'stu12', role: 'student', roleLabel: 'Student', name: 'Danish Demo (fictional)', email: 'stu12-demo@gu-thesistrack.test', studentId: 'stu-12' },
  { username: 'stu13', role: 'student', roleLabel: 'Student', name: 'Noor Demo (fictional)', email: 'stu13-demo@gu-thesistrack.test', studentId: 'stu-13' },
  { username: 'stu14', role: 'student', roleLabel: 'Student', name: 'Kiran Demo (fictional)', email: 'stu14-demo@gu-thesistrack.test', studentId: 'stu-14' },
  { username: 'stu15', role: 'student', roleLabel: 'Student', name: 'Ahmed Demo (fictional)', email: 'stu15-demo@gu-thesistrack.test', studentId: 'stu-15' },
  { username: 'stu16', role: 'student', roleLabel: 'Student', name: 'Mahnoor Demo (fictional)', email: 'stu16-demo@gu-thesistrack.test', studentId: 'stu-16' },
  { username: 'stu17', role: 'student', roleLabel: 'Student', name: 'Saad Demo (fictional)', email: 'stu17-demo@gu-thesistrack.test', studentId: 'stu-17' },
  { username: 'stu18', role: 'student', roleLabel: 'Student', name: 'Laiba Demo (fictional)', email: 'stu18-demo@gu-thesistrack.test', studentId: 'stu-18' },
  { username: 'stu19', role: 'student', roleLabel: 'Student', name: 'Hamza Demo (fictional)', email: 'stu19-demo@gu-thesistrack.test', studentId: 'stu-19' },
  { username: 'stu20', role: 'student', roleLabel: 'Student', name: 'Iqra Demo (fictional)', email: 'stu20-demo@gu-thesistrack.test', studentId: 'stu-20' },
  { username: 'stu21', role: 'student', roleLabel: 'Student', name: 'Taha Demo (fictional)', email: 'stu21-demo@gu-thesistrack.test', studentId: 'stu-21' },
  { username: 'stu22', role: 'student', roleLabel: 'Student', name: 'Amna Demo (fictional)', email: 'stu22-demo@gu-thesistrack.test', studentId: 'stu-22' },
  { username: 'stu23', role: 'student', roleLabel: 'Student', name: 'Farhan Demo (fictional)', email: 'stu23-demo@gu-thesistrack.test', studentId: 'stu-23' },
  { username: 'stu24', role: 'student', roleLabel: 'Student', name: 'Sana Demo (fictional)', email: 'stu24-demo@gu-thesistrack.test', studentId: 'stu-24' },
  { username: 'stu25', role: 'student', roleLabel: 'Student', name: 'Yasir Demo (fictional)', email: 'stu25-demo@gu-thesistrack.test', studentId: 'stu-25' },
];
