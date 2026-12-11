"""Research integrity: bibliography parsing, DOI extraction,
duplicate / uncited / missing-reference flags. No misconduct finding
is ever made automatically; similarity requires an institutional
provider integration (see docs)."""
from fastapi import APIRouter, Depends
from ..auth import CurrentUser, get_current_user
from .. import schemas
from ..services import integrity as integ

router = APIRouter(prefix="/integrity", tags=["integrity"])

@router.post("/analyze")
def analyze(body: schemas.IntegrityRunRequest, user: CurrentUser = Depends(get_current_user)):
    return integ.analyze_integrity(body.body_text, body.reference_text)

@router.post("/similarity-reports")
def record_similarity_report(case_id: str, provider: str, similarity_percent: float,
                             report_date: str, user: CurrentUser = Depends(get_current_user)):
    # Record only — the score comes from the provider's uploaded report,
    # never from this system. No provider integration is live in DEMO mode.
    return {"case_id": case_id, "provider": provider, "similarity_percent": similarity_percent,
            "report_date": report_date, "status": "recorded",
            "note": "Similarity score recorded from an uploaded provider report; it does not determine plagiarism."}
