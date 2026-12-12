"""Support tickets: list (tenant-scoped, role-scoped), create, get, update.

Any authenticated user may open a ticket (students: their own cases
only). Students see only their own tickets; staff see their tenant's
tickets. Status / assignment changes are staff-only.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import models, schemas
from ..auth import CurrentUser, get_current_user, resolve_student_id
from ..database import get_db

router = APIRouter(prefix="/support-tickets", tags=["support-tickets"])

_STAFF_ROLES = {"super_admin", "university_admin", "coordinator", "oric_admin", "hod", "dean"}


def _out(t: models.SupportTicket, db: Session | None = None) -> schemas.SupportTicketOut:
    author = (db.query(models.User).filter(models.User.id == t.user_id).first()
              if db is not None else None)
    return schemas.SupportTicketOut(
        id=t.id, ticket_ref=t.ticket_ref, user_id=t.user_id,
        user_name=author.full_name if author else None,
        created_at=t.created_at, case_id=t.case_id,
        subject=t.subject, description=t.description, status=t.status,
        priority=t.priority, assigned_to=t.assigned_to)


@router.get("", response_model=list[schemas.SupportTicketOut])
def list_tickets(status: str | None = Query(None), page: int = Query(1, ge=1),
                 page_size: int = Query(20, ge=1, le=100),
                 db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    q = db.query(models.SupportTicket).filter(models.SupportTicket.tenant_id == user.tenant_id)
    if not (set(user.roles) & _STAFF_ROLES):
        # Default-deny (audit H2): non-staff see only their own tickets.
        q = q.filter(models.SupportTicket.user_id == user.id)
    if status:
        q = q.filter(models.SupportTicket.status == status)
    rows = q.offset((page - 1) * page_size).limit(page_size).all()
    return [_out(t, db) for t in rows]


@router.get("/{ticket_id}", response_model=schemas.SupportTicketOut)
def get_ticket(ticket_id: str, db: Session = Depends(get_db),
               user: CurrentUser = Depends(get_current_user)):
    t = db.query(models.SupportTicket).filter(models.SupportTicket.id == ticket_id).first()
    if not t:
        raise HTTPException(404, "Support ticket not found")
    if t.tenant_id != user.tenant_id:
        raise HTTPException(403, "Cross-tenant access denied")
    if not (set(user.roles) & _STAFF_ROLES) and t.user_id != user.id:
        raise HTTPException(403, "You may read only your own tickets")
    return _out(t, db)


@router.post("", response_model=schemas.SupportTicketOut, status_code=201)
def create_ticket(body: schemas.SupportTicketCreate, db: Session = Depends(get_db),
                  user: CurrentUser = Depends(get_current_user)):
    if body.case_id:
        case = db.query(models.ResearchCase).filter(models.ResearchCase.id == body.case_id).first()
        if not case:
            raise HTTPException(404, "Case not found")
        if case.tenant_id != user.tenant_id:
            raise HTTPException(403, "Cross-tenant access denied")
        if "student" in user.roles:
            sid = user.student_id or resolve_student_id(db, user)
            if case.student_id != sid:
                raise HTTPException(403, "Students may open tickets only for their own cases")
    if body.priority not in ("low", "normal", "high", "urgent"):
        raise HTTPException(400, f"Unknown priority '{body.priority}'")
    count = db.query(models.SupportTicket).filter(models.SupportTicket.tenant_id == user.tenant_id).count()
    t = models.SupportTicket(tenant_id=user.tenant_id, ticket_ref=f"TT-TKT-2026-{count+1:04d}",
                             user_id=user.id, case_id=body.case_id, subject=body.subject,
                             description=body.description, status="open", priority=body.priority)
    db.add(t); db.commit(); db.refresh(t)
    return _out(t, db)


@router.patch("/{ticket_id}", response_model=schemas.SupportTicketOut)
def update_ticket(ticket_id: str, body: schemas.SupportTicketUpdate,
                  db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    t = db.query(models.SupportTicket).filter(models.SupportTicket.id == ticket_id).first()
    if not t:
        raise HTTPException(404, "Support ticket not found")
    if t.tenant_id != user.tenant_id:
        raise HTTPException(403, "Cross-tenant access denied")
    if not (set(user.roles) & _STAFF_ROLES):
        raise HTTPException(403, "Only staff may update a support ticket")
    if body.status is not None:
        if body.status not in ("open", "in_progress", "resolved", "closed"):
            raise HTTPException(400, f"Unknown status '{body.status}'")
        t.status = body.status
    if body.assigned_to is not None:
        assignee = db.query(models.User).filter(
            models.User.id == body.assigned_to,
            models.User.tenant_id == user.tenant_id).first()
        if not assignee:
            raise HTTPException(422, "assigned_to does not exist in this tenant")
        t.assigned_to = body.assigned_to
    db.commit(); db.refresh(t)
    return _out(t, db)


def _load_ticket(db: Session, user: CurrentUser, ticket_id: str):
    t = db.query(models.SupportTicket).filter(
        models.SupportTicket.id == ticket_id).first()
    if not t:
        raise HTTPException(404, "Support ticket not found")
    if t.tenant_id != user.tenant_id:
        raise HTTPException(403, "Cross-tenant access denied")
    if not (set(user.roles) & _STAFF_ROLES) and t.user_id != user.id:
        raise HTTPException(403, "You may access only your own tickets")
    return t


def _reply_out(db: Session, r: models.TicketReply):
    author = db.query(models.User).filter(models.User.id == r.author_id).first()
    return schemas.TicketReplyOut(
        id=r.id, ticket_id=r.ticket_id, author_id=r.author_id,
        author_name=author.full_name if author else None,
        body=r.body, created_at=r.created_at)


@router.get("/{ticket_id}/replies", response_model=list[schemas.TicketReplyOut])
def list_replies(ticket_id: str, db: Session = Depends(get_db),
                 user: CurrentUser = Depends(get_current_user)):
    t = _load_ticket(db, user, ticket_id)
    rows = (db.query(models.TicketReply)
            .filter(models.TicketReply.ticket_id == t.id,
                    models.TicketReply.tenant_id == user.tenant_id)
            .order_by(models.TicketReply.created_at.asc()).all())
    return [_reply_out(db, r) for r in rows]


@router.post("/{ticket_id}/replies", response_model=schemas.TicketReplyOut,
             status_code=201)
def add_reply(ticket_id: str, body: schemas.TicketReplyCreate,
              db: Session = Depends(get_db),
              user: CurrentUser = Depends(get_current_user)):
    from ..audit import write_audit
    from ..services.transitions import notify_users
    t = _load_ticket(db, user, ticket_id)
    if t.status == "closed":
        raise HTTPException(422, "This ticket is closed; open a new ticket "
                                 "if you still need help.")
    r = models.TicketReply(tenant_id=user.tenant_id, ticket_id=t.id,
                           author_id=user.id, body=body.body.strip())
    db.add(r)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="ticket.reply", resource_type="support_ticket",
                resource_id=t.id,
                details=f"Reply on ticket {t.ticket_ref} by {user.email}")
    recipients = [t.user_id] + ([t.assigned_to] if t.assigned_to else [])
    notify_users(db, tenant_id=user.tenant_id, case_id=t.case_id,
                 user_ids=recipients, event_type="ticket_reply",
                 title=f"Reply on ticket {t.ticket_ref}",
                 body=f"A new reply was added to ticket {t.ticket_ref}: {t.subject}",
                 exclude_user_id=user.id)
    db.commit()
    db.refresh(r)
    return _reply_out(db, r)
