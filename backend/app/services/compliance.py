"""AI Thesis Compliance Assistant — rule engine.

Checks a synopsis/thesis draft (plain text) against configurable rules.
The 10 default rules encode the BASR General Instructions
GU-BASR/109/26 (19 Nov 2026) as *configurable* rules: each carries a
rule_code, version and source_ref, and admins may edit/deactivate them.
A check returns Pass / Warning / Fail / Not Applicable / Not Configured.

The score is an INFORMATIONAL indicator only — it is never an official
approval. A final human verification stage is required (see
ComplianceCheck.human_verified in models.py).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

RESULT_PASS = "pass"
RESULT_WARNING = "warning"
RESULT_FAIL = "fail"
RESULT_NA = "not_applicable"
RESULT_NOT_CONFIGURED = "not_configured"


@dataclass
class RuleResult:
    rule_id: str
    rule_description: str
    result: str
    evidence: str = ""
    explanation: str = ""
    recommendation: str = ""
    rule_version: int = 1


@dataclass
class ComplianceRuleDef:
    rule_id: str
    description: str
    version: int = 1
    source_ref: str = "GU-BASR/109/26"
    is_active: bool = True
    is_approved: bool = True


DEFAULT_RULES: list[ComplianceRuleDef] = [
    ComplianceRuleDef("BASR-01", "Abstract is contextualised — opens with the local problem/context, not a bare 'this study was conducted'."),
    ComplianceRuleDef("BASR-02", "Keywords present — abstract carries a Keywords line."),
    ComplianceRuleDef("BASR-03", "Supervisory committee named on the title page (supervisor, co-supervisor, member)."),
    ComplianceRuleDef("BASR-04", "Future tense in abstract & methods — a synopsis proposes work ('will be collected', not 'was collected')."),
    ComplianceRuleDef("BASR-05", "Capitalised title; scientific names italicised (e.g. *Triticum aestivum*)."),
    ComplianceRuleDef("BASR-06", "Contemporary references — newest reference is recent (within the last 4 years of the draft year)."),
    ComplianceRuleDef("BASR-07", "Standard abstract layout — single ABSTRACT heading, before INTRODUCTION."),
    ComplianceRuleDef("BASR-08", "Single References heading — 'References' OR 'Literature Cited', never both."),
    ComplianceRuleDef("BASR-09", "Supervisor verifies citations — signed verification present; every in-text citation appears in the reference list."),
    ComplianceRuleDef("BASR-10", "Departmental approval for 1.5-year exit pathway, when claimed."),
]

# --- helpers ---------------------------------------------------------------
_PAST = re.compile(r"\b(was|were)\s+(conducted|collected|analysed|analyzed|taken|recorded|compared|found|examined)\b", re.I)
_FUTURE = re.compile(r"\bwill\s+(be|examine|collect|analyse|analyze|investigate)\b", re.I)
_CITE = re.compile(r"\(([A-Z][A-Za-z]+),\s*(\d{4})\)")
_REF_ENTRY = re.compile(r"^([A-Z][A-Za-z]+),[^\n]*\((\d{4})\)", re.M)
_YEAR = re.compile(r"\((?:19|20)\d{2}\)")


def _abstract(text: str) -> str:
    m = re.search(r"abstract\s*\n([\s\S]*?)(\n\s*\n|introduction|keywords)", text, re.I)
    return m.group(1) if m else ""


def _reference_section(text: str) -> str:
    parts = re.split(r"^\s*(references|literature cited)\s*$", text, flags=re.I | re.M)
    return parts[-1] if len(parts) > 1 else ""


def _check_rule(rule_id: str, text: str) -> RuleResult:
    def res(result, evidence, explanation, recommendation=""):
        rule = next(r for r in DEFAULT_RULES if r.rule_id == rule_id)
        return RuleResult(rule_id, rule.description, result, evidence, explanation, recommendation, rule.version)

    if rule_id == "BASR-01":
        a = _abstract(text)
        if re.search(r"Dera Ghazi Khan|South Punjab|Pakistan|where|threaten|problem", a, re.I):
            return res(RESULT_PASS, "Context found in the abstract opening.", "Abstract opens with local context.")
        return res(RESULT_FAIL, "Abstract opening lacks local context.", "Abstract starts without context.", "Say where the problem occurs and why it matters there.")
    if rule_id == "BASR-02":
        return res(RESULT_PASS, "Keywords line found.", "Keywords present.") if re.search(r"keywords\s*:", text, re.I) else res(
            RESULT_FAIL, "No Keywords line.", "No 'Keywords:' line after the abstract.", "Add a Keywords line after the abstract.")
    if rule_id == "BASR-03":
        return res(RESULT_PASS, "Supervisory committee listed.", "Committee named.") if re.search(r"supervisory committee", text, re.I) else res(
            RESULT_FAIL, "No supervisory committee on title page.", "Title page names no committee.", "List supervisor, co-supervisor and member on the title page.")
    if rule_id == "BASR-04":
        past = _PAST.findall(text)
        fut = _FUTURE.findall(text)
        if past:
            return res(RESULT_FAIL, f"{len(past)} past-tense phrase(s).", "Past tense used in a synopsis.", "Rewrite in future tense ('will be collected').")
        if fut:
            return res(RESULT_PASS, f"{len(fut)} future-tense phrase(s).", "Future tense used.")
        return res(RESULT_WARNING, "No clear future-tense phrasing.", "Tense unclear.", "Use future tense for proposed work.")
    if rule_id == "BASR-05":
        first = text.strip().split("\n")[0] if text.strip() else ""
        caps = bool(first) and first[0].isupper() and bool(re.search(r"[A-Z][a-z]+\s+[A-Z]", first))
        ital = "*" in first
        if caps and ital:
            return res(RESULT_PASS, "Title capitalised; scientific name italicised.", "Title formatting OK.")
        if not caps and not ital:
            return res(RESULT_FAIL, "Title lower-case; scientific name not italicised.", "Title formatting fails both parts.", "Capitalise the title and italicise scientific names.")
        return res(RESULT_WARNING, "Title partly formatted.", "One of capitalisation / italics is missing.", "Fix the missing part.")
    if rule_id == "BASR-06":
        years = [int(y[1:5]) for y in _YEAR.findall(text)]
        if not years:
            return res(RESULT_WARNING, "No dated references found.", "Cannot judge currency.", "Add dated references.")
        newest = max(years)
        if newest >= 2022:
            return res(RESULT_PASS, f"Newest reference is {newest}.", "References are contemporary.")
        return res(RESULT_FAIL, f"Newest reference is {newest}.", "References are dated.", "Add recent literature.")
    if rule_id == "BASR-07":
        ai = re.search(r"^\s*abstract\s*$", text, re.I | re.M)
        ii = re.search(r"^\s*introduction\s*$", text, re.I | re.M)
        if not ai:
            return res(RESULT_FAIL, "No ABSTRACT heading.", "Abstract heading missing.", "Add an ABSTRACT heading before the introduction.")
        if ii and ai.start() > ii.start():
            return res(RESULT_FAIL, "Abstract appears after introduction.", "Layout is non-standard.", "Move ABSTRACT before INTRODUCTION.")
        return res(RESULT_PASS, "ABSTRACT before INTRODUCTION.", "Layout OK.")
    if rule_id == "BASR-08":
        r = bool(re.search(r"^\s*references\s*$", text, re.I | re.M))
        li = bool(re.search(r"^\s*literature cited\s*$", text, re.I | re.M))
        if r and li:
            return res(RESULT_FAIL, "Both headings present.", "Two reference headings.", "Keep exactly one: 'References' or 'Literature Cited'.")
        if r or li:
            return res(RESULT_PASS, "Single reference heading.", "Heading OK.")
        return res(RESULT_FAIL, "No reference heading.", "No References heading.", "Add a References heading.")
    if rule_id == "BASR-09":
        verified = bool(re.search(r"supervisor verification", text, re.I))
        cited = {f"{m.group(1)} {m.group(2)}" for m in _CITE.finditer(text)}
        listed = {f"{m.group(1)} {m.group(2)}" for m in _REF_ENTRY.finditer(_reference_section(text))}
        missing = sorted(cited - listed)
        if missing:
            return res(RESULT_FAIL, f"Cited but missing: {', '.join(missing)}.", "In-text citations missing from the list.", "Add the missing entries or correct the citations.")
        if not verified:
            return res(RESULT_WARNING, "Citations match; verification statement missing.", "Supervisor verification absent.", "Add the supervisor's signed citation-verification statement.")
        return res(RESULT_PASS, "Verification present; all citations listed.", "Citations verified.")
    if rule_id == "BASR-10":
        if not re.search(r"1\.5-year exit", text, re.I):
            return res(RESULT_NA, "No 1.5-year exit pathway claimed.", "Rule not triggered.")
        if re.search(r"approved by the Department|approval letter", text, re.I):
            return res(RESULT_PASS, "Departmental approval stated.", "Exit-pathway approval present.")
        return res(RESULT_FAIL, "Exit pathway claimed without departmental approval.", "Approval missing.", "Attach the departmental approval letter / reference.")
    raise ValueError(f"Unknown rule {rule_id}")


def run_compliance_check(text: str, rules: list[ComplianceRuleDef] | None = None,
                         doc_meta: dict | None = None) -> dict:
    """Run all active rules over `text`. `doc_meta` (optional) carries
    structural evidence the plain text cannot show — keys: has_toc,
    has_chapters, has_page_numbers, has_declarations, has_annexures,
    file_format, title, required_sections. Missing keys -> Not Configured,
    never invented."""
    rules = rules if rules is not None else DEFAULT_RULES
    results: list[RuleResult] = []
    for rule in rules:
        if not rule.is_active:
            results.append(RuleResult(rule.rule_id, rule.description, RESULT_NOT_CONFIGURED,
                                      "", "Rule is deactivated.", "", rule.version))
            continue
        if not rule.is_approved:
            results.append(RuleResult(rule.rule_id, rule.description, RESULT_NOT_CONFIGURED,
                                      "", "Rule is not yet approved by an authorized officer.", "", rule.version))
            continue
        results.append(_check_rule(rule.rule_id, text))
    # Structural checks from document metadata (not from text).
    if doc_meta is not None:
        for key, label in [
            ("has_toc", "Table of contents present"),
            ("has_chapters", "Chapter headings present"),
            ("has_page_numbers", "Page numbering present"),
            ("has_declarations", "Required declaration pages present"),
            ("has_annexures", "Required annexures present"),
        ]:
            if key not in doc_meta:
                results.append(RuleResult(f"STRUCT-{key.upper()}", label, RESULT_NOT_CONFIGURED,
                                          "", "No evidence supplied for this check.", ""))
            elif doc_meta[key]:
                results.append(RuleResult(f"STRUCT-{key.upper()}", label, RESULT_PASS, "Evidence supplied.", "Present."))
            else:
                results.append(RuleResult(f"STRUCT-{key.upper()}", label, RESULT_FAIL, "Evidence supplied: absent.", "Missing.", f"Add {label.lower()}."))
        fmt = doc_meta.get("file_format")
        if fmt is None:
            results.append(RuleResult("STRUCT-FORMAT", "File format compliance (PDF/DOCX)", RESULT_NOT_CONFIGURED, "", "File format not supplied.", ""))
        elif fmt.lower() in ("pdf", "docx"):
            results.append(RuleResult("STRUCT-FORMAT", "File format compliance (PDF/DOCX)", RESULT_PASS, f"Format: {fmt}.", "Accepted format."))
        else:
            results.append(RuleResult("STRUCT-FORMAT", "File format compliance (PDF/DOCX)", RESULT_FAIL, f"Format: {fmt}.", "Format not accepted.", "Submit as PDF or DOCX."))
    scored = [r for r in results if r.result in (RESULT_PASS, RESULT_FAIL, RESULT_WARNING)]
    passed = sum(1 for r in scored if r.result == RESULT_PASS)
    score = round((passed / len(scored) * 100)) if scored else 0
    return {
        "results": [r.__dict__ for r in results],
        "score_percent": score,
        "passed": passed,
        "failed": sum(1 for r in scored if r.result == RESULT_FAIL),
        "warnings": sum(1 for r in scored if r.result == RESULT_WARNING),
        "not_configured": sum(1 for r in results if r.result == RESULT_NOT_CONFIGURED),
        "score_note": "Informational indicator only — not an official approval. Human verification is required.",
    }
