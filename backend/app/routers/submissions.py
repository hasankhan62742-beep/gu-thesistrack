"""Thesis/synopsis submissions with versioning + review (wired live
12 Dec 2026).

A submission links an already-uploaded document (staged upload +
private storage) to a stage requirement kind. Resubmission creates a
new version; earlier versions are kept. Review (accept / return with
remarks) is by the assigned supervisor/co-supervisor or staff
(coordinator/HoD/Dean/admin) — never the student. An accepted
submission satisfies the matching workflow document gate (see
services/transitions.missing_required_docs).

Kinds map onto the existing tables: synopsis -> synopsis_submissions;
thesis_draft/final/corrected -> thesis_submissions.submission_type
draft/final/corrected; similarity_report -> thesis_submissions with
submission_type similarity_report (document category must match).
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..auth import (
    CurrentUser, assert_case_access, get_current_user, has_permission,
)
from ..database import get_db
from .. import models, schemas
from ..services.transitions import (
    case_party_user_ids, is_assigned_supervisor, is_own_student,
    notify_users,
)

router = APIRouter(prefix="/submissions", tags=["submissions"])

KIND_CATEGORY = {
    "synopsis": "synopsis",
    "thesis_draft": "thesis",
    "thesis_final": "thesis",
    "corrected_thesis": "thesis",
    "similarity_report": "similarity_report",
}
KIND_TYPE = {  # thesis_submissions.submission_type
    "thesis_draft": "draft",
    "thesis_final": "final",
    "corrected_thesis": "corrected",
    "similarity_report": "similarity_report",
}
REVIEW_STAFF = {"coordinator", "hod", "dean", "basr_director",
                "university_admin", "super_admin"}


def _load_case(db: Session, user: CurrentUser, case_id: str) -> models.ResearchCase:
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == case_id,
        models.ResearchCase.tenant_id == user.tenant_id,
        models.ResearchCase.deleted_at.is_(None)).first()
    if not case:
        raise HTTPException(404, "Case not found")
    return case


def _user_name(db: Session, user_id: str | None):
    if not user_id:
        return None
    account = db.query(models.User).filter(models.User.id == user_id).first()
    return account.full_name if account else None


def _out(db: Session, row, kind: str) -> schemas.SubmissionOut:
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == row.case_id).first()
    doc = None
    if row.document_id:
        doc = db.query(models.ThesisDocument).filter(
            models.ThesisDocument.id == row.document_id).first()
    return schemas.SubmissionOut(
        id=row.id, case_id=row.case_id,
        case_ref=case.case_ref if case else None,
        kind=kind, document_id=row.document_id,
        file_name=doc.file_name if doc else None,
        version=row.version or 1, status=row.status,
        submitted_at=row.submitted_at,
        submitted_by_name=_user_name(db, doc.uploaded_by) if doc else None,
        reviewed_by_name=_user_name(db, row.reviewed_by),
        review_comment=row.review_comment,
        reviewed_at=getattr(row, "reviewed_at", None))


def _rows(db: Session, tenant_id: str, case_id: str | None):
    """(row, kind) pairs across both submission tables."""
    out = []
    q = db.query(models.SynopsisSubmission).filter(
        models.SynopsisSubmission.tenant_id == tenant_id)
    if case_id:
        q = q.filter(models.SynopsisSubmission.case_id == case_id)
    out += [(r, "synopsis") for r in q.all()]
    q = db.query(models.ThesisSubmission).filter(
        models.ThesisSubmission.tenant_id == tenant_id)
    if case_id:
        q = q.filter(models.ThesisSubmission.case_id == case_id)
    inverse = {v: k for k, v in KIND_TYPE.items()}
    out += [(r, inverse.get(r.submission_type, r.submission_type))
            for r in q.all()]
    out.sort(key=lambda pair: pair[0].submitted_at or datetime.min.replace(
        tzinfo=timezone.utc), reverse=True)
    return out


@router.get("", response_model=list[schemas.SubmissionOut])
def list_submissions(case_id: str | None = None, db: Session = Depends(get_db),
                     user: CurrentUser = Depends(get_current_user)):
    """Scoped: staff see the tenant's; everyone else only submissions
    on cases they can access (own / assigned)."""
    staff = bool(REVIEW_STAFF & set(user.roles)) or has_permission(user, "cases:read")
    out = []
    for row, kind in _rows(db, user.tenant_id, case_id)[:200]:
        if not staff:
            case = db.query(models.ResearchCase).filter(
                models.ResearchCase.id == row.case_id).first()
            if not case:
                continue
            try:
                assert_case_access(user, case, db)
            except HTTPException:
                continue
        out.append(_out(db, row, kind))
    return out


@router.post("", response_model=schemas.SubmissionOut, status_code=201)
def create_submission(body: schemas.SubmissionCreate,
                      db: Session = Depends(get_db),
                      user: CurrentUser = Depends(get_current_user)):
    case = _load_case(db, user, body.case_id)
    # Who may submit: the owning student, or staff on their behalf.
    if not (is_own_student(db, user, case)
            or REVIEW_STAFF & set(user.roles)
            or is_assigned_supervisor(db, user, case)):
        raise HTTPException(403, "Only the owning student (or their "
                                 "supervisor/staff) may submit for this case.")
    if case.current_status in ("rejected", "completed"):
        raise HTTPException(422, f"Case {case.case_ref} is {case.current_status}; "
                                 "submissions are closed.")
    doc = db.query(models.ThesisDocument).filter(
        models.ThesisDocument.id == body.document_id,
        models.ThesisDocument.tenant_id == user.tenant_id,
        models.ThesisDocument.case_id == case.id,
        models.ThesisDocument.deleted_at.is_(None)).first()
    if not doc:
        raise HTTPException(422, "document_id does not exist on this case. "
                                 "Upload the document first, then submit it.")
    expected = KIND_CATEGORY[body.kind]
    if doc.category != expected:
        raise HTTPException(422, (
            f"A {body.kind.replace('_', ' ')} submission needs a document "
            f"uploaded in the '{expected}' category; this document is "
            f"'{doc.category}'."))
    if body.kind == "synopsis":
        version = db.query(models.SynopsisSubmission).filter(
            models.SynopsisSubmission.case_id == case.id,
            models.SynopsisSubmission.tenant_id == user.tenant_id).count() + 1
        row = models.SynopsisSubmission(
            tenant_id=user.tenant_id, case_id=case.id, document_id=doc.id,
            version=version, status="submitted",
            submitted_at=datetime.now(timezone.utc))
    else:
        version = db.query(models.ThesisSubmission).filter(
            models.ThesisSubmission.case_id == case.id,
            models.ThesisSubmission.tenant_id == user.tenant_id,
            models.ThesisSubmission.submission_type == KIND_TYPE[body.kind]).count() + 1
        row = models.ThesisSubmission(
            tenant_id=user.tenant_id, case_id=case.id, document_id=doc.id,
            version=version, submission_type=KIND_TYPE[body.kind],
            status="submitted", submitted_at=datetime.now(timezone.utc))
    db.add(row)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="submission.created", resource_type="research_case",
                resource_id=case.id,
                details=(f"{body.kind} submission v{version} for "
                         f"{case.case_ref} ({doc.file_name})"))
    notify_users(db, tenant_id=user.tenant_id, case_id=case.id,
                 user_ids=case_party_user_ids(db, case),
                 event_type="submission_created",
                 title=f"New {body.kind.replace('_', ' ')} submission for {case.case_ref}",
                 body=(f"Version {version} of the {body.kind.replace('_', ' ')} "
                       f"for {case.case_ref} was submitted and awaits review."),
                 exclude_user_id=user.id)
    db.commit()
    db.refresh(row)
    return _out(db, row, body.kind)


@router.post("/{submission_id}/review", response_model=schemas.SubmissionOut)
def review_submission(submission_id: str, body: schemas.SubmissionReviewRequest,
                      db: Session = Depends(get_db),
                      user: CurrentUser = Depends(get_current_user)):
    row = db.query(models.SynopsisSubmission).filter(
        models.SynopsisSubmission.id == submission_id,
        models.SynopsisSubmission.tenant_id == user.tenant_id).first()
    kind = "synopsis"
    if row is None:
        row = db.query(models.ThesisSubmission).filter(
            models.ThesisSubmission.id == submission_id,
            models.ThesisSubmission.tenant_id == user.tenant_id).first()
        if row is not None:
            inverse = {v: k for k, v in KIND_TYPE.items()}
            kind = inverse.get(row.submission_type, row.submission_type)
    if row is None:
        raise HTTPException(404, "Submission not found")
    case = _load_case(db, user, row.case_id)
    if is_own_student(db, user, case):
        raise HTTPException(403, "The student cannot review their own submission.")
    if not (REVIEW_STAFF & set(user.roles)
            or is_assigned_supervisor(db, user, case)):
        raise HTTPException(403, "Only the assigned supervisor or reviewing "
                                 "staff may review this submission.")
    if row.status != "submitted":
        raise HTTPException(409, f"This submission has already been {row.status}.")
    comment = (body.comment or "").strip() or None
    if body.decision == "return" and not comment:
        raise HTTPException(422, "Returning a submission requires remarks "
                                 "telling the student what to fix.")
    row.status = "accepted" if body.decision == "accept" else "returned"
    row.reviewed_by = user.id
    row.review_comment = comment
    row.reviewed_at = datetime.now(timezone.utc)
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action=f"submission.{row.status}", resource_type="research_case",
                resource_id=case.id,
                details=(f"{kind} submission v{row.version} for {case.case_ref} "
                         f"{row.status} by {user.email}"
                         + (f". Remarks: {comment}" if comment else "")))
    notify_users(db, tenant_id=user.tenant_id, case_id=case.id,
                 user_ids=case_party_user_ids(db, case),
                 event_type=f"submission_{row.status}",
                 title=f"{kind.replace('_', ' ').title()} submission {row.status} for {case.case_ref}",
                 body=(f"Version {row.version} of the {kind.replace('_', ' ')} "
                       f"for {case.case_ref} was {row.status}."
                       + (f" Remarks: {comment}" if comment else "")),
                 exclude_user_id=user.id)
    db.commit()
    db.refresh(row)
    return _out(db, row, kind)
