// Integrity engine — TypeScript mirror of backend/app/services/integrity.py
// Flags are pre-submission assistance only — never misconduct findings.
// DOI verification needs a configured metadata service (e.g. Crossref);
// without one, DOIs are reported UNVERIFIED, never authentic.
export interface Citation {
  raw: string; authors: string; year: number | null; title: string;
  journal: string; doi: string | null; missingFields: string[]; isDuplicate: boolean;
}
export interface IntegrityFlag { severity: "fix_first" | "check" | "info"; type: string; message: string; detail: string; }
export interface IntegrityReport {
  citationsParsed: number; inTextCitations: number; doisFound: string[];
  duplicates: number; flags: IntegrityFlag[];
  note: string;
}

const DOI_RE = /10\.\d{4,9}\/[^\s,;\)]+/gi;
const IN_TEXT_RE = /\(([A-Z][A-Za-z]+(?:\s+et al\.)?),\s*(\d{4})([a-z]?)\)/g;
const REF_LINE_RE = /^\s*([A-Z][A-Za-z ,.&'-]+?)\s*\((\d{4})\)\.\s*([^.]+)\.\s*(.*)$/;

function normalizeTitle(t: string): string {
  return t.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

export function parseBibliography(referenceText: string): Citation[] {
  const citations: Citation[] = [];
  const seen = new Map<string, Citation>();
  for (const rawLine of referenceText.split("\n")) {
    const line = rawLine.trim();
    if (!line) continue;
    const m = line.match(REF_LINE_RE);
    const doiM = line.match(DOI_RE);
    const doi = doiM ? doiM[0].replace(/\.$/, "") : null;
    let c: Citation;
    if (m) {
      const rest = m[4] ?? "";
      c = { raw: line, authors: m[1].trim(), year: parseInt(m[2], 10), title: m[3].trim(), journal: rest.split(",")[0].trim(), doi, missingFields: [], isDuplicate: false };
    } else {
      c = { raw: line, authors: "", year: null, title: "", journal: "", doi, missingFields: [], isDuplicate: false };
    }
    const missing: string[] = [];
    if (!c.authors) missing.push("authors");
    if (c.year === null) missing.push("year");
    if (!c.title) missing.push("title");
    if (!c.journal) missing.push("journal");
    c.missingFields = missing;
    const key = c.title ? normalizeTitle(c.title) : normalizeTitle(c.raw);
    if (seen.has(key)) {
      c.isDuplicate = true;
      seen.get(key)!.isDuplicate = true;
    } else seen.set(key, c);
    citations.push(c);
  }
  return citations;
}

export function extractDois(text: string): string[] {
  return [...new Set([...text.matchAll(DOI_RE)].map((m) => m[0].replace(/\.$/, "")))].sort();
}

export function inTextCitations(text: string): { author: string; year: number; suffix: string; raw: string }[] {
  return [...text.matchAll(IN_TEXT_RE)].map((m) => ({ author: m[1], year: parseInt(m[2], 10), suffix: m[3], raw: m[0] }));
}

export function analyzeIntegrity(bodyText: string, referenceText: string): IntegrityReport {
  const citations = parseBibliography(referenceText);
  const cited = inTextCitations(bodyText);
  const flags: IntegrityFlag[] = [];
  const listedKeys = new Set(citations.filter((c) => c.year).map((c) => `${c.authors.split(",")[0].trim()}|${c.year}`));
  for (const cit of cited) {
    if (!listedKeys.has(`${cit.author}|${cit.year}`))
      flags.push({ severity: "fix_first", type: "cited_but_missing", message: `(${cit.author}, ${cit.year}) appears in the text with no entry in the reference list.`, detail: cit.raw });
  }
  const citedKeys = new Set(cited.map((c) => `${c.author}|${c.year}`));
  for (const c of citations) {
    if (c.year && !citedKeys.has(`${c.authors.split(",")[0].trim()}|${c.year}`))
      flags.push({ severity: "check", type: "uncited_reference", message: `Bibliography entry not cited in the text: ${c.authors} (${c.year}).`, detail: c.raw.slice(0, 120) });
  }
  for (const c of citations) {
    if (c.isDuplicate) flags.push({ severity: "fix_first", type: "duplicate_reference", message: `Duplicate reference detected: ${c.title || c.raw.slice(0, 80)}`, detail: c.raw.slice(0, 120) });
    if (c.missingFields.length) flags.push({ severity: "check", type: "missing_fields", message: `Reference is missing: ${c.missingFields.join(", ")} — ${c.raw.slice(0, 80)}`, detail: c.raw.slice(0, 120) });
    if (c.doi) flags.push({ severity: "info", type: "doi_unverified", message: `DOI ${c.doi} found — NOT verified (no metadata service configured). A DOI alone does not prove authenticity.`, detail: c.raw.slice(0, 120) });
  }
  if (cited.length) {
    const counts = new Map<string, number>();
    for (const c of cited) counts.set(c.author, (counts.get(c.author) ?? 0) + 1);
    let top = ""; let topN = 0;
    counts.forEach((n, a) => { if (n > topN) { topN = n; top = a; } });
    const share = topN / cited.length;
    if (share >= 0.6 && cited.length >= 4)
      flags.push({ severity: "check", type: "self_citation_concentration", message: `${Math.round(share * 100)}% of in-text citations are to ${top}. Keep only self-citations the argument genuinely needs.`, detail: `${topN} of ${cited.length} citations` });
  }
  return {
    citationsParsed: citations.length,
    inTextCitations: cited.length,
    doisFound: extractDois(referenceText),
    duplicates: citations.filter((c) => c.isDuplicate).length,
    flags,
    note: "Pre-submission assistance only. Flags are not misconduct findings; a human reviewer decides.",
  };
}

export const INTEGRITY_BODY_SAMPLE = `Wheat yields fall sharply when canal water is short (Khan, 2024). Farmers in South Punjab report the same pattern (Ahmed, 2023), and a recent trial agrees (Khan, 2024). An uncited claim in the text cites (Raza, 2021), which has no bibliography entry.`;
export const INTEGRITY_REFS_SAMPLE = `Khan, A. (2024). Wheat under water stress in South Punjab. Journal of Botany, 15(2), 10-21. https://doi.org/10.1234/demo.2024.001
Khan, A. (2024). Wheat under water stress in South Punjab. Journal of Botany, 15(2), 10-21. https://doi.org/10.1234/demo.2024.001
Ahmed, B. (2023). Drought and crop yield. Plant Science, 11(1), 44-52.
A reference line with no author or year at all
Malik, S. (2020). Soil moisture in arid zones. Soil Research, 9(3), 30-41.`;
