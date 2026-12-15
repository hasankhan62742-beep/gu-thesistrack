"""Every workflow required-document key must be satisfiable: either an
uploadable Document Center category or a recorded system record.
Regression: stage 20 evaluation_report had no upload option (15 Dec 2026).
"""
from app.routers.documents import ALLOWED_CATEGORIES
from app.services import workflow as wf
from app.services.transitions import _DOC_CATEGORY

RECORD_KEYS = {"basr_decision", "progress_report", "evaluation_report", "viva_result"}
NON_BLOCKING = {"topic_proposal", "recommendation_letter"}


def test_all_required_doc_keys_have_upload_category_or_record():
    keys = {k for s in wf.DEFAULT_STAGES for k in s.required_documents}
    for key in keys:
        assert key in RECORD_KEYS | NON_BLOCKING or _DOC_CATEGORY.get(key) in ALLOWED_CATEGORIES, key


def test_evaluation_and_viva_uploadable():
    for cat in ("evaluation_report", "viva_result", "topic_proposal",
                "recommendation_letter", "progress_report", "corrected_thesis"):
        assert cat in ALLOWED_CATEGORIES
    for cat in ("evaluation_report", "viva_result", "progress_report", "corrected_thesis"):
        assert _DOC_CATEGORY[cat] == cat
