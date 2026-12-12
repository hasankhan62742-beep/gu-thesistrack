"""Self-built user profiles: shared read/validation helpers.

Students fill name / registration number / faculty / department /
semester; teachers fill the same structure fields plus their
designation (ohda). Everyone can add a profile picture (small data
URL). The admin Users & Roles list shows all of it.

The profile columns arrive with migration 0008. Reads are defensive:
if the columns are not there yet (deploy landed before the migration
ran), profile reads return empty profiles instead of failing /auth/me
or the admin list — login never touches this table at all.
"""
from __future__ import annotations

import base64
import binascii
import logging

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import models, schemas

logger = logging.getLogger(__name__)

AVATAR_MAX_BYTES = 300 * 1024
_AVATAR_MAGIC = {
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
}


def validate_avatar(data_url: str) -> str:
    """Validate an avatar data URL; return it unchanged or raise 422.

    Only image/jpeg and image/png, decoded size <= 300 KB, and the magic
    bytes must match the declared type (a renamed file does not pass).
    """
    prefix, sep, payload = data_url.partition(",")
    if not sep or not prefix.startswith("data:") or not prefix.endswith(";base64"):
        raise HTTPException(422, "Profile picture must be a JPEG or PNG image.")
    mime = prefix[len("data:"):-len(";base64")].strip().lower()
    magic = _AVATAR_MAGIC.get(mime)
    if magic is None:
        raise HTTPException(422, "Profile picture must be a JPEG or PNG image.")
    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(422, "Profile picture data is not valid base64.")
    if len(raw) > AVATAR_MAX_BYTES:
        raise HTTPException(
            422, "Profile picture is too large (max 300 KB). "
                 "Please choose a smaller image.")
    if not raw.startswith(magic):
        raise HTTPException(
            422, "Profile picture content does not match its image type.")
    return data_url


def _profile_out(row: models.UserProfile | None,
                 faculty_names: dict[str, str],
                 department_names: dict[str, str]) -> schemas.ProfileOut:
    if row is None:
        return schemas.ProfileOut()
    return schemas.ProfileOut(
        faculty_id=row.faculty_id,
        faculty_name=faculty_names.get(row.faculty_id) if row.faculty_id else None,
        department_id=row.department_id,
        department_name=(department_names.get(row.department_id)
                         if row.department_id else None),
        semester=row.semester,
        designation=row.designation,
        registration_number=row.registration_number,
        avatar_data_url=row.avatar_data_url,
    )


def load_profiles(db: Session, tenant_id: str,
                  user_ids: list[str]) -> dict[str, schemas.ProfileOut]:
    """Batch-load profiles for users, resolving faculty/department names.

    Missing profile rows (and a not-yet-migrated database) yield empty
    ProfileOut values rather than errors.
    """
    empty = {uid: schemas.ProfileOut() for uid in user_ids}
    if not user_ids:
        return empty
    try:
        rows = (db.query(models.UserProfile)
                .filter(models.UserProfile.tenant_id == tenant_id,
                        models.UserProfile.user_id.in_(user_ids),
                        models.UserProfile.deleted_at.is_(None))
                .all())
        faculty_names = {f.id: f.name for f in db.query(models.Faculty)
                         .filter(models.Faculty.tenant_id == tenant_id,
                                 models.Faculty.deleted_at.is_(None)).all()}
        department_names = {d.id: d.name for d in db.query(models.Department)
                            .filter(models.Department.tenant_id == tenant_id,
                                    models.Department.deleted_at.is_(None)).all()}
    except SQLAlchemyError:
        # Migration 0008 not applied yet (or another DB hiccup): profiles
        # read as empty; /auth/me and the admin list keep working.
        logger.exception("Profile load failed; returning empty profiles")
        db.rollback()
        return empty
    by_user = {r.user_id: r for r in rows}
    return {uid: _profile_out(by_user.get(uid), faculty_names, department_names)
            for uid in user_ids}
