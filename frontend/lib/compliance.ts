// Compliance engine — TypeScript mirror of backend/app/services/compliance.py
// Rules BASR-01..10 encode BASR General Instructions GU-BASR/109/26 (19 Nov 2026).
// Score is INFORMATIONAL only — never an official approval. Human verification required.
import { COMPLIANCE_RULES } from "./catalog";

export type ComplianceResultValue = "pass" | "warning" | "fail" | "not_applicable" | "not_configured";
export interface RuleResult {
  ruleId: string; description: string; result: ComplianceResultValue;
  evidence: string; explanation: string; recommendation: string; version: number;
}
export interface ComplianceReport {
  results: RuleResult[]; scorePercent: number; passed: number; failed: number;
  warnings: number; notConfigured: number;
  scoreNote: string;
}
export interface DocMeta {
  hasToc?: boolean; hasChapters?: boolean; hasPageNumbers?: boolean;
  hasDeclarations?: boolean; hasAnnexures?: boolean; fileFormat?: string;
}

const PAST = /\b(was|were)\s+(conducted|collected|analysed|analyzed|taken|recorded|compared|found|examined)\b/i;
const FUTURE = /\bwill\s+(be|examine|collect|analyse|analyze|investigate)\b/i;
const CITE = /\(([A-Z][A-Za-z]+),\s*(\d{4})\)/g;
const REF_ENTRY = /^([A-Z][A-Za-z]+),[^\n]*\((\d{4})\)/gm;
const YEAR = /\((?:19|20)\d{2}\)/g;

function abstractOf(text: string): string {
  const m = text.match(/abstract\s*\n([\s\S]*?)(\n\s*\n|introduction|keywords)/i);
  return m ? m[1] : "";
}
function referenceSection(text: string): string {
  const parts = text.split(/^\s*(references|literature cited)\s*$/im);
  return parts.length > 1 ? parts[parts.length - 1] : "";
}

export const RULE_DESCRIPTIONS: Record<string, string> = {
  "BASR-01": "Abstract is contextualised — opens with the local problem/context, not a bare 'this study was conducted'.",
  "BASR-02": "Keywords present — abstract carries a Keywords line.",
  "BASR-03": "Supervisory committee named on the title page (supervisor, co-supervisor, member).",
  "BASR-04": "Future tense in abstract & methods — a synopsis proposes work ('will be collected', not 'was collected').",
  "BASR-05": "Capitalised title; scientific names italicised (e.g. *Triticum aestivum*).",
  "BASR-06": "Contemporary references — newest reference is recent (within the last 4 years of the draft year).",
  "BASR-07": "Standard abstract layout — single ABSTRACT heading, before INTRODUCTION.",
  "BASR-08": "Single References heading — 'References' OR 'Literature Cited', never both.",
  "BASR-09": "Supervisor verifies citations — signed verification present; every in-text citation appears in the reference list.",
  "BASR-10": "Departmental approval for 1.5-year exit pathway, when claimed.",
};

function checkRule(ruleId: string, text: string, version: number): RuleResult {
  const desc = RULE_DESCRIPTIONS[ruleId] ?? ruleId;
  const res = (result: ComplianceResultValue, evidence: string, explanation: string, recommendation = ""): RuleResult =>
    ({ ruleId, description: desc, result, evidence, explanation, recommendation, version });
  switch (ruleId) {
    case "BASR-01": {
      const a = abstractOf(text);
      if (/Dera Ghazi Khan|South Punjab|Pakistan|where|threaten|problem/i.test(a))
        return res("pass", "Context found in the abstract opening.", "Abstract opens with local context.");
      return res("fail", "Abstract opening lacks local context.", "Abstract starts without context.", "Say where the problem occurs and why it matters there.");
    }
    case "BASR-02":
      return /keywords\s*:/i.test(text)
        ? res("pass", "Keywords line found.", "Keywords present.")
        : res("fail", "No Keywords line.", "No 'Keywords:' line after the abstract.", "Add a Keywords line after the abstract.");
    case "BASR-03":
      return /supervisory committee/i.test(text)
        ? res("pass", "Supervisory committee listed.", "Committee named.")
        : res("fail", "No supervisory committee on title page.", "Title page names no committee.", "List supervisor, co-supervisor and member on the title page.");
    case "BASR-04": {
      const past = text.match(new RegExp(PAST.source, "gi")) ?? [];
      const fut = text.match(new RegExp(FUTURE.source, "gi")) ?? [];
      if (past.length) return res("fail", `${past.length} past-tense phrase(s).`, "Past tense used in a synopsis.", "Rewrite in future tense ('will be collected').");
      if (fut.length) return res("pass", `${fut.length} future-tense phrase(s).`, "Future tense used.");
      return res("warning", "No clear future-tense phrasing.", "Tense unclear.", "Use future tense for proposed work.");
    }
    case "BASR-05": {
      const first = text.trim().split("\n")[0] ?? "";
      const caps = !!first && first[0] === first[0].toUpperCase() && /[A-Z][a-z]+\s+[A-Z]/.test(first);
      const ital = first.includes("*");
      if (caps && ital) return res("pass", "Title capitalised; scientific name italicised.", "Title formatting OK.");
      if (!caps && !ital) return res("fail", "Title lower-case; scientific name not italicised.", "Title formatting fails both parts.", "Capitalise the title and italicise scientific names.");
      return res("warning", "Title partly formatted.", "One of capitalisation / italics is missing.", "Fix the missing part.");
    }
    case "BASR-06": {
      const years = [...text.matchAll(YEAR)].map((m) => parseInt(m[0].slice(1, 5), 10));
      if (!years.length) return res("warning", "No dated references found.", "Cannot judge currency.", "Add dated references.");
      const newest = Math.max(...years);
      if (newest >= 2022) return res("pass", `Newest reference is ${newest}.`, "References are contemporary.");
      return res("fail", `Newest reference is ${newest}.`, "References are dated.", "Add recent literature.");
    }
    case "BASR-07": {
      const ai = text.match(/^\s*abstract\s*$/im);
      const ii = text.match(/^\s*introduction\s*$/im);
      if (!ai) return res("fail", "No ABSTRACT heading.", "Abstract heading missing.", "Add an ABSTRACT heading before the introduction.");
      if (ii && ai.index! > ii.index!) return res("fail", "Abstract appears after introduction.", "Layout is non-standard.", "Move ABSTRACT before INTRODUCTION.");
      return res("pass", "ABSTRACT before INTRODUCTION.", "Layout OK.");
    }
    case "BASR-08": {
      const r = /^\s*references\s*$/im.test(text);
      const li = /^\s*literature cited\s*$/im.test(text);
      if (r && li) return res("fail", "Both headings present.", "Two reference headings.", "Keep exactly one: 'References' or 'Literature Cited'.");
      if (r || li) return res("pass", "Single reference heading.", "Heading OK.");
      return res("fail", "No reference heading.", "No References heading.", "Add a References heading.");
    }
    case "BASR-09": {
      const verified = /supervisor verification/i.test(text);
      const cited = new Set([...text.matchAll(CITE)].map((m) => `${m[1]} ${m[2]}`));
      const listed = new Set([...referenceSection(text).matchAll(REF_ENTRY)].map((m) => `${m[1]} ${m[2]}`));
      const missing = [...cited].filter((c) => !listed.has(c)).sort();
      if (missing.length) return res("fail", `Cited but missing: ${missing.join(", ")}.`, "In-text citations missing from the list.", "Add the missing entries or correct the citations.");
      if (!verified) return res("warning", "Citations match; verification statement missing.", "Supervisor verification absent.", "Add the supervisor's signed citation-verification statement.");
      return res("pass", "Verification present; all citations listed.", "Citations verified.");
    }
    case "BASR-10": {
      if (!/1\.5-year exit/i.test(text)) return res("not_applicable", "No 1.5-year exit pathway claimed.", "Rule not triggered.");
      if (/approved by the Department|approval letter/i.test(text)) return res("pass", "Departmental approval stated.", "Exit-pathway approval present.");
      return res("fail", "Exit pathway claimed without departmental approval.", "Approval missing.", "Attach the departmental approval letter / reference.");
    }
    default:
      return res("not_configured", "", "Unknown rule.");
  }
}

export function runComplianceCheck(
  text: string,
  activeRules: { code: string; version: number; isActive: boolean; isApproved: boolean }[] = COMPLIANCE_RULES.map((r) => ({ code: r.code, version: r.version, isActive: r.isActive, isApproved: r.isApproved })),
  docMeta?: DocMeta | null
): ComplianceReport {
  const results: RuleResult[] = [];
  for (const rule of activeRules) {
    if (!rule.isActive) {
      results.push({ ruleId: rule.code, description: RULE_DESCRIPTIONS[rule.code] ?? rule.code, result: "not_configured", evidence: "", explanation: "Rule is deactivated.", recommendation: "", version: rule.version });
      continue;
    }
    if (!rule.isApproved) {
      results.push({ ruleId: rule.code, description: RULE_DESCRIPTIONS[rule.code] ?? rule.code, result: "not_configured", evidence: "", explanation: "Rule is not yet approved by an authorized officer.", recommendation: "", version: rule.version });
      continue;
    }
    results.push(checkRule(rule.code, text, rule.version));
  }
  if (docMeta) {
    const struct: [keyof DocMeta, string][] = [
      ["hasToc", "Table of contents present"],
      ["hasChapters", "Chapter headings present"],
      ["hasPageNumbers", "Page numbering present"],
      ["hasDeclarations", "Required declaration pages present"],
      ["hasAnnexures", "Required annexures present"],
    ];
    for (const [key, label] of struct) {
      const v = docMeta[key];
      if (v === undefined) results.push({ ruleId: `STRUCT-${key.toUpperCase()}`, description: label, result: "not_configured", evidence: "", explanation: "No evidence supplied for this check.", recommendation: "", version: 1 });
      else if (v) results.push({ ruleId: `STRUCT-${key.toUpperCase()}`, description: label, result: "pass", evidence: "Evidence supplied.", explanation: "Present.", recommendation: "", version: 1 });
      else results.push({ ruleId: `STRUCT-${key.toUpperCase()}`, description: label, result: "fail", evidence: "Evidence supplied: absent.", explanation: "Missing.", recommendation: `Add ${label.toLowerCase()}.`, version: 1 });
    }
    const fmt = docMeta.fileFormat;
    if (fmt === undefined) results.push({ ruleId: "STRUCT-FORMAT", description: "File format compliance (PDF/DOCX)", result: "not_configured", evidence: "", explanation: "File format not supplied.", recommendation: "", version: 1 });
    else if (["pdf", "docx"].includes(fmt.toLowerCase())) results.push({ ruleId: "STRUCT-FORMAT", description: "File format compliance (PDF/DOCX)", result: "pass", evidence: `Format: ${fmt}.`, explanation: "Accepted format.", recommendation: "", version: 1 });
    else results.push({ ruleId: "STRUCT-FORMAT", description: "File format compliance (PDF/DOCX)", result: "fail", evidence: `Format: ${fmt}.`, explanation: "Format not accepted.", recommendation: "Submit as PDF or DOCX.", version: 1 });
  }
  const scored = results.filter((r) => ["pass", "fail", "warning"].includes(r.result));
  const passed = scored.filter((r) => r.result === "pass").length;
  return {
    results,
    scorePercent: scored.length ? Math.round((passed / scored.length) * 100) : 0,
    passed,
    failed: scored.filter((r) => r.result === "fail").length,
    warnings: scored.filter((r) => r.result === "warning").length,
    notConfigured: results.filter((r) => r.result === "not_configured").length,
    scoreNote: "Informational indicator only — not an official approval. Human verification is required.",
  };
}

export const FLAWED_SAMPLE = `drought tolerance in wheat
Supervisory Committee: not listed

ABSTRACT
This study was conducted to check wheat under water shortage. Data was collected in 2019 and results were compared.
The abstract does not say where the problem occurs.

INTRODUCTION
Wheat is important. (Khan, 2019) and (Ahmed, 2018) are cited.

METHODS
Samples were taken and analysed in the field.

References
Khan, A. (2019). Wheat under stress. Journal of Botany, 12(1), 1-9.
Ahmed, B. (2018). Drought and crops. Plant Science, 8(2), 44-52.

Literature Cited
Khan, A. (2019). Wheat under stress. Journal of Botany, 12(1), 1-9.
`;

export const CORRECTED_SAMPLE = `Drought Tolerance in *Triticum aestivum* under Canal-Water Shortage in South Punjab
Supervisory Committee: Dr. B. Demo (Supervisor), Dr. A. Demo (Co-Supervisor), Dr. C. Demo (Member)

ABSTRACT
In Dera Ghazi Khan, South Punjab, Pakistan, canal-water shortage threatens wheat production for smallholder farmers. This study will examine how drought-tolerant wheat varieties perform under reduced irrigation, so that farmers in the region can choose varieties that survive dry seasons.

Keywords: drought tolerance, Triticum aestivum, canal water, South Punjab

INTRODUCTION
Wheat is the staple crop of South Punjab. (Khan, 2024) and (Ahmed, 2023) report yield losses under water shortage.

METHODS
Soil samples will be collected from trial plots in Dera Ghazi Khan and will be analysed for moisture retention. Yield will be compared across varieties.

Supervisor verification: I verify that every in-text citation appears in the reference list. — Dr. B. Demo

References
Khan, A. (2024). Wheat under water stress in South Punjab. Journal of Botany, 15(2), 10-21. https://doi.org/10.1234/demo.2024.001
Ahmed, B. (2023). Drought and crop yield. Plant Science, 11(1), 44-52. https://doi.org/10.1234/demo.2023.002
`;
