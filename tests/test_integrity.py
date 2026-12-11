"""Integrity: bibliography parsing, DOI extraction, duplicates,
uncited / missing references, self-citation concentration."""
from app.services.integrity import (
    analyze_integrity, extract_dois, parse_bibliography, in_text_citations,
)

REFS = """Khan, S. (2024). Wheat yield losses under canal-water shortage in South Punjab. Journal of Arid Agriculture, 11(2), 44-52. https://doi.org/10.1234/demo.2024.001
Ahmed, R. (2023). Drought screening in Triticum aestivum. Pakistan Journal of Botany, 55(4), 1201-1209.
Khan, S. (2024). Wheat yield losses under canal-water shortage in South Punjab. Journal of Arid Agriculture, 11(2), 44-52.
Demo, A. (2020). Old methods. Demo Journal, 1(1), 1-5.
"""

BODY = """Yield losses were reported (Khan, 2024) and screening confirmed it (Ahmed, 2023).
A claim with no reference entry appears here (Missing, 2021)."""


def test_parse_bibliography_fields_and_doi():
    cites = parse_bibliography(REFS)
    assert len(cites) == 4
    first = cites[0]
    assert first.authors.startswith("Khan")
    assert first.year == 2024
    assert "Wheat yield" in first.title
    assert first.doi == "10.1234/demo.2024.001"
    assert first.missing_fields == []


def test_duplicate_detected():
    cites = parse_bibliography(REFS)
    assert sum(1 for c in cites if c.is_duplicate) == 2  # both copies flagged


def test_doi_extraction():
    assert extract_dois(REFS) == ["10.1234/demo.2024.001"]


def test_in_text_citations_parsed():
    assert len(in_text_citations(BODY)) == 3


def test_analyze_flags_missing_uncited_and_duplicate():
    out = analyze_integrity(BODY, REFS)
    types = {f["type"] for f in out["flags"]}
    assert "cited_but_missing" in types      # (Missing, 2021)
    assert "uncited_reference" in types      # Demo (2020) never cited
    assert "duplicate_reference" in types
    assert out["citations_parsed"] == 4
    assert out["duplicates"] == 2


def test_doi_flag_is_unverified_not_authentic():
    out = analyze_integrity(BODY, REFS)
    doi_flags = [f for f in out["flags"] if f["type"] == "doi_unverified"]
    assert doi_flags and "NOT verified" in doi_flags[0]["message"]


def test_self_citation_concentration_flagged():
    body = " ".join(["(Demo, 2021)"] * 4 + ["(Khan, 2024)"])
    refs = "Demo, A. (2021). Demo work. Demo Journal, 1(1), 1-5.\nKhan, S. (2024). Wheat. Journal, 1(1), 1-5.\n"
    out = analyze_integrity(body, refs)
    assert any(f["type"] == "self_citation_concentration" for f in out["flags"])


def test_empty_references_gives_no_crash():
    out = analyze_integrity("Some text (Khan, 2024).", "")
    assert out["citations_parsed"] == 0
    assert any(f["type"] == "cited_but_missing" for f in out["flags"])
