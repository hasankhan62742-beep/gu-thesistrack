"""Pydantic v2 request/response schemas (API v1)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from .passwords import validate_password_strength

# --- auth ------------------------------------------------------------------
class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    # Second factor, when the account has MFA enabled (see app/mfa.py).
    totp_code: str | None = None
    recovery_code: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: str
    roles: list[str]
    # Opaque refresh token (single-use, rotated on use). Empty on the
    # MFA-challenge path, which never issues tokens.
    refresh_token: str = ""
    # True when the user holds an MFA-required role but has not enrolled
    # yet: login still succeeds, the UI should prompt enrolment.
    mfa_setup_required: bool = False


class RegisterRequest(BaseModel):
    """Self-signup (student role only). Email is normalised to lowercase;
    the password must satisfy the strong-password policy."""
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    password: str

    @field_validator("full_name")
    @classmethod
    def _trim_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Full name is required.")
        return v

    @field_validator("email")
    @classmethod
    def _lower_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("password")
    @classmethod
    def _strong_password(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)

    @field_validator("email")
    @classmethod
    def _lower_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("code")
    @classmethod
    def _digits_only(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit():
            raise ValueError("Verification code must be 6 digits.")
        return v


class ResendVerificationRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def _lower_email(cls, v: str) -> str:
        return v.strip().lower()


class MessageResponse(BaseModel):
    message: str
    email: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def _lower_email(cls, v: str) -> str:
        return v.strip().lower()


class ResetPasswordRequest(BaseModel):
    """Password reset by emailed 6-digit code. The new password must
    satisfy the same strong-password policy as signup/change-password."""
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)
    new_password: str

    @field_validator("email")
    @classmethod
    def _lower_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("code")
    @classmethod
    def _digits_only(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit():
            raise ValueError("Reset code must be 6 digits.")
        return v

    @field_validator("new_password")
    @classmethod
    def _strong_new_password(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    # Revokes this refresh token; omit to revoke ALL of the caller's tokens.
    refresh_token: str | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _strong_new_password(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class MfaVerifyRequest(BaseModel):
    """Complete a login that was challenged for MFA."""
    mfa_token: str
    totp_code: str | None = None
    recovery_code: str | None = None


class MfaSetupRequest(BaseModel):
    password: str
    totp_code: str | None = None


class MfaVerifySetupRequest(BaseModel):
    totp_code: str


class MfaDisableRequest(BaseModel):
    password: str
    totp_code: str


class MfaSetupResponse(BaseModel):
    """Returned ONCE at setup: the secret + recovery codes are never
    returned again — the user must save them now."""
    otpauth_url: str
    secret: str
    recovery_codes: list[str]


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=72)
    full_name: str
    tenant_id: str
    roles: list[str] = ["student"]
    phone: str | None = None

    @field_validator("password")
    @classmethod
    def _strong_password(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class ProfileOut(BaseModel):
    """Self-built profile fields; all null until the user fills them in."""
    faculty_id: str | None = None
    faculty_name: str | None = None
    department_id: str | None = None
    department_name: str | None = None
    semester: int | None = None
    designation: str | None = None
    registration_number: str | None = None
    avatar_data_url: str | None = None


class UpdateProfileRequest(BaseModel):
    """PATCH /auth/me/profile — own profile only. Every field optional;
    an explicit null (or empty string for text fields) clears the value,
    an omitted field is left unchanged."""
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    faculty_id: str | None = None
    department_id: str | None = None
    semester: int | None = Field(default=None, ge=1, le=12)
    designation: str | None = Field(default=None, max_length=100)
    registration_number: str | None = Field(default=None, max_length=50)
    avatar_data_url: str | None = None


class DepartmentOut(BaseModel):
    id: str
    name: str
    code: str


class FacultyOut(BaseModel):
    id: str
    name: str
    code: str
    departments: list[DepartmentOut] = []


# --- intake (student/supervisor records from profiles) ---------------------
class StudentIntakeOut(BaseModel):
    """Whether a student-role user's profile is complete enough to hold
    a research record, and the record/case state when it exists."""
    profile_complete: bool
    missing_fields: list[str] = []
    record_id: str | None = None
    registration_no: str | None = None
    department_id: str | None = None
    department_name: str | None = None
    semester: int | None = None
    active_case_id: str | None = None
    active_case_ref: str | None = None


class SupervisorIntakeOut(BaseModel):
    profile_complete: bool
    missing_fields: list[str] = []
    record_id: str | None = None
    kind: str | None = None  # supervisor | co_supervisor
    designation: str | None = None
    department_id: str | None = None
    department_name: str | None = None


class IntakeStatusOut(BaseModel):
    roles: list[str] = []
    student: StudentIntakeOut | None = None
    supervisor: SupervisorIntakeOut | None = None


class StudentRecordOut(BaseModel):
    """One row of the live Students list (real ResearchStudent record)."""
    id: str
    user_id: str
    name: str | None = None
    email: str | None = None
    registration_no: str
    department_id: str | None = None
    department_name: str | None = None
    faculty_id: str | None = None
    faculty_name: str | None = None
    semester: int | None = None
    program_level: str | None = None
    status: str | None = None
    case_id: str | None = None
    case_ref: str | None = None
    case_stage_order: int | None = None
    case_stage_name: str | None = None
    case_status: str | None = None
    supervisor_name: str | None = None


class SupervisorDirectoryOut(BaseModel):
    """Assignment-dropdown row. kind distinguishes the two record tables."""
    id: str
    user_id: str
    name: str | None = None
    kind: str  # supervisor | co_supervisor
    designation: str | None = None
    department_id: str | None = None
    department_name: str | None = None


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    tenant_id: str
    roles: list[str] = []
    is_active: bool = True
    mfa_enabled: bool = False
    mfa_setup_required: bool = False
    profile: ProfileOut = ProfileOut()
    intake: IntakeStatusOut | None = None


class AdminUserOut(BaseModel):
    """One row of the admin Users & Roles table (profile included so the
    admin sees everything the user filled in)."""
    id: str
    full_name: str
    email: str
    roles: list[str] = []
    is_active: bool = True
    is_verified: bool = False
    created_at: datetime | None = None
    profile: ProfileOut = ProfileOut()


class UpdateUserRolesRequest(BaseModel):
    roles: list[str] = Field(min_length=1)


class UpdateUserActiveRequest(BaseModel):
    is_active: bool


# --- cases / workflow -------------------------------------------------------
class CaseCreate(BaseModel):
    """Create a research case (intake).

    Students create their OWN case: student_id omitted (or their own
    record id), supervisor fields must be empty — assignment is a
    coordinator/HoD act. Coordinator/admin (cases:manage) create for
    any student record and may assign supervisor + co-supervisor.
    One ACTIVE case per student; override_duplicate_active is honoured
    only for cases:manage callers."""
    student_id: str | None = None
    title: str = Field(min_length=1, max_length=500)
    research_area: str | None = Field(default=None, max_length=255)
    program_level: Literal["MS", "MPhil", "PhD"] | None = None
    supervisor_id: str | None = None
    co_supervisor_id: str | None = None
    override_duplicate_active: bool = False


class AssignSupervisorRequest(BaseModel):
    """Assign/change supervisor and/or co-supervisor. Omitted field =
    unchanged; explicit null = clear the assignment."""
    supervisor_id: str | None = None
    co_supervisor_id: str | None = None


class CaseOut(BaseModel):
    id: str
    case_ref: str
    student_id: str
    title: str
    current_stage_id: str | None = None
    # Stored workflow position (migration 0009) — source of truth for
    # the Research Journey; progress_percent is derived from it.
    current_stage_order: int = 1
    current_stage_name: str | None = None
    stage_entered_at: datetime | None = None
    current_status: str
    progress_percent: int
    is_demo: bool = False
    supervisor_id: str | None = None
    co_supervisor_id: str | None = None
    research_area: str | None = None
    program_level: str | None = None
    student_name: str | None = None
    student_email: str | None = None
    registration_no: str | None = None
    supervisor_name: str | None = None
    co_supervisor_name: str | None = None
    department_id: str | None = None
    department_name: str | None = None
    basr_ref: str | None = None


class CaseTransitionRequest(BaseModel):
    """Advance one stage, or return to an earlier stage with a reason.
    Override is admin-only and always needs a reason (audited)."""
    action: Literal["advance", "return"]
    target_stage_order: int | None = Field(default=None, ge=1, le=28)
    reason: str | None = Field(default=None, max_length=2000)
    override: bool = False


class CaseTransitionOut(BaseModel):
    case: CaseOut
    from_stage_order: int
    to_stage_order: int
    action: str
    message: str


class CaseStageHistoryOut(BaseModel):
    id: str
    case_id: str
    from_stage_order: int | None = None
    to_stage_order: int
    action: str
    actor_email: str | None = None
    reason: str | None = None
    is_override: bool = False
    created_at: datetime | None = None


class CaseCommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class CaseCommentOut(BaseModel):
    id: str
    case_id: str
    author_id: str
    author_name: str | None = None
    author_role: str | None = None
    body: str
    created_at: datetime | None = None


class WorkflowTransitionRequest(BaseModel):
    target_stage_order: int
    action: Literal["advance", "return", "reject", "hold", "resume"]
    comment: str | None = None
    authorized_override: bool = False


class StageOut(BaseModel):
    order: int
    name: str
    sla_days: int
    owner_role: str
    escalation_role: str
    required_documents: list[str] = []


# --- BASR -------------------------------------------------------------------
class BasrDecisionCreate(BaseModel):
    """Human BASR decision. Meeting/agenda are optional references
    (validated in-tenant when supplied); the reference number is
    generated server-side in GU-BASR style and decision_maker always
    comes from the JWT — caller-supplied values are ignored."""
    case_id: str
    decision_type: Literal["approved", "approved_with_conditions", "revision_required", "deferred", "rejected"]
    remarks: str | None = Field(default=None, max_length=5000)
    conditions: str | None = Field(default=None, max_length=5000)
    meeting_id: str | None = None
    agenda_item_id: str | None = None
    decision_date: date | None = None
    approval_ref: str | None = None  # ignored: server-generated
    decision_maker: str | None = None  # ignored: from JWT


class BasrDecisionOut(BaseModel):
    id: str
    case_id: str
    case_ref: str | None = None
    meeting_id: str | None = None
    meeting_ref: str | None = None
    agenda_item_id: str | None = None
    decision_type: str
    decision_date: date
    approval_ref: str | None = None
    decision_maker: str
    remarks: str | None = None
    conditions: str | None = None
    current_stage_order: int | None = None
    current_status: str | None = None
    # HMAC tamper-evidence seal state (not a legal signature).
    seal_configured: bool = False
    sealed: bool = False
    seal: str | None = None
    sealed_at: str | None = None


class BasrQueueItemOut(BaseModel):
    id: str
    case_ref: str
    title: str
    status: str
    current_stage_order: int
    current_stage_name: str
    student_name: str | None = None
    registration_no: str | None = None
    supervisor_name: str | None = None
    department_name: str | None = None
    stage_entered_at: datetime | None = None
    days_pending: int = 0
    previous_decisions: int = 0


# --- compliance / integrity -------------------------------------------------
class ComplianceRunRequest(BaseModel):
    case_id: str
    text: str = Field(max_length=200_000)
    doc_meta: dict | None = None


class IntegrityRunRequest(BaseModel):
    case_id: str
    body_text: str = Field(max_length=200_000)
    reference_text: str = Field(max_length=200_000)


class SimilarityReportCreate(BaseModel):
    """Record a similarity score from an institutional provider's report.
    The score is recorded, never computed here, and never determines
    plagiarism on its own."""
    case_id: str
    provider: str = Field(min_length=1, max_length=100)
    similarity_percent: float = Field(ge=0, le=100)
    report_date: date


# --- examiners / viva / submissions -----------------------------------------
class ExaminerNominationCreate(BaseModel):
    case_id: str
    examiner_name: str = Field(min_length=2, max_length=255)
    examiner_email: EmailStr | None = None
    institution: str | None = Field(default=None, max_length=255)
    expertise: str | None = Field(default=None, max_length=2000)


class ExaminerDirectoryOut(BaseModel):
    """Assignment-dropdown row: a user holding the external_examiner
    role with a completed profile (designation + department)."""
    user_id: str
    name: str | None = None
    email: str | None = None
    designation: str | None = None
    department_id: str | None = None
    department_name: str | None = None
    profile_complete: bool = False


class ExaminerAssignRequest(BaseModel):
    examiner_user_id: str
    evaluation_due_date: date | None = None
    examiner_type: Literal["external", "internal"] = "external"


class ExaminerUnassignRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


class ExaminerAssignmentOut(BaseModel):
    id: str
    case_id: str
    case_ref: str | None = None
    case_title: str | None = None
    student_name: str | None = None
    registration_no: str | None = None
    department_name: str | None = None
    current_stage_order: int | None = None
    current_stage_name: str | None = None
    examiner_user_id: str | None = None
    examiner_name: str
    examiner_type: str
    status: str
    assigned_at: datetime | None = None
    evaluation_due_date: date | None = None
    evaluation_status: str | None = None  # none | draft | submitted


class EvaluationSubmitRequest(BaseModel):
    recommendation: Literal["accept", "minor_corrections",
                            "major_corrections", "reject"]
    comments: str | None = Field(default=None, max_length=10000)
    document_id: str | None = None  # optional report document on the case
    final: bool = True  # False saves a draft the examiner can edit


class EvaluationOut(BaseModel):
    id: str
    assignment_id: str
    case_id: str
    case_ref: str | None = None
    recommendation: str | None = None
    comments: str | None = None
    document_id: str | None = None
    status: str  # draft | submitted
    submitted_at: datetime | None = None
    released: bool = False
    released_at: datetime | None = None
    # Examiner identity: staff + the examiner themselves only. The
    # student never receives these fields (academic convention).
    examiner_name: str | None = None
    examiner_user_id: str | None = None


class EvaluationReopenRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


class VivaScheduleCreate(BaseModel):
    case_id: str
    scheduled_at: datetime
    venue: str | None = Field(default=None, max_length=255)
    mode: Literal["in_person", "online", "hybrid"] = "in_person"
    panel_user_ids: list[str] = Field(default_factory=list, max_length=20)
    panel_names: list[str] = Field(default_factory=list, max_length=20)


class VivaRescheduleRequest(BaseModel):
    scheduled_at: datetime
    venue: str | None = Field(default=None, max_length=255)
    mode: Literal["in_person", "online", "hybrid"] | None = None
    reason: str = Field(min_length=3, max_length=2000)


class VivaCancelRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


class VivaPanelMember(BaseModel):
    user_id: str | None = None
    name: str
    role: str | None = None


class VivaScheduleOut(BaseModel):
    id: str
    case_id: str
    case_ref: str | None = None
    case_title: str | None = None
    student_name: str | None = None
    registration_no: str | None = None
    scheduled_at: datetime
    venue: str | None = None
    mode: str
    panel: list[VivaPanelMember] = []
    status: str  # scheduled | held | cancelled
    result: "VivaResultOut | None" = None


class VivaResultCreate(BaseModel):
    outcome: Literal["pass", "pass_with_corrections", "re_viva", "fail"]
    remarks: str | None = Field(default=None, max_length=5000)
    corrections_required: str | None = Field(default=None, max_length=5000)


class VivaResultOut(BaseModel):
    id: str
    viva_id: str
    case_id: str
    case_ref: str | None = None
    outcome: str
    remarks: str | None = None
    corrections_required: str | None = None
    decided_at: datetime | None = None
    recorded_by: str | None = None
    current_stage_order: int | None = None
    current_status: str | None = None
    seal_configured: bool = False
    sealed: bool = False
    seal: str | None = None
    sealed_at: str | None = None


class SealVerifyOut(BaseModel):
    configured: bool
    sealed: bool
    valid: bool | None = None
    seal: str | None = None
    sealed_at: str | None = None
    note: str


class SubmissionCreate(BaseModel):
    case_id: str
    kind: Literal["synopsis", "thesis_draft", "thesis_final",
                  "corrected_thesis", "similarity_report"]
    document_id: str


class SubmissionReviewRequest(BaseModel):
    decision: Literal["accept", "return"]
    comment: str | None = Field(default=None, max_length=5000)


class SubmissionOut(BaseModel):
    id: str
    case_id: str
    case_ref: str | None = None
    kind: str
    document_id: str | None = None
    file_name: str | None = None
    version: int
    status: str  # submitted | accepted | returned
    submitted_at: datetime | None = None
    submitted_by_name: str | None = None
    reviewed_by_name: str | None = None
    review_comment: str | None = None
    reviewed_at: datetime | None = None


# --- documents ------------------------------------------------------------
class DocumentOut(BaseModel):
    id: str
    case_id: str
    category: str
    file_name: str
    mime_type: str
    file_size_bytes: int
    status: str
    version: int
    uploaded_by: str
    uploaded_by_name: str | None = None
    uploaded_at: datetime


class DocumentVersionOut(BaseModel):
    id: str
    document_id: str
    version: int
    file_size_bytes: int
    receipt_hash: str | None = None
    uploaded_by: str
    uploaded_at: datetime
    change_note: str | None = None


# --- progress reports / supervision meetings / support tickets -----------
class ProgressReportCreate(BaseModel):
    case_id: str
    period_label: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1, max_length=50_000)


class ProgressReportUpdate(BaseModel):
    supervisor_feedback: str | None = Field(default=None, max_length=50_000)
    status: Literal["submitted", "reviewed", "revision_required", "approved"] | None = None


class ProgressReportOut(BaseModel):
    id: str
    case_id: str
    period_label: str
    submitted_by: str
    content: str
    supervisor_feedback: str | None = None
    status: str
    submitted_at: datetime


class SupervisionMeetingCreate(BaseModel):
    case_id: str
    meeting_date: datetime
    mode: Literal["in_person", "online", "phone"] = "in_person"
    notes: str | None = Field(default=None, max_length=20_000)
    next_action: str | None = Field(default=None, max_length=20_000)


class SupervisionMeetingUpdate(BaseModel):
    notes: str | None = Field(default=None, max_length=20_000)
    next_action: str | None = Field(default=None, max_length=20_000)
    mode: Literal["in_person", "online", "phone"] | None = None


class SupervisionMeetingOut(BaseModel):
    id: str
    case_id: str
    supervisor_id: str
    meeting_date: datetime
    mode: str
    notes: str | None = None
    next_action: str | None = None


class SupportTicketUpdate(BaseModel):
    status: Literal["open", "in_progress", "resolved", "closed"] | None = None
    assigned_to: str | None = None


class SupportTicketOut(BaseModel):
    id: str
    ticket_ref: str
    user_id: str
    user_name: str | None = None
    created_at: datetime | None = None
    case_id: str | None = None
    subject: str
    description: str
    status: str
    priority: str
    assigned_to: str | None = None


# --- misc -------------------------------------------------------------------
class NotificationOut(BaseModel):
    id: str
    event_type: str
    channel: str
    title: str
    body: str
    status: str


class SupportTicketCreate(BaseModel):
    subject: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=20_000)
    case_id: str | None = None
    priority: Literal["low", "normal", "high", "urgent"] = "normal"


class NotificationSendRequest(BaseModel):
    """Staff-only: send an in-app notification to a user in the same tenant."""
    user_id: str
    event_type: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=10_000)


class WhatsappSendRequest(BaseModel):
    """Staff-only: WhatsApp via the adapter (consent + verified number
    required; DEMO mode simulates, never claims delivery)."""
    phone: str = Field(min_length=7, max_length=20)
    event_type: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=10_000)
    consent: bool = False
    verified: bool = False


class Paginated(BaseModel):
    items: list
    total: int
    page: int
    page_size: int


# --- capabilities (borrow #4) -------------------------------------------
class CapabilityAction(BaseModel):
    action: str
    allowed: bool
    reason: str | None = None


class BlockedAction(BaseModel):
    action: str
    reason: str | None = None


class CaseCapabilitiesOut(BaseModel):
    case_id: str
    case_ref: str
    current_status: str
    current_stage_order: int = 1
    current_stage_name: str | None = None
    allowedActions: list[str]
    blockedActions: list[BlockedAction]
    actions: list[CapabilityAction]


class BasrDecisionCapabilitiesOut(BaseModel):
    decision_id: str
    case_id: str
    decision_type: str
    allowedActions: list[str]
    blockedActions: list[BlockedAction]
    actions: list[CapabilityAction]


# --- transactional outbox (borrow #5) ------------------------------------
class EmailSendRequest(BaseModel):
    """Staff-only: enqueue an email via the transactional outbox.

    The email is NOT sent by this endpoint — it is queued (deduped by
    ``dedup_key`` when given) and delivered by the drain worker, with
    retry + dead-lettering. ``dedup_key`` should identify the event,
    e.g. ``basr_decision:<decision_id>:email``."""
    email: str = Field(min_length=3, max_length=255)
    event_type: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=10_000)
    dedup_key: str | None = Field(default=None, max_length=255)


class OutboxMessageOut(BaseModel):
    id: str
    dedup_key: str | None = None
    channel: str
    event_type: str
    recipient: str
    title: str
    status: str
    attempt_count: int
    max_attempts: int
    next_attempt_at: datetime | None = None
    last_error: str | None = None
    provider_message_id: str | None = None
    sent_at: datetime | None = None
    created_at: datetime


# --- staged upload sessions (borrow #1) ----------------------------------
class UploadSessionCreate(BaseModel):
    case_id: str
    category: str = Field(min_length=1, max_length=50)
    file_name: str = Field(min_length=1, max_length=500)
    declared_size_bytes: int = Field(gt=0)
    declared_sha256: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    declared_mime_type: str = Field(min_length=1, max_length=100)


class UploadSessionOut(BaseModel):
    id: str
    case_id: str
    category: str
    file_name: str
    declared_size_bytes: int
    declared_sha256: str
    declared_mime_type: str
    status: str
    received_size_bytes: int | None = None
    received_sha256: str | None = None
    received_mime_type: str | None = None
    verification_errors: str | None = None
    document_id: str | None = None
    expires_at: datetime
    created_at: datetime


class ErrorResponse(BaseModel):
    detail: str


class TicketReplyCreate(BaseModel):
    body: str = Field(min_length=1, max_length=10000)


class TicketReplyOut(BaseModel):
    id: str
    ticket_id: str
    author_id: str
    author_name: str | None = None
    body: str
    created_at: datetime | None = None


class PolicyDocumentOut(BaseModel):
    id: str
    title: str
    ref_no: str | None = None
    issued_date: date | None = None
    is_approved: bool = False
    approved_by: str | None = None
    version: int = 1


class PolicyDocumentCreate(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    ref_no: str | None = Field(default=None, max_length=100)
    issued_date: date | None = None


class PolicyDocumentUpdate(BaseModel):
    is_approved: bool | None = None
    bump_version: bool = False


class ComplianceRuleToggle(BaseModel):
    is_active: bool


class BasrMeetingCreate(BaseModel):
    meeting_date: date
    venue: str | None = Field(default=None, max_length=255)
    chairperson: str | None = Field(default=None, max_length=255)


class BasrMeetingOut(BaseModel):
    id: str
    meeting_ref: str
    meeting_date: date
    venue: str | None = None
    chairperson: str | None = None
    status: str
    agenda: list[dict] = []


class BasrAgendaCreate(BaseModel):
    case_id: str
    item_type: Literal["synopsis", "title_approval",
                       "examiner_nomination", "other"] = "synopsis"
