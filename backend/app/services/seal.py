"""HMAC tamper-evidence seals for BASR decisions and viva results.

PRMS-style sealing (borrow decision, 11 Dec 2026): HMAC-SHA256 over a
canonical JSON encoding of the record, chained per case (each seal
covers the previous seal on the same case). This is tamper-EVIDENCE
only — it proves a record has not changed since sealing. It is NOT a
legal/digital signature and the UI copy says so.

The key comes from the SEAL_HMAC_KEY environment variable (server-side
only, set on Render by the administrator). When it is unset, no seal
is created and every surface reports "seal not configured" honestly —
a seal is never faked.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os

from sqlalchemy.orm import Session

from .. import models


def seal_configured() -> bool:
    return bool(os.environ.get("SEAL_HMAC_KEY", "").strip())


def _key() -> bytes:
    return os.environ["SEAL_HMAC_KEY"].strip().encode()


def canonical_payload(*, record_type: str, record_id: str, case_id: str,
                      case_ref: str | None, outcome: str, maker: str,
                      reference: str | None, timestamp: str,
                      prev_seal: str | None) -> bytes:
    payload = {
        "record_type": record_type,
        "record_id": record_id,
        "case_id": case_id,
        "case_ref": case_ref,
        "outcome": outcome,
        "maker": maker,
        "reference": reference,
        "timestamp": timestamp,
        "prev_seal": prev_seal,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()


def compute_seal(**fields) -> str:
    return hmac.new(_key(), canonical_payload(**fields),
                    hashlib.sha256).hexdigest()


def _previous_seal(db: Session, tenant_id: str, case_id: str) -> str | None:
    row = (db.query(models.RecordSeal)
           .filter(models.RecordSeal.tenant_id == tenant_id,
                   models.RecordSeal.case_id == case_id)
           .order_by(models.RecordSeal.created_at.desc(),
                     models.RecordSeal.id.desc())
           .first())
    return row.seal if row else None


def seal_record(db: Session, *, tenant_id: str, case, record_type: str,
                record_id: str, outcome: str, maker: str,
                reference: str | None, timestamp: str,
                sealed_by: str | None) -> models.RecordSeal | None:
    """Create the seal row (caller commits). Returns None — and writes
    nothing — when SEAL_HMAC_KEY is not configured."""
    if not seal_configured():
        return None
    prev = _previous_seal(db, tenant_id, case.id)
    seal = compute_seal(record_type=record_type, record_id=record_id,
                        case_id=case.id, case_ref=case.case_ref,
                        outcome=outcome, maker=maker, reference=reference,
                        timestamp=timestamp, prev_seal=prev)
    row = models.RecordSeal(
        tenant_id=tenant_id, case_id=case.id, record_type=record_type,
        record_id=record_id, seal=seal, prev_seal=prev,
        sealed_by=sealed_by)
    db.add(row)
    db.flush()
    return row


def get_seal(db: Session, tenant_id: str, record_type: str,
             record_id: str) -> models.RecordSeal | None:
    return (db.query(models.RecordSeal)
            .filter(models.RecordSeal.tenant_id == tenant_id,
                    models.RecordSeal.record_type == record_type,
                    models.RecordSeal.record_id == record_id)
            .first())


def seal_status(db: Session, tenant_id: str, record_type: str,
                record_id: str) -> dict:
    """UI-facing seal state. `sealed` is only True when a seal row
    exists; verification is a separate explicit check."""
    if not seal_configured():
        return {"configured": False, "sealed": False, "seal": None,
                "sealed_at": None,
                "note": "Seal not configured on the server "
                        "(SEAL_HMAC_KEY is not set)."}
    row = get_seal(db, tenant_id, record_type, record_id)
    if row is None:
        return {"configured": True, "sealed": False, "seal": None,
                "sealed_at": None,
                "note": "This record was created before sealing was "
                        "configured, so it carries no seal."}
    return {"configured": True, "sealed": True, "seal": row.seal,
            "sealed_at": row.created_at.isoformat() if row.created_at else None,
            "note": "Tamper-evidence seal (HMAC). Not a legal signature."}


def verify_seal(db: Session, *, tenant_id: str, case, record_type: str,
                record_id: str, outcome: str, maker: str,
                reference: str | None, timestamp: str) -> dict:
    """Recompute and compare in constant time."""
    if not seal_configured():
        return {"configured": False, "sealed": False, "valid": None,
                "note": "Seal not configured on the server "
                        "(SEAL_HMAC_KEY is not set); nothing to verify."}
    row = get_seal(db, tenant_id, record_type, record_id)
    if row is None:
        return {"configured": True, "sealed": False, "valid": None,
                "note": "This record carries no seal."}
    expected = compute_seal(record_type=record_type, record_id=record_id,
                            case_id=case.id, case_ref=case.case_ref,
                            outcome=outcome, maker=maker,
                            reference=reference, timestamp=timestamp,
                            prev_seal=row.prev_seal)
    valid = hmac.compare_digest(expected, row.seal)
    return {"configured": True, "sealed": True, "valid": valid,
            "seal": row.seal,
            "sealed_at": row.created_at.isoformat() if row.created_at else None,
            "note": ("Seal verified: the record is unchanged since it "
                     "was sealed. Tamper-evidence only — not a legal "
                     "signature." if valid else
                     "SEAL MISMATCH: this record does not match its "
                     "seal. It may have been altered after sealing.")}
