"""Research Integrity & Citation Assistant.

Parses bibliography entries, extracts DOI/title/author/year/journal,
detects missing fields, duplicates, uncited bibliography entries and
in-text citations with no matching reference. Flags are *assistance*
for a human reviewer — a flag is never a misconduct finding, and a
similarity percentage never automatically determines plagiarism.
DOI verification is adapter-based: without a configured metadata
service (e.g. Crossref) DOIs are reported as unverified, never as
authentic solely because a DOI exists.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

DOI_RE = re.compile(r"10\.\d{4,9}/[^\s,;\)]+", re.I)
IN_TEXT_RE = re.compile(r"\(([A-Z][A-Za-z]+(?:\s+et al\.)?),\s*(\d{4})([a-z]?)\)")
# "Author, A. (2024). Title. Journal, 11(2), 44-52. https://doi.org/..."
REF_LINE_RE = re.compile(
    r"^\s*(?P<authors>[A-Z][A-Za-z ,.&'-]+?)\s*\((?P<year>\d{4})\)\.\s*(?P<title>[^.]+)\.\s*(?P<rest>.*)$"
)


@dataclass
class Citation:
    raw: str
    authors: str = ""
    year: int | None = None
    title: str = ""
    journal: str = ""
    doi: str | None = None
    missing_fields: list[str] = field(default_factory=list)
    is_duplicate: bool = False


def normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def parse_bibliography(reference_text: str) -> list[Citation]:
    citations: list[Citation] = []
    seen: dict[str, Citation] = {}
    for line in reference_text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = REF_LINE_RE.match(line)
        doi_m = DOI_RE.search(line)
        doi = doi_m.group(0).rstrip(".") if doi_m else None
        if m:
            rest = m.group("rest")
            journal = rest.split(",")[0].strip() if rest else ""
            c = Citation(raw=line, authors=m.group("authors").strip(),
                         year=int(m.group("year")), title=m.group("title").strip(),
                         journal=journal, doi=doi)
        else:
            c = Citation(raw=line, doi=doi)
        missing = []
        if not c.authors:
            missing.append("authors")
        if c.year is None:
            missing.append("year")
        if not c.title:
            missing.append("title")
        if not c.journal:
            missing.append("journal")
        c.missing_fields = missing
        key = normalize_title(c.title) if c.title else normalize_title(c.raw)
        if key in seen:
            c.is_duplicate = True
            seen[key].is_duplicate = True
        else:
            seen[key] = c
        citations.append(c)
    return citations


def extract_dois(text: str) -> list[str]:
    return sorted({m.group(0).rstrip(".") for m in DOI_RE.finditer(text)})


def in_text_citations(text: str) -> list[dict]:
    out = []
    for m in IN_TEXT_RE.finditer(text):
        out.append({"author": m.group(1), "year": int(m.group(2)), "suffix": m.group(3),
                    "raw": m.group(0)})
    return out


def analyze_integrity(body_text: str, reference_text: str) -> dict:
    """Return flags a student/supervisor can act on before submission."""
    citations = parse_bibliography(reference_text)
    cited = in_text_citations(body_text)
    flags: list[dict] = []

    # In-text citations with no matching bibliography entry.
    listed_keys = {(c.authors.split(",")[0].strip(), c.year) for c in citations if c.year}
    for cit in cited:
        if (cit["author"], cit["year"]) not in listed_keys:
            flags.append({"severity": "fix_first", "type": "cited_but_missing",
                          "message": f"({cit['author']}, {cit['year']}) appears in the text with no entry in the reference list.",
                          "detail": cit["raw"]})

    # Bibliography entries never cited in the text.
    cited_keys = {(c["author"], c["year"]) for c in cited}
    for c in citations:
        if c.year and (c.authors.split(",")[0].strip(), c.year) not in cited_keys:
            flags.append({"severity": "check", "type": "uncited_reference",
                          "message": f"Bibliography entry not cited in the text: {c.authors} ({c.year}).",
                          "detail": c.raw[:120]})

    for c in citations:
        if c.is_duplicate:
            flags.append({"severity": "fix_first", "type": "duplicate_reference",
                          "message": f"Duplicate reference detected: {c.title or c.raw[:80]}",
                          "detail": c.raw[:120]})
        if c.missing_fields:
            flags.append({"severity": "check", "type": "missing_fields",
                          "message": f"Reference is missing: {', '.join(c.missing_fields)} — {c.raw[:80]}",
                          "detail": c.raw[:120]})
        if c.doi:
            flags.append({"severity": "info", "type": "doi_unverified",
                          "message": f"DOI {c.doi} found — NOT verified (no metadata service configured). A DOI alone does not prove authenticity.",
                          "detail": c.raw[:120]})

    # Self-citation concentration (heuristic, informational only).
    if cited:
        authors = [c["author"] for c in cited]
        top = max(set(authors), key=authors.count)
        share = authors.count(top) / len(cited)
        if share >= 0.6 and len(cited) >= 4:
            flags.append({"severity": "check", "type": "self_citation_concentration",
                          "message": f"{round(share*100)}% of in-text citations are to {top}. Keep only self-citations the argument genuinely needs.",
                          "detail": f"{authors.count(top)} of {len(cited)} citations"})

    return {
        "citations_parsed": len(citations),
        "in_text_citations": len(cited),
        "dois_found": extract_dois(reference_text),
        "duplicates": sum(1 for c in citations if c.is_duplicate),
        "flags": flags,
        "note": "Pre-submission assistance only. Flags are not misconduct findings; a human reviewer decides.",
    }
