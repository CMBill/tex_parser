from __future__ import annotations

import re
from dataclasses import dataclass


# Match a bibliography key that appears in a comment line followed by `{key}`.
# Expected .bbl pattern (simplified):
#     % some comment (e.g., citation key)
#     {actualBibTeXKey}
# The newline after '%' is optional to be tolerant of minor format variations.
# We assume keys do not contain closing braces (`}`), which is standard for BibTeX.
KEY_RE = re.compile(r"%.*(?:\r?\n)?\s*\{([^}]*)\}", re.MULTILINE)


@dataclass
class BibliographyEntry:
    key: str
    text: str


def _clean_bbl_text(text: str) -> str:
    cleaned = text
    substitutions = [
        (r"\\bibfield\{[^}]+\}\{", ""),
        (r"\\bibinfo\{[^}]+\}\{", ""),
        (r"\\showarticletitle\{", ""),
        (r"\\emph\{", ""),
        (r"\\textit\{", ""),
        (r"\\newblock", " "),
        (r"\\natexlab\{[^}]*\}", ""),
        (r"\\mbox\{\.\}", "."),
        (r"\\mbox\{\}", ""),
        (r"\\&", "&"),
        (r"\\showeprint\[[^\]]*\][^\s]*", ""),
        (r"\\show[A-Za-z]+[^\s]*", ""),
        (r"\\endthebibliography", ""),
        (r"\\begin\{thebibliography\}\{[^}]*\}", ""),
        (r"~", " "),
    ]
    for pattern, replacement in substitutions:
        cleaned = re.sub(pattern, replacement, cleaned, flags=re.S)

    cleaned = cleaned.replace("{and}", "and")
    cleaned = re.sub(r"[{}]", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if cleaned and not cleaned.endswith("."):
        cleaned += "."
    return cleaned


def parse_bibliography(bbl_text: str) -> list[BibliographyEntry]:
    entries: list[BibliographyEntry] = []
    for block in bbl_text.split("\\bibitem[")[1:]:
        key_match = KEY_RE.search(block)
        if not key_match:
            continue
        key = key_match.group(1).strip()
        body = block[key_match.end() :].strip()
        cleaned = _clean_bbl_text(body)
        entries.append(BibliographyEntry(key=key, text=cleaned))
    return entries


def bibliography_map(bbl_text: str) -> dict[str, str]:
    return {entry.key: entry.text for entry in parse_bibliography(bbl_text)}
