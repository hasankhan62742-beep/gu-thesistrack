// GU ThesisTrack — DEMO seed data (fictional). Loaded ONLY in explicit
// demo mode (NEXT_PUBLIC_DEMO_MODE=1 with no live backend) via dynamic
// import, so it stays out of the production bundle. Production
// configuration lives in lib/catalog.ts.
import type { RoleId, Tenant, Student, Supervisor, ResearchCase, SeedNotification } from "./catalog";
export * from "./catalog";

export const TENANTS: Tenant[] = [
  { id: 'gu-tenant-001', name: 'Ghazi University', shortName: 'GU' },
  { id: 'demo-tenant-002', name: 'Demo University — North Campus (fictional)', shortName: 'DU-NC' },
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
