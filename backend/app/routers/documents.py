"""Document upload / download (POST /api/v1/documents/upload).

Files are verified by CONTENT, not by extension: only real PDF
(%PDF- magic bytes) and real DOCX (ZIP container with word/ parts)
are accepted. Max size 25 MB by default (MAX_UPLOAD_MB env).

Storage: private Supabase Storage bucket (see app/storage.py). When no
storage credentials are configured the endpoint answers 503 and records
NOTHING — an upload is never reported as successful when the bytes
were not stored. Downloads are short-lived signed URLs only; the API
never streams file bytes and never exposes a public URL.

Staged uploads (borrow #1, PGSMS pattern): POST /upload-sessions ->
POST /upload-sessions/{id}/upload (bytes) -> POST .../verify. The
document record is created ONLY by the verify step, after the server
re-reads the real bytes from storage and checks size / SHA-256 / magic
type / ZIP safety. This fixes the RISK-015 class of bug (metadata
committed before the upload is verified). The direct /upload endpoint
is kept for backwards compatibility.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import zipfile
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from .. import models, schemas, storage
from ..audit import write_audit
from ..auth import (
    CurrentUser, assert_case_access, assert_same_tenant, get_current_user, has_permission,
    resolve_student_id, resolve_supervisor_id,
)
from ..database import get_db

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_MIME = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_CATEGORIES = {
    "synopsis", "thesis", "declaration", "annexure", "minutes",
    "similarity_report", "topic_proposal", "recommendation_letter",
    "progress_report", "evaluation_report", "viva_result",
    "corrected_thesis",
}
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "25"))
MAX_BYTES = MAX_UPLOAD_MB * 1024 * 1024
SIGNED_URL_TTL_SECONDS = 300
_FILENAME_BAD = re.compile(r"[^A-Za-z0-9._-]+")

# --- staged uploads (borrow #1) -------------------------------------------
UPLOAD_SESSION_TTL_MINUTES = int(os.environ.get("UPLOAD_SESSION_TTL_MINUTES", "30"))
# ZIP safety: a DOCX is a ZIP; reject zip bombs and nested archives.
MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB total uncompressed
MAX_ZIP_COMPRESSION_RATIO = 100


def _as_aware(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; Postgres returns aware ones."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _check_zip_safety(data: bytes) -> list[str]:
    """Reject zip bombs, nested archives and unsafe entry paths.

    Returns a list of failure reasons (empty = safe). Only called for
    ZIP-based types (DOCX)."""
    errors: list[str] = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            total_uncompressed = 0
            for info in zf.infolist():
                name = info.filename
                if name.startswith(("/", "\\")) or ".." in name.split("/"):
                    errors.append(f"Unsafe ZIP entry path: {name!r}")
                if name.lower().endswith((".zip", ".jar", ".gz", ".tgz", ".tar", ".7z", ".rar")):
                    errors.append(f"Nested archive rejected: {name!r}")
                total_uncompressed += info.file_size
                if (info.compress_size > 0 and info.file_size > 1024 * 1024
                        and info.file_size > info.compress_size * MAX_ZIP_COMPRESSION_RATIO):
                    errors.append(
                        f"ZIP entry {name!r} has a suspicious compression ratio "
                        f"({info.file_size} uncompressed from {info.compress_size} stored)")
            if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
                errors.append(
                    f"Uncompressed ZIP total {total_uncompressed} bytes exceeds "
                    f"the {MAX_UNCOMPRESSED_BYTES} byte limit")
    except zipfile.BadZipFile:
        errors.append("Not a readable ZIP container")
    return errors


def _session_out(s: models.UploadSession) -> schemas.UploadSessionOut:
    return schemas.UploadSessionOut(
        id=s.id, case_id=s.case_id, category=s.category, file_name=s.file_name,
        declared_size_bytes=s.declared_size_bytes, declared_sha256=s.declared_sha256,
        declared_mime_type=s.declared_mime_type, status=s.status,
        received_size_bytes=s.received_size_bytes, received_sha256=s.received_sha256,
        received_mime_type=s.received_mime_type, verification_errors=s.verification_errors,
        document_id=s.document_id, expires_at=s.expires_at, created_at=s.created_at,
    )


def _get_session(db: Session, user: CurrentUser, session_id: str) -> models.UploadSession:
    s = db.query(models.UploadSession).filter(models.UploadSession.id == session_id).first()
    if not s:
        raise HTTPException(404, "Upload session not found")
    if s.tenant_id != user.tenant_id:
        raise HTTPException(403, "Cross-tenant access denied")
    # Audit H3: only the session creator (or an admin) may touch it.
    if s.created_by != user.id and not (
            {"university_admin", "super_admin"} & set(user.roles)):
        raise HTTPException(403, "Upload session belongs to another user")
    return s


def _expire_if_stale(db: Session, s: models.UploadSession) -> models.UploadSession:
    """Mark an expired session expired (idempotent) and return it."""
    if s.status in ("created", "uploaded"):
        expires = _as_aware(s.expires_at)
        if expires is not None and expires <= datetime.now(timezone.utc):
            s.status = "expired"
            db.commit()
    return s


def cleanup_expired_upload_sessions(db: Session, tenant_id: str | None = None) -> int:
    """Mark all stale created/uploaded sessions expired. Called by the
    admin cleanup endpoint (and safe to call from a cron). Returns the
    count expired. Note: this expires the *session record* only — the
    bytes in storage under an unverified session key are orphaned by
    design (no document record ever points at them) and can be swept
    by a storage lifecycle rule on the `sessions/` prefix."""
    now = datetime.now(timezone.utc)
    q = db.query(models.UploadSession).filter(
        models.UploadSession.status.in_(("created", "uploaded")))
    if tenant_id:
        q = q.filter(models.UploadSession.tenant_id == tenant_id)
    stale = q.all()
    count = 0
    for s in stale:
        expires = _as_aware(s.expires_at)
        if expires is not None and expires <= now:
            s.status = "expired"
            count += 1
    if count:
        db.commit()
    return count


def _create_document_version(db: Session, user: CurrentUser, case: models.ResearchCase,
                             category: str, safe_name: str, mime: str, size: int,
                             key: str, receipt: str, change_note: str | None):
    """Create (or version) the ThesisDocument rows for verified bytes.
    Called ONLY from the verify step — never before verification passes."""
    existing = (
        db.query(models.ThesisDocument)
        .filter(models.ThesisDocument.case_id == case.id,
                models.ThesisDocument.category == category,
                models.ThesisDocument.file_name == safe_name,
                models.ThesisDocument.tenant_id == user.tenant_id)
        .first()
    )
    version_no = 1
    if existing:
        last = (
            db.query(models.DocumentVersion)
            .filter(models.DocumentVersion.document_id == existing.id)
            .order_by(models.DocumentVersion.version.desc()).first()
        )
        version_no = (last.version if last else 1) + 1
        doc = existing
    else:
        doc = models.ThesisDocument(
            tenant_id=user.tenant_id, case_id=case.id, category=category,
            file_name=safe_name, mime_type=mime, file_size_bytes=size,
            storage_key=key, storage_bucket=storage.bucket_name(), uploaded_by=user.id,
        )
        db.add(doc)
        db.flush()
    doc.file_name = safe_name
    doc.mime_type = mime
    doc.file_size_bytes = size
    doc.storage_key = key
    doc.storage_bucket = storage.bucket_name()
    doc.status = "uploaded"
    doc.uploaded_by = user.id
    db.add(models.DocumentVersion(
        tenant_id=user.tenant_id, document_id=doc.id, version=version_no,
        storage_key=key, file_size_bytes=size, receipt_hash=receipt,
        uploaded_by=user.id, change_note=change_note,
    ))
    return doc, version_no


def _sniff_mime(data: bytes) -> str | None:
    """Detect the real type from magic bytes. Returns None if unknown."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                names = zf.namelist()
            if "[Content_Types].xml" in names and any(n.startswith("word/") for n in names):
                return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        except zipfile.BadZipFile:
            return None
    return None


def _safe_filename(name: str) -> str:
    base = name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].strip() or "document"
    return _FILENAME_BAD.sub("_", base)[:200]


_UPLOAD_ROLES = {"student", "supervisor", "co_supervisor", "coordinator",
                 "university_admin", "super_admin"}


def _can_upload(user: CurrentUser, db: Session | None = None,
                case: models.ResearchCase | None = None,
                category: str | None = None) -> bool:
    # Audit H1: read access alone never grants upload. Only the owning
    # student, assigned supervisor/co-supervisor (case check enforces
    # assignment), coordinator, or admin may add document versions.
    if _UPLOAD_ROLES & set(user.roles):
        return True
    # Narrow exception (owner rehearsal 16 Dec 2026): an external
    # examiner ASSIGNED to this case may upload exactly one category —
    # their evaluation_report — so stage 20 can advance. No other
    # category, no unassigned case.
    if (category == "evaluation_report" and db is not None and case is not None
            and "external_examiner" in user.roles):
        row = db.query(models.ExaminerAssignment).filter(
            models.ExaminerAssignment.case_id == case.id,
            models.ExaminerAssignment.examiner_user_id == user.id,
            models.ExaminerAssignment.tenant_id == user.tenant_id,
            models.ExaminerAssignment.status == "assigned").first()
        return row is not None
    return False


def _can_read_doc(user: CurrentUser) -> bool:
    return (
        has_permission(user, "documents:read")
        or has_permission(user, "documents:read_own")
        or has_permission(user, "documents:read_assigned")
        or has_permission(user, "cases:read")
        or has_permission(user, "cases:manage")
    )


def _case_for(user: CurrentUser, db: Session, case_id: str) -> models.ResearchCase:
    case = db.query(models.ResearchCase).filter(models.ResearchCase.id == case_id).first()
    if not case:
        raise HTTPException(404, "Case not found")
    # Students are scoped to their own case even when the JWT predates
    # the student_id claim: resolve it from the DB first.
    if "student" in user.roles and not user.student_id:
        sid = resolve_student_id(db, user)
        if sid:
            user = CurrentUser(**{**user.model_dump(), "student_id": sid})
    assert_case_access(user, case, db)
    return case


def _doc_out(doc: models.ThesisDocument, version: int,
             db: Session | None = None) -> schemas.DocumentOut:
    uploader = (db.query(models.User).filter(models.User.id == doc.uploaded_by).first()
                if db is not None else None)
    return schemas.DocumentOut(
        id=doc.id, case_id=doc.case_id, category=doc.category, file_name=doc.file_name,
        mime_type=doc.mime_type, file_size_bytes=doc.file_size_bytes, status=doc.status,
        version=version, uploaded_by=doc.uploaded_by,
        uploaded_by_name=uploader.full_name if uploader else None,
        uploaded_at=doc.uploaded_at,
    )


@router.post("/upload", response_model=schemas.DocumentOut, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    case_id: str = Form(...),
    category: str = Form("thesis"),
    change_note: str | None = Form(None),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    if category not in ALLOWED_CATEGORIES:
        raise HTTPException(400, f"Unknown category '{category}'. Allowed: {sorted(ALLOWED_CATEGORIES)}")
    case = _case_for(user, db, case_id)
    if not _can_upload(user, db, case, category):
        raise HTTPException(403, "You may not upload documents for this case")

    # Read with a hard size cap: reject oversized files before storing.
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_BYTES:
            raise HTTPException(413, f"File exceeds the {MAX_UPLOAD_MB} MB limit")
        chunks.append(chunk)
    data = b"".join(chunks)
    if total == 0:
        raise HTTPException(400, "Empty file")

    # MIME: verify the CONTENT, not the extension or the client header.
    sniffed = _sniff_mime(data)
    declared = (file.content_type or "").split(";")[0].strip().lower()
    if sniffed is None:
        raise HTTPException(415, "Unsupported file type: only genuine PDF and DOCX files are accepted")
    if declared not in ALLOWED_MIME:
        raise HTTPException(415, f"Unsupported declared content type '{declared}': only PDF and DOCX are accepted")
    if declared != sniffed:
        raise HTTPException(415, "Declared content type does not match the file content")
    if sniffed.endswith("wordprocessingml.document"):
        zip_errors = _check_zip_safety(data)
        if zip_errors:
            raise HTTPException(415, f"Unsafe DOCX container: {'; '.join(zip_errors)}")

    if not storage.storage_configured():
        raise HTTPException(
            503,
            "Document storage is not configured (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY). "
            "The file was NOT stored and no document record was created.",
        )

    safe_name = _safe_filename(file.filename or "document")
    receipt = hashlib.sha256(data).hexdigest()
    existing = (
        db.query(models.ThesisDocument)
        .filter(models.ThesisDocument.case_id == case.id,
                models.ThesisDocument.category == category,
                models.ThesisDocument.file_name == safe_name,
                models.ThesisDocument.tenant_id == user.tenant_id)
        .first()
    )
    version_no = 1
    if existing:
        last = (
            db.query(models.DocumentVersion)
            .filter(models.DocumentVersion.document_id == existing.id)
            .order_by(models.DocumentVersion.version.desc()).first()
        )
        version_no = (last.version if last else 1) + 1
        doc = existing
    else:
        doc = models.ThesisDocument(
            tenant_id=user.tenant_id, case_id=case.id, category=category,
            file_name=safe_name, mime_type=sniffed, file_size_bytes=total,
            storage_key="", storage_bucket=storage.bucket_name(), uploaded_by=user.id,
        )
        db.add(doc)
        db.flush()  # assign doc.id for the storage key

    key = f"tenants/{user.tenant_id}/cases/{case.id}/{doc.id}/v{version_no}/{safe_name}"
    try:
        storage.upload_file(storage.bucket_name(), key, data, sniffed)
    except storage.StorageNotConfigured as exc:
        db.rollback()
        raise HTTPException(503, str(exc)) from exc
    except storage.StorageError as exc:
        db.rollback()
        raise HTTPException(502, "Storage backend error") from exc

    doc.file_name = safe_name
    doc.mime_type = sniffed
    doc.file_size_bytes = total
    doc.storage_key = key
    doc.storage_bucket = storage.bucket_name()
    doc.status = "uploaded"
    doc.uploaded_by = user.id
    db.add(models.DocumentVersion(
        tenant_id=user.tenant_id, document_id=doc.id, version=version_no,
        storage_key=key, file_size_bytes=total, receipt_hash=receipt,
        uploaded_by=user.id, change_note=change_note,
    ))
    write_audit(db, tenant_id=user.tenant_id, action="document.upload",
                resource_type="thesis_document", resource_id=doc.id, actor=user,
                details=f"Uploaded {safe_name} ({category}, v{version_no}, {total} bytes, case {case.id})")
    db.commit()
    db.refresh(doc)
    return _doc_out(doc, version_no, db)


# --- staged uploads (borrow #1) -------------------------------------------
# Flow: create session -> upload bytes -> verify. The document record is
# created ONLY by verify(), after the server re-reads the real bytes from
# storage. No metadata, no notification, no version row exists before then.

@router.post("/upload-sessions", response_model=schemas.UploadSessionOut, status_code=201)
def create_upload_session(body: schemas.UploadSessionCreate, db: Session = Depends(get_db),
                          user: CurrentUser = Depends(get_current_user)):
    if body.category not in ALLOWED_CATEGORIES:
        raise HTTPException(400, f"Unknown category '{body.category}'. Allowed: {sorted(ALLOWED_CATEGORIES)}")
    if body.declared_size_bytes > MAX_BYTES:
        raise HTTPException(413, f"Declared size exceeds the {MAX_UPLOAD_MB} MB limit")
    if body.declared_mime_type not in ALLOWED_MIME:
        raise HTTPException(415, f"Unsupported declared content type '{body.declared_mime_type}': only PDF and DOCX are accepted")
    case = _case_for(user, db, body.case_id)
    if not _can_upload(user, db, case, body.category):
        raise HTTPException(403, "You may not upload documents for this case")
    safe_name = _safe_filename(body.file_name)
    session = models.UploadSession(
        tenant_id=user.tenant_id, case_id=case.id, category=body.category,
        file_name=safe_name, declared_size_bytes=body.declared_size_bytes,
        declared_sha256=body.declared_sha256, declared_mime_type=body.declared_mime_type,
        status="created", storage_key="", storage_bucket=storage.bucket_name(),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=UPLOAD_SESSION_TTL_MINUTES),
        created_by=user.id,
    )
    db.add(session)
    db.flush()  # assign session.id for the storage key
    session.storage_key = (
        f"tenants/{user.tenant_id}/cases/{case.id}/sessions/{session.id}/{safe_name}")
    db.commit()
    db.refresh(session)
    return _session_out(session)


@router.get("/upload-sessions/{session_id}", response_model=schemas.UploadSessionOut)
def get_upload_session(session_id: str, db: Session = Depends(get_db),
                       user: CurrentUser = Depends(get_current_user)):
    s = _expire_if_stale(db, _get_session(db, user, session_id))
    return _session_out(s)


@router.post("/upload-sessions/{session_id}/upload", response_model=schemas.UploadSessionOut)
async def upload_session_bytes(session_id: str, file: UploadFile = File(...),
                               db: Session = Depends(get_db),
                               user: CurrentUser = Depends(get_current_user)):
    s = _expire_if_stale(db, _get_session(db, user, session_id))
    if s.status != "created":
        raise HTTPException(409, f"Session is '{s.status}'; bytes can only be uploaded to a 'created' session")
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_BYTES:
            raise HTTPException(413, f"File exceeds the {MAX_UPLOAD_MB} MB limit")
        chunks.append(chunk)
    data = b"".join(chunks)
    if total == 0:
        raise HTTPException(400, "Empty file")
    if not storage.storage_configured():
        raise HTTPException(
            503,
            "Document storage is not configured (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY). "
            "The file was NOT stored and the session stays 'created'.",
        )
    try:
        storage.upload_file(s.storage_bucket or storage.bucket_name(), s.storage_key, data,
                            s.declared_mime_type)
    except storage.StorageNotConfigured as exc:
        raise HTTPException(503, str(exc)) from exc
    except storage.StorageError as exc:
        raise HTTPException(502, "Storage backend error") from exc
    # Record what the server actually received — verify() re-checks this
    # against the bytes in storage and the client's declaration.
    s.received_size_bytes = total
    s.received_sha256 = hashlib.sha256(data).hexdigest()
    s.received_mime_type = _sniff_mime(data)
    s.status = "uploaded"
    db.commit()
    db.refresh(s)
    return _session_out(s)


@router.post("/upload-sessions/{session_id}/verify", response_model=schemas.DocumentOut)
def verify_upload_session(session_id: str, change_note: str | None = None,
                          db: Session = Depends(get_db),
                          user: CurrentUser = Depends(get_current_user)):
    """Verify the stored bytes and, ONLY if every check passes, finalize
    the document record. On any failure the session is marked 'failed'
    with the reasons — and NO document, version, audit or notification
    row is created."""
    s = _expire_if_stale(db, _get_session(db, user, session_id))
    if s.status == "expired":
        raise HTTPException(410, "Upload session expired — create a new session and upload again")
    if s.status == "verified":
        raise HTTPException(409, "Session already verified")
    if s.status != "uploaded":
        raise HTTPException(409, f"Session is '{s.status}'; upload bytes before verifying")
    if not storage.storage_configured():
        raise HTTPException(503, "Document storage is not configured; verification cannot re-read the stored bytes.")
    try:
        data = storage.download_file(s.storage_bucket or storage.bucket_name(), s.storage_key)
    except storage.StorageError as exc:
        raise HTTPException(502, "Storage backend error while verifying") from exc

    errors: list[str] = []
    size = len(data)
    sha = hashlib.sha256(data).hexdigest()
    sniffed = _sniff_mime(data)
    if size != s.declared_size_bytes:
        errors.append(f"Size mismatch: stored {size} bytes, declared {s.declared_size_bytes}")
    if s.received_size_bytes is not None and size != s.received_size_bytes:
        errors.append(f"Size mismatch: stored {size} bytes, received {s.received_size_bytes}")
    if sha != s.declared_sha256:
        errors.append("Checksum mismatch: SHA-256 of stored bytes does not match the declared checksum")
    if sniffed is None:
        errors.append("Unrecognized file content: only genuine PDF and DOCX files are accepted")
    elif sniffed != s.declared_mime_type:
        errors.append(f"Type mismatch: stored bytes are {sniffed}, declared {s.declared_mime_type}")
    if sniffed == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        errors.extend(_check_zip_safety(data))
    if size > MAX_BYTES:
        errors.append(f"File exceeds the {MAX_UPLOAD_MB} MB limit")

    if errors:
        s.status = "failed"
        s.verification_errors = json.dumps(errors)
        db.commit()
        raise HTTPException(422, {"message": "Upload verification failed; no document was created",
                                  "errors": errors})
    case = _case_for(user, db, s.case_id)
    doc, version_no = _create_document_version(
        db, user, case, s.category, s.file_name, sniffed or s.declared_mime_type,
        size, s.storage_key, sha, change_note)
    write_audit(db, tenant_id=user.tenant_id, action="document.upload",
                resource_type="thesis_document", resource_id=doc.id, actor=user,
                details=f"Uploaded {s.file_name} ({s.category}, v{version_no}, {size} bytes, "
                        f"case {case.id}) via staged session {s.id} (verified)")
    s.status = "verified"
    s.document_id = doc.id
    s.verified_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(doc)
    return _doc_out(doc, version_no, db)


@router.post("/upload-sessions/{session_id}/abort", response_model=schemas.UploadSessionOut)
def abort_upload_session(session_id: str, db: Session = Depends(get_db),
                         user: CurrentUser = Depends(get_current_user)):
    s = _get_session(db, user, session_id)
    if s.status in ("verified", "expired"):
        raise HTTPException(409, f"Session is '{s.status}' and cannot be aborted")
    if s.status == "uploaded" and storage.storage_configured():
        # Remove the unverified bytes so aborted uploads do not linger
        # in the private bucket. Best-effort: the abort itself must
        # not fail because cleanup did.
        try:
            storage.delete_file(s.storage_bucket or storage.bucket_name(),
                                s.storage_key)
        except storage.StorageError:
            pass
    s.status = "aborted"
    db.commit()
    db.refresh(s)
    return _session_out(s)


@router.get("", response_model=list[schemas.DocumentOut])
def list_documents(case_id: str | None = Query(None), db: Session = Depends(get_db),
                   user: CurrentUser = Depends(get_current_user)):
    if not _can_read_doc(user):
        raise HTTPException(403, "You may not list documents")
    q = db.query(models.ThesisDocument).filter(models.ThesisDocument.tenant_id == user.tenant_id)
    if case_id:
        _case_for(user, db, case_id)  # enforces own-case / assigned-only
        q = q.filter(models.ThesisDocument.case_id == case_id)
    elif not has_permission(user, "documents:read"):
        # Default-deny (audit H1): own/assigned cases' documents only.
        case_ids: set[str] = set()
        if "student" in user.roles:
            sid = user.student_id or resolve_student_id(db, user)
            if sid:
                case_ids |= {c.id for c in db.query(models.ResearchCase.id).filter(
                    models.ResearchCase.tenant_id == user.tenant_id,
                    models.ResearchCase.student_id == sid).all()}
        if "supervisor" in user.roles:
            sup_id = resolve_supervisor_id(db, user)
            if sup_id:
                case_ids |= {c.id for c in db.query(models.ResearchCase.id).filter(
                    models.ResearchCase.tenant_id == user.tenant_id,
                    models.ResearchCase.supervisor_id == sup_id).all()}
        if "external_examiner" in user.roles:
            case_ids |= {r.case_id for r in db.query(models.ExaminerAssignment).filter(
                models.ExaminerAssignment.examiner_user_id == user.id,
                models.ExaminerAssignment.status == "assigned").all()}
        q = q.filter(models.ThesisDocument.case_id.in_(case_ids)) if case_ids else q.filter(False)
    rows = q.order_by(models.ThesisDocument.uploaded_at.desc()).all()
    out: list[schemas.DocumentOut] = []
    for doc in rows:
        last = (db.query(models.DocumentVersion)
                .filter(models.DocumentVersion.document_id == doc.id)
                .order_by(models.DocumentVersion.version.desc()).first())
        out.append(_doc_out(doc, last.version if last else 1, db))
    return out


@router.get("/storage-status")
def storage_status(user: CurrentUser = Depends(get_current_user)):
    """Whether private document storage is configured on the server.
    Lets the UI state the truth instead of hardcoding "not configured".
    Never exposes credentials — only a boolean and the bucket name."""
    configured = storage.storage_configured()
    return {"configured": configured,
            "bucket": storage.bucket_name() if configured else None}


@router.get("/{document_id}", response_model=schemas.DocumentOut)
def get_document(document_id: str, db: Session = Depends(get_db),
                 user: CurrentUser = Depends(get_current_user)):
    doc = db.query(models.ThesisDocument).filter(models.ThesisDocument.id == document_id).first()
    if not doc or doc.tenant_id != user.tenant_id:
        raise HTTPException(404, "Document not found")
    _case_for(user, db, doc.case_id)
    last = (db.query(models.DocumentVersion)
            .filter(models.DocumentVersion.document_id == doc.id)
            .order_by(models.DocumentVersion.version.desc()).first())
    return _doc_out(doc, last.version if last else 1, db)


@router.get("/{document_id}/versions", response_model=list[schemas.DocumentVersionOut])
def list_versions(document_id: str, db: Session = Depends(get_db),
                  user: CurrentUser = Depends(get_current_user)):
    doc = db.query(models.ThesisDocument).filter(models.ThesisDocument.id == document_id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    _case_for(user, db, doc.case_id)
    rows = (db.query(models.DocumentVersion)
            .filter(models.DocumentVersion.document_id == doc.id)
            .order_by(models.DocumentVersion.version).all())
    return [schemas.DocumentVersionOut(
        id=r.id, document_id=r.document_id, version=r.version,
        file_size_bytes=r.file_size_bytes, receipt_hash=r.receipt_hash,
        uploaded_by=r.uploaded_by, uploaded_at=r.uploaded_at,
        change_note=r.change_note) for r in rows]


@router.get("/{document_id}/download")
def download_document(document_id: str, db: Session = Depends(get_db),
                      user: CurrentUser = Depends(get_current_user)):
    """Return a short-lived signed URL. The API never streams file bytes."""
    doc = db.query(models.ThesisDocument).filter(models.ThesisDocument.id == document_id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    _case_for(user, db, doc.case_id)
    if not storage.storage_configured():
        raise HTTPException(503, "Document storage is not configured; downloads are unavailable.")
    try:
        url = storage.create_signed_url(doc.storage_bucket or storage.bucket_name(),
                                        doc.storage_key, SIGNED_URL_TTL_SECONDS)
    except storage.StorageError as exc:
        raise HTTPException(502, "Storage backend error") from exc
    # Audit document access (Layer 2): who received a signed URL, when.
    write_audit(db, tenant_id=user.tenant_id, action="document.download",
                resource_type="thesis_document", resource_id=doc.id, actor=user,
                details=f"Signed download URL issued for {doc.file_name} (case {doc.case_id})")
    db.commit()
    return {"download_url": url, "expires_in_seconds": SIGNED_URL_TTL_SECONDS,
            "file_name": doc.file_name, "mime_type": doc.mime_type}
