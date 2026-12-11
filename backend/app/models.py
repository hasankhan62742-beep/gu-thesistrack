"""SQLAlchemy models — normalized PostgreSQL schema (see db/schema.sql).

Every tenant-scoped table carries tenant_id. Soft deletion via
deleted_at where a record must be retained for audit. No business data
is stored in a generic JSON column: JSONB is used only for genuinely
schemaless metadata (rule parameters, notification payloads).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, Date, DateTime, Enum, ForeignKey, Integer, Numeric,
    String, Text, UniqueConstraint, Index, func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from .database import Base


def _uuid():
    return str(uuid.uuid4())


def _now():
    return datetime.now(timezone.utc)


class _TenantMixin:
    tenant_id = Column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=_now, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_now, server_default=func.now(), onupdate=_now, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)


class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(String(36), primary_key=True, default=_uuid)
    slug = Column(String(100), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    short_name = Column(String(50))
    country = Column(String(100), default="Pakistan")
    domain = Column(String(255))
    primary_color = Column(String(7), default="#0C4A42")
    secondary_color = Column(String(7), default="#B8860B")
    logo_url = Column(String(500))
    contact_email = Column(String(255))
    contact_phone = Column(String(50))
    subscription_plan = Column(String(50), default="pilot")
    subscription_status = Column(String(30), default="active")
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=_now, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_now, server_default=func.now(), onupdate=_now, nullable=False)


class UniversityProfile(Base, _TenantMixin):
    __tablename__ = "university_profiles"
    id = Column(String(36), primary_key=True, default=_uuid)
    established_year = Column(Integer)
    address = Column(Text)
    city = Column(String(100))
    province = Column(String(100))
    website = Column(String(255))
    vice_chancellor = Column(String(255))
    registrar = Column(String(255))
    director_basr = Column(String(255))
    controller_examinations = Column(String(255))


class Role(Base):
    __tablename__ = "roles"
    id = Column(String(36), primary_key=True, default=_uuid)
    name = Column(String(100), unique=True, nullable=False)  # e.g. supervisor
    label = Column(String(255), nullable=False)
    description = Column(Text)
    is_system = Column(Boolean, default=True)


class Permission(Base):
    __tablename__ = "permissions"
    id = Column(String(36), primary_key=True, default=_uuid)
    code = Column(String(100), unique=True, nullable=False)  # cases:read
    resource = Column(String(100), nullable=False)
    action = Column(String(100), nullable=False)
    description = Column(Text)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role_id = Column(String(36), ForeignKey("roles.id"), primary_key=True)
    permission_id = Column(String(36), ForeignKey("permissions.id"), primary_key=True)


class User(Base, _TenantMixin):
    __tablename__ = "users"
    id = Column(String(36), primary_key=True, default=_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)  # bcrypt only, never plaintext
    full_name = Column(String(255), nullable=False)
    phone = Column(String(50))
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    last_login_at = Column(DateTime(timezone=True))
    roles = relationship("UserRole", back_populates="user", cascade="all, delete-orphan")


class UserRole(Base):
    __tablename__ = "user_roles"
    user_id = Column(String(36), ForeignKey("users.id"), primary_key=True)
    role_id = Column(String(36), ForeignKey("roles.id"), primary_key=True)
    tenant_id = Column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    granted_by = Column(String(36), ForeignKey("users.id"))
    granted_at = Column(DateTime(timezone=True), default=_now, server_default=func.now(), nullable=False)
    user = relationship("User", back_populates="roles")


class UserProfile(Base, _TenantMixin):
    __tablename__ = "user_profiles"
    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), unique=True, nullable=False)
    designation = Column(String(255))
    cnic_last4 = Column(String(4))  # never store full CNIC
    office = Column(String(255))
    bio = Column(Text)


class Faculty(Base, _TenantMixin):
    __tablename__ = "faculties"
    id = Column(String(36), primary_key=True, default=_uuid)
    name = Column(String(255), nullable=False)
    code = Column(String(20), nullable=False)
    dean_user_id = Column(String(36), ForeignKey("users.id"))
    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_faculty_tenant_code"),)


class Department(Base, _TenantMixin):
    __tablename__ = "departments"
    id = Column(String(36), primary_key=True, default=_uuid)
    faculty_id = Column(String(36), ForeignKey("faculties.id"), nullable=False)
    name = Column(String(255), nullable=False)
    code = Column(String(20), nullable=False)
    hod_user_id = Column(String(36), ForeignKey("users.id"))
    coordinator_user_id = Column(String(36), ForeignKey("users.id"))
    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_dept_tenant_code"),)


class Program(Base, _TenantMixin):
    __tablename__ = "programs"
    id = Column(String(36), primary_key=True, default=_uuid)
    department_id = Column(String(36), ForeignKey("departments.id"), nullable=False)
    name = Column(String(100), nullable=False)  # MS / MPhil / PhD
    degree_level = Column(String(20), nullable=False)  # MS, MPhil, PhD
    duration_years = Column(Numeric(3, 1))
    thesis_required = Column(Boolean, default=True)


class AcademicSession(Base, _TenantMixin):
    __tablename__ = "academic_sessions"
    id = Column(String(36), primary_key=True, default=_uuid)
    program_id = Column(String(36), ForeignKey("programs.id"), nullable=False)
    label = Column(String(100), nullable=False)  # e.g. Fall 2024
    start_date = Column(Date)
    end_date = Column(Date)
    academic_year = Column(String(20))


class ResearchStudent(Base, _TenantMixin):
    __tablename__ = "research_students"
    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), unique=True, nullable=False)
    registration_no = Column(String(50), nullable=False)
    program_id = Column(String(36), ForeignKey("programs.id"), nullable=False)
    session_id = Column(String(36), ForeignKey("academic_sessions.id"))
    department_id = Column(String(36), ForeignKey("departments.id"), nullable=False)
    enrollment_date = Column(Date)
    status = Column(String(30), default="active")  # active, on_leave, completed, withdrawn
    __table_args__ = (UniqueConstraint("tenant_id", "registration_no",
                                       name="uq_student_tenant_reg"),)


class Supervisor(Base, _TenantMixin):
    __tablename__ = "supervisors"
    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), unique=True, nullable=False)
    department_id = Column(String(36), ForeignKey("departments.id"), nullable=False)
    designation = Column(String(100))
    max_students = Column(Integer, default=8)
    is_hec_approved = Column(Boolean, default=False)


class CoSupervisor(Base, _TenantMixin):
    __tablename__ = "co_supervisors"
    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    department_id = Column(String(36), ForeignKey("departments.id"), nullable=False)
    designation = Column(String(100))


class ResearchCase(Base, _TenantMixin):
    __tablename__ = "research_cases"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_ref = Column(String(50), nullable=False)  # TT-GU-2026-0001
    student_id = Column(String(36), ForeignKey("research_students.id"), nullable=False, index=True)
    supervisor_id = Column(String(36), ForeignKey("supervisors.id"))
    co_supervisor_id = Column(String(36), ForeignKey("co_supervisors.id"))
    title = Column(Text, nullable=False)
    title_urdu = Column(Text)
    research_area = Column(String(255))
    current_stage_id = Column(String(36), ForeignKey("workflow_stages.id"))
    current_status = Column(String(30), default="not_started")
    progress_percent = Column(Integer, default=0)
    basr_ref = Column(String(100))  # e.g. GU-BASR/109/26 style ref, when issued
    is_demo = Column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("tenant_id", "case_ref", name="uq_case_tenant_ref"),
                      Index("ix_case_student_status", "student_id", "current_status"))


class ResearchTopic(Base, _TenantMixin):
    __tablename__ = "research_topics"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False)
    title = Column(Text, nullable=False)
    version = Column(Integer, default=1)
    submitted_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    status = Column(String(30), default="submitted")


class ResearchWorkflow(Base, _TenantMixin):
    __tablename__ = "research_workflows"
    id = Column(String(36), primary_key=True, default=_uuid)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    is_default = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    version = Column(Integer, default=1)


class WorkflowStage(Base, _TenantMixin):
    __tablename__ = "workflow_stages"
    id = Column(String(36), primary_key=True, default=_uuid)
    workflow_id = Column(String(36), ForeignKey("research_workflows.id"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    order_index = Column(Integer, nullable=False)
    sla_days = Column(Integer, nullable=False)
    owner_role = Column(String(100), nullable=False)
    escalation_role = Column(String(100))
    required_documents = Column(Text)  # comma-separated category keys
    is_mandatory_approval = Column(Boolean, default=True)


class WorkflowInstance(Base, _TenantMixin):
    __tablename__ = "workflow_instances"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    workflow_id = Column(String(36), ForeignKey("research_workflows.id"), nullable=False)
    current_stage_id = Column(String(36), ForeignKey("workflow_stages.id"))
    status = Column(String(30), default="in_progress")
    started_at = Column(DateTime(timezone=True), default=_now)
    completed_at = Column(DateTime(timezone=True))


class WorkflowAction(Base, _TenantMixin):
    __tablename__ = "workflow_actions"
    id = Column(String(36), primary_key=True, default=_uuid)
    instance_id = Column(String(36), ForeignKey("workflow_instances.id"), nullable=False, index=True)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False)
    from_stage_id = Column(String(36), ForeignKey("workflow_stages.id"))
    to_stage_id = Column(String(36), ForeignKey("workflow_stages.id"))
    action = Column(String(50), nullable=False)  # advance, return, reject, hold, resume
    actor_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    comment = Column(Text)
    acted_at = Column(DateTime(timezone=True), default=_now, nullable=False)


class StageApproval(Base, _TenantMixin):
    __tablename__ = "stage_approvals"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    stage_id = Column(String(36), ForeignKey("workflow_stages.id"), nullable=False)
    approver_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    decision = Column(String(30), nullable=False)  # approved, revision_required, rejected, deferred
    remarks = Column(Text)
    decided_at = Column(DateTime(timezone=True), default=_now, nullable=False)


class SynopsisSubmission(Base, _TenantMixin):
    __tablename__ = "synopsis_submissions"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    document_id = Column(String(36), ForeignKey("thesis_documents.id"))
    version = Column(Integer, default=1)
    status = Column(String(30), default="submitted")
    submitted_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    reviewed_by = Column(String(36), ForeignKey("users.id"))
    review_comment = Column(Text)


class ThesisSubmission(Base, _TenantMixin):
    __tablename__ = "thesis_submissions"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    document_id = Column(String(36), ForeignKey("thesis_documents.id"))
    version = Column(Integer, default=1)
    submission_type = Column(String(30), default="draft")  # draft, final, corrected
    status = Column(String(30), default="submitted")
    receipt_hash = Column(String(128))  # sha256 of submitted file, tamper-proof receipt
    submitted_at = Column(DateTime(timezone=True), default=_now, nullable=False)


class ThesisDocument(Base, _TenantMixin):
    __tablename__ = "thesis_documents"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    category = Column(String(50), nullable=False)  # synopsis, thesis, declaration, annexure, minutes, similarity_report
    file_name = Column(String(500), nullable=False)
    mime_type = Column(String(100), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    storage_key = Column(String(500), nullable=False)  # private bucket key, never a public URL
    storage_bucket = Column(String(100), default="private-theses")
    status = Column(String(30), default="uploaded")
    uploaded_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=_now, nullable=False)


class DocumentVersion(Base, _TenantMixin):
    __tablename__ = "document_versions"
    id = Column(String(36), primary_key=True, default=_uuid)
    document_id = Column(String(36), ForeignKey("thesis_documents.id"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    storage_key = Column(String(500), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    receipt_hash = Column(String(128))
    uploaded_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    change_note = Column(Text)


class ResearchMilestone(Base, _TenantMixin):
    __tablename__ = "research_milestones"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    category = Column(String(50), nullable=False)  # literature_review, methodology, data_collection, analysis, writing, publication
    title = Column(String(255), nullable=False)
    due_date = Column(Date)
    completed_date = Column(Date)
    status = Column(String(30), default="not_started")
    progress_percent = Column(Integer, default=0)


class ProgressReport(Base, _TenantMixin):
    __tablename__ = "progress_reports"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    period_label = Column(String(100), nullable=False)
    submitted_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    content = Column(Text, nullable=False)
    supervisor_feedback = Column(Text)
    status = Column(String(30), default="submitted")
    submitted_at = Column(DateTime(timezone=True), default=_now, nullable=False)


class SupervisionMeeting(Base, _TenantMixin):
    __tablename__ = "supervision_meetings"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    supervisor_id = Column(String(36), ForeignKey("supervisors.id"), nullable=False)
    meeting_date = Column(DateTime(timezone=True), nullable=False)
    mode = Column(String(30), default="in_person")
    notes = Column(Text)
    next_action = Column(Text)


class BasrMeeting(Base, _TenantMixin):
    __tablename__ = "basr_meetings"
    id = Column(String(36), primary_key=True, default=_uuid)
    meeting_ref = Column(String(100), nullable=False)
    meeting_date = Column(Date, nullable=False)
    venue = Column(String(255))
    chairperson = Column(String(255))
    status = Column(String(30), default="scheduled")  # scheduled, held, cancelled
    minutes_document_id = Column(String(36), ForeignKey("thesis_documents.id"))
    __table_args__ = (UniqueConstraint("tenant_id", "meeting_ref", name="uq_basr_tenant_ref"),)


class BasrAgendaItem(Base, _TenantMixin):
    __tablename__ = "basr_agenda_items"
    id = Column(String(36), primary_key=True, default=_uuid)
    meeting_id = Column(String(36), ForeignKey("basr_meetings.id"), nullable=False, index=True)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False)
    agenda_no = Column(Integer, nullable=False)
    item_type = Column(String(50), nullable=False)  # synopsis, title_approval, examiner_nomination, other
    status = Column(String(30), default="pending")


class BasrDecision(Base, _TenantMixin):
    __tablename__ = "basr_decisions"
    id = Column(String(36), primary_key=True, default=_uuid)
    agenda_item_id = Column(String(36), ForeignKey("basr_agenda_items.id"), nullable=False)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    meeting_id = Column(String(36), ForeignKey("basr_meetings.id"), nullable=False)
    decision_type = Column(String(40), nullable=False)  # approved, approved_with_conditions, revision_required, deferred, rejected
    decision_date = Column(Date, nullable=False)
    approval_ref = Column(String(100))
    decision_maker = Column(String(255), nullable=False)
    remarks = Column(Text)


class PolicyDocument(Base, _TenantMixin):
    __tablename__ = "policy_documents"
    id = Column(String(36), primary_key=True, default=_uuid)
    title = Column(String(255), nullable=False)
    ref_no = Column(String(100))  # e.g. GU-BASR/109/26
    issued_date = Column(Date)
    document_id = Column(String(36), ForeignKey("thesis_documents.id"))
    is_approved = Column(Boolean, default=False)
    approved_by = Column(String(255))
    version = Column(Integer, default=1)


class ComplianceRule(Base, _TenantMixin):
    __tablename__ = "compliance_rules"
    id = Column(String(36), primary_key=True, default=_uuid)
    rule_code = Column(String(20), nullable=False)  # BASR-01
    description = Column(Text, nullable=False)
    program_id = Column(String(36), ForeignKey("programs.id"))
    effective_from = Column(Date)
    version = Column(Integer, default=1)
    is_active = Column(Boolean, default=True)
    is_approved = Column(Boolean, default=False)
    approved_by = Column(String(255))
    source_ref = Column(String(100))  # GU-BASR/109/26
    parameters = Column(Text)  # JSON text of rule parameters (small, schemaless config)


class ComplianceCheck(Base, _TenantMixin):
    __tablename__ = "compliance_checks"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    document_id = Column(String(36), ForeignKey("thesis_documents.id"))
    rule_id = Column(String(36), ForeignKey("compliance_rules.id"), nullable=False)
    rule_version = Column(Integer, nullable=False)
    result = Column(String(20), nullable=False)  # pass, warning, fail, not_applicable, not_configured
    evidence = Column(Text)
    explanation = Column(Text)
    recommendation = Column(Text)
    checked_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    checked_by = Column(String(36), ForeignKey("users.id"))
    human_verified = Column(Boolean, default=False)
    human_verifier_id = Column(String(36), ForeignKey("users.id"))


class CitationRecord(Base, _TenantMixin):
    __tablename__ = "citation_records"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    raw_text = Column(Text, nullable=False)
    authors = Column(String(500))
    year = Column(Integer)
    title = Column(Text)
    journal = Column(String(500))
    doi = Column(String(255))
    doi_verified = Column(Boolean)
    doi_verified_at = Column(DateTime(timezone=True))
    doi_source = Column(String(100))
    is_duplicate = Column(Boolean, default=False)
    missing_fields = Column(Text)  # comma-separated


class IntegrityReport(Base, _TenantMixin):
    __tablename__ = "integrity_reports"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    document_id = Column(String(36), ForeignKey("thesis_documents.id"))
    provider = Column(String(100))  # e.g. Turnitin — only when an institutional integration exists
    similarity_percent = Column(Numeric(5, 2))
    report_date = Column(Date)
    report_document_id = Column(String(36), ForeignKey("thesis_documents.id"))
    reviewing_officer_id = Column(String(36), ForeignKey("users.id"))
    review_decision = Column(String(50))  # pending, reviewed_no_action, referred
    notes = Column(Text)


class ExaminerNomination(Base, _TenantMixin):
    __tablename__ = "examiner_nominations"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    examiner_name = Column(String(255), nullable=False)
    examiner_email = Column(String(255))
    institution = Column(String(255))
    expertise = Column(Text)
    nominated_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    status = Column(String(30), default="nominated")  # nominated, approved, rejected


class ExaminerAssignment(Base, _TenantMixin):
    __tablename__ = "examiner_assignments"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    nomination_id = Column(String(36), ForeignKey("examiner_nominations.id"))
    examiner_user_id = Column(String(36), ForeignKey("users.id"))
    examiner_name = Column(String(255), nullable=False)
    examiner_type = Column(String(30), default="external")  # external, internal
    assigned_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    dispatch_date = Column(Date)
    evaluation_due_date = Column(Date)
    status = Column(String(30), default="assigned")


class EvaluationReport(Base, _TenantMixin):
    __tablename__ = "evaluation_reports"
    id = Column(String(36), primary_key=True, default=_uuid)
    assignment_id = Column(String(36), ForeignKey("examiner_assignments.id"), nullable=False, index=True)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False)
    document_id = Column(String(36), ForeignKey("thesis_documents.id"))
    recommendation = Column(String(50))  # accept, minor_corrections, major_corrections, reject, resubmit
    submitted_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    comments = Column(Text)


class VivaSchedule(Base, _TenantMixin):
    __tablename__ = "viva_schedules"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    venue = Column(String(255))
    mode = Column(String(30), default="in_person")
    committee = Column(Text)  # JSON text: list of {name, role}
    status = Column(String(30), default="scheduled")


class VivaResult(Base, _TenantMixin):
    __tablename__ = "viva_results"
    id = Column(String(36), primary_key=True, default=_uuid)
    viva_id = Column(String(36), ForeignKey("viva_schedules.id"), nullable=False)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    outcome = Column(String(50), nullable=False)  # pass, pass_with_corrections, major_corrections, fail, deferred
    corrections_required = Column(Text)
    decided_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    recorded_by = Column(String(36), ForeignKey("users.id"), nullable=False)


class CorrectionRecord(Base, _TenantMixin):
    __tablename__ = "correction_records"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), nullable=False, index=True)
    viva_result_id = Column(String(36), ForeignKey("viva_results.id"))
    description = Column(Text, nullable=False)
    status = Column(String(30), default="pending")  # pending, submitted, verified, waived
    due_date = Column(Date)
    submitted_at = Column(DateTime(timezone=True))
    verified_by = Column(String(36), ForeignKey("users.id"))


class DegreeProcessing(Base, _TenantMixin):
    __tablename__ = "degree_processing"
    id = Column(String(36), primary_key=True, default=_uuid)
    case_id = Column(String(36), ForeignKey("research_cases.id"), unique=True, nullable=False)
    status = Column(String(30), default="not_started")  # not_started, in_progress, issued
    final_thesis_document_id = Column(String(36), ForeignKey("thesis_documents.id"))
    repository_submitted = Column(Boolean, default=False)
    degree_no = Column(String(100))
    issued_date = Column(Date)


class Notification(Base, _TenantMixin):
    __tablename__ = "notifications"
    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    case_id = Column(String(36), ForeignKey("research_cases.id"))
    event_type = Column(String(100), nullable=False)
    channel = Column(String(30), nullable=False)  # in_app, email, whatsapp, sms
    title = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    status = Column(String(30), default="queued")  # queued, sent, delivered, failed, simulated
    external_id = Column(String(255))
    sent_at = Column(DateTime(timezone=True))
    read_at = Column(DateTime(timezone=True))


class NotificationPreference(Base, _TenantMixin):
    __tablename__ = "notification_preferences"
    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), unique=True, nullable=False)
    in_app_enabled = Column(Boolean, default=True)
    email_enabled = Column(Boolean, default=True)
    whatsapp_enabled = Column(Boolean, default=False)
    whatsapp_consent = Column(Boolean, default=False)
    whatsapp_phone = Column(String(50))  # only used when consent is True and number verified


class SupportTicket(Base, _TenantMixin):
    __tablename__ = "support_tickets"
    id = Column(String(36), primary_key=True, default=_uuid)
    ticket_ref = Column(String(50), nullable=False)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    case_id = Column(String(36), ForeignKey("research_cases.id"))
    subject = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    status = Column(String(30), default="open")
    priority = Column(String(20), default="normal")
    assigned_to = Column(String(36), ForeignKey("users.id"))
    __table_args__ = (UniqueConstraint("tenant_id", "ticket_ref", name="uq_ticket_tenant_ref"),)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(String(36), primary_key=True, default=_uuid)
    tenant_id = Column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    actor_id = Column(String(36), ForeignKey("users.id"))
    actor_email = Column(String(255))
    action = Column(String(100), nullable=False)
    resource_type = Column(String(100), nullable=False)
    resource_id = Column(String(36))
    details = Column(Text)
    ip_address = Column(String(45))
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False, index=True)


class SystemSetting(Base, _TenantMixin):
    __tablename__ = "system_settings"
    id = Column(String(36), primary_key=True, default=_uuid)
    key = Column(String(100), nullable=False)
    value = Column(Text)
    __table_args__ = (UniqueConstraint("tenant_id", "key", name="uq_setting_tenant_key"),)


class IntegrationSetting(Base, _TenantMixin):
    __tablename__ = "integration_settings"
    id = Column(String(36), primary_key=True, default=_uuid)
    provider = Column(String(50), nullable=False)  # whatsapp, email, turnitin, doi_crossref
    is_configured = Column(Boolean, default=False)
    is_enabled = Column(Boolean, default=False)
    config = Column(Text)  # JSON text; secrets must live in env/Secret Manager, NOT here
    last_tested_at = Column(DateTime(timezone=True))
    last_test_status = Column(String(30))
    __table_args__ = (UniqueConstraint("tenant_id", "provider", name="uq_integration_tenant_provider"),)
