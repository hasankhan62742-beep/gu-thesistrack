"""Compliance rule engine: BASR 10 rules on the flawed vs corrected
drafts from the demo (fictional text)."""
from app.services.compliance import run_compliance_check, DEFAULT_RULES

FLAWED = """drought tolerance in wheat under canal water shortage
By: Sara Demo (fictional student)

ABSTRACT
This study was conducted to examine wheat. Data were collected from fields and the results were analysed. The study found that drought reduced yield.

INTRODUCTION
Wheat is important. Previous research (Khan, 2019) showed losses. This synopsis is submitted under the 1.5-year exit pathway.

METHODS
Samples were taken from three sites. Measurements were recorded weekly and were compared between treatments.

References
Ahmed, R. (1998). Wheat in Punjab. Old Journal, 2(1), 10-15.
Smith, J. (2005). Drought basics. Farm Press.

Literature Cited
Ahmed, R. (1998). Wheat in Punjab. Old Journal, 2(1), 10-15.
"""

FIXED = """Drought Tolerance in *Triticum aestivum* under Canal-Water Shortage in Dera Ghazi Khan
By: Sara Demo (fictional student)
Supervisory Committee: Dr. A. Demo (Supervisor), Dr. G. Demo (Co-supervisor), Dr. H. Demo (Member)

ABSTRACT
In Dera Ghazi Khan, where canal-water shortage now threatens wheat yields across South Punjab, this study will examine drought tolerance in *Triticum aestivum*. Data will be collected from three field sites and will be analysed to identify tolerant lines for local farmers.
Keywords: drought tolerance; Triticum aestivum; canal water; Dera Ghazi Khan; wheat yield

INTRODUCTION
Wheat is a staple crop of South Punjab. Previous research (Khan, 2024) showed measurable yield losses under water shortage. This synopsis is submitted under the 1.5-year exit pathway, approved by the Departmental Board — approval letter No. DEMO/2026/14 attached.

METHODS
Samples will be taken from three sites. Measurements will be recorded weekly and will be compared between treatments.

Supervisor verification: I verify that every citation in this synopsis has been checked against its source. — Dr. A. Demo (Supervisor)

References
Khan, S. (2024). Wheat yield losses under canal-water shortage in South Punjab. Journal of Arid Agriculture, 11(2), 44-52.
Ahmed, R. (2023). Drought screening in Triticum aestivum. Pakistan Journal of Botany, 55(4), 1201-1209.
"""


def _by_id(result):
    return {r["rule_id"]: r for r in result["results"]}


def test_ten_basr_rules_defined():
    assert len(DEFAULT_RULES) == 10
    assert all(r.source_ref == "GU-BASR/109/26" for r in DEFAULT_RULES)


def test_flawed_draft_fails_multiple_rules():
    out = run_compliance_check(FLAWED)
    by = _by_id(out)
    assert by["BASR-01"]["result"] == "fail"      # no context
    assert by["BASR-02"]["result"] == "fail"      # no keywords
    assert by["BASR-03"]["result"] == "fail"      # no committee
    assert by["BASR-04"]["result"] == "fail"      # past tense
    assert by["BASR-06"]["result"] == "fail"      # newest ref 2005
    assert by["BASR-08"]["result"] == "fail"      # both headings
    assert by["BASR-10"]["result"] == "fail"      # exit pathway, no approval
    assert out["failed"] >= 5
    assert "not an official approval" in out["score_note"].lower() or "Informational" in out["score_note"]


def test_corrected_draft_passes_all_ten():
    out = run_compliance_check(FIXED)
    by = _by_id(out)
    assert out["failed"] == 0, {k: v["result"] for k, v in by.items()}
    assert out["passed"] == 10
    assert out["score_percent"] == 100


def test_rule_10_not_applicable_without_exit_pathway():
    out = run_compliance_check("ABSTRACT\nIn Pakistan, this study will examine wheat.\nKeywords: wheat\n")
    assert _by_id(out)["BASR-10"]["result"] == "not_applicable"


def test_deactivated_rule_is_not_configured_not_invented():
    from dataclasses import replace
    rules = [replace(r, is_active=False) if r.rule_id == "BASR-02" else r for r in DEFAULT_RULES]
    out = run_compliance_check(FIXED, rules=rules)
    assert _by_id(out)["BASR-02"]["result"] == "not_configured"


def test_structural_meta_missing_is_not_configured():
    out = run_compliance_check(FIXED, doc_meta={})
    structs = [r for r in out["results"] if r["rule_id"].startswith("STRUCT-")]
    assert structs and all(r["result"] == "not_configured" for r in structs)


def test_structural_meta_present_and_format():
    out = run_compliance_check(FIXED, doc_meta={"has_toc": True, "has_page_numbers": False, "file_format": "pdf"})
    by = {r["rule_id"]: r for r in out["results"]}
    assert by["STRUCT-HAS_TOC"]["result"] == "pass"
    assert by["STRUCT-HAS_PAGE_NUMBERS"]["result"] == "fail"
    assert by["STRUCT-FORMAT"]["result"] == "pass"
