"""Pydantic v2 request/response schemas (API v1)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

# --- auth ------------------------------------------------------------------
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: str
    roles: list[str]


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str
    tenant_id: str
    roles: list[str] = ["student"]
    phone: str | None = None


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    tenant_id: str
    roles: list[str] = []
    is_active: bool = True


# --- cases / workflow -------------------------------------------------------
class CaseCreate(BaseModel):
    student_id: str
    title: str
    research_area: str | None = None
    supervisor_id: str | None = None


class CaseOut(BaseModel):
    id: str
    case_ref: str
    student_id: str
    title: str
    current_stage_id: str | None = None
    current_status: str
    progress_percent: int
    is_demo: bool = False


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
    agenda_item_id: str
    case_id: str
    meeting_id: str
    decision_type: Literal["approved", "approved_with_conditions", "revision_required", "deferred", "rejected"]
    decision_date: date
    approval_ref: str | None = None
    decision_maker: str
    remarks: str | None = None


# --- compliance / integrity -------------------------------------------------
class ComplianceRunRequest(BaseModel):
    case_id: str
    text: str
    doc_meta: dict | None = None


class IntegrityRunRequest(BaseModel):
    case_id: str
    body_text: str
    reference_text: str


# --- examiners / viva -------------------------------------------------------
class ExaminerNominationCreate(BaseModel):
    case_id: str
    examiner_name: str
    examiner_email: EmailStr | None = None
    institution: str | None = None
    expertise: str | None = None


class VivaScheduleCreate(BaseModel):
    case_id: str
    scheduled_at: datetime
    venue: str | None = None
    mode: str = "in_person"


# --- misc -------------------------------------------------------------------
class NotificationOut(BaseModel):
    id: str
    event_type: str
    channel: str
    title: str
    body: str
    status: str


class SupportTicketCreate(BaseModel):
    subject: str
    description: str
    case_id: str | None = None
    priority: str = "normal"


class Paginated(BaseModel):
    items: list
    total: int
    page: int
    page_size: int


class ErrorResponse(BaseModel):
    detail: str
