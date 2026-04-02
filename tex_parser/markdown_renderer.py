from __future__ import annotations

import re
from pathlib import Path

from .models import ParseResult


CITATION_RE = re.compile(r"\[@([^\]]+)\]")


def _latex_fence(text: str) -> str:
    return f"```latex\n{text.strip()}\n```"


def _math_block(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("\\["):
        stripped = stripped[2:].strip()
    if stripped.endswith("\\]"):
        stripped = stripped[:-2].strip()
    if stripped.startswith("$$"):
        stripped = stripped[2:].strip()
    if stripped.endswith("$$"):
        stripped = stripped[:-2].strip()
    return f"$$\n{stripped}\n$$"


def _normalize_inline_tex(text: str) -> str:
    out = text
    replacements = [
        (r"\\~", " "),
        (r"\\\\", "\\n"),
        (r"\\url\{([^}]*)\}", r"<\1>"),
        (r"\\textbf\{([^}]*)\}", r"**\1**"),
        (r"\\emph\{([^}]*)\}", r"*\1*"),
        (r"\\textit\{([^}]*)\}", r"*\1*"),
        (r"\{\\em\s+([^}]*)\}", r"*\1*"),
        (r"\{\\tt\s+([^}]*)\}", r"`\1`"),
        (r"\\cite[tp]?\{([^}]*)\}", r"[@\1]"),
        (r"\\ref\{([^}]*)\}", r"\1"),
        (r"\\footnote\{([^}]*)\}", r" (Footnote: \1)"),
        (r"\\label\{([^}]*)\}", ""),
        (r"\\vspace\{[^}]*\}", ""),
        (r"\\hspace\{[^}]*\}", ""),
    ]
    for pattern, repl in replacements:
        out = re.sub(pattern, repl, out)

    # Remove remaining formatting-only commands while preserving content.
    out = re.sub(r"\\(?:small|normalsize|large|Large|footnotesize)\b", "", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def _assign_citation_numbers(text: str, citation_map: dict[str, int], ordered_keys: list[str]) -> str:
    def replace(match: re.Match[str]) -> str:
        raw = match.group(1)
        keys = [key.strip() for key in raw.split(",") if key.strip()]
        numbers: list[str] = []
        for key in keys:
            if key not in citation_map:
                citation_map[key] = len(citation_map) + 1
                ordered_keys.append(key)
            numbers.append(str(citation_map[key]))
        return "[" + ", ".join(numbers) + "]"

    return CITATION_RE.sub(replace, text)


def render_markdown(result: ParseResult) -> str:
    lines: list[str] = []
    title = result.metadata.get("title")
    body_started = False
    citation_map: dict[str, int] = {}
    ordered_citations: list[str] = []
    if title:
        lines.extend([f"# {title}", ""])

    for block in result.blocks:
        if block.type == "section":
            body_started = True
            level = max(2, min(6, (block.level or 1) + 1))
            heading = _assign_citation_numbers(_normalize_inline_tex(block.title or block.text), citation_map, ordered_citations)
            lines.extend([f"{'#' * level} {heading}", ""])
            continue

        if block.type == "abstract":
            abstract_text = _assign_citation_numbers(_normalize_inline_tex(block.text), citation_map, ordered_citations)
            lines.extend(["## Abstract", "", abstract_text, ""])
            continue

        if block.type == "paragraph":
            paragraph_text = (block.text or "").strip()
            if paragraph_text == "\\maketitle":
                continue
            if not body_started and paragraph_text.startswith("\\"):
                continue
            lines.extend([_assign_citation_numbers(_normalize_inline_tex(block.text), citation_map, ordered_citations), ""])
            continue

        if block.type == "equation":
            lines.extend([_math_block(block.latex or ""), ""])
            continue

        if block.type == "figure":
            alt = _normalize_inline_tex((block.caption or "Figure").strip() or "Figure")
            if block.asset_path:
                lines.append(f"![{alt}]({block.asset_path})")
            else:
                lines.append(_latex_fence(block.latex or ""))
            if block.caption:
                caption_text = _assign_citation_numbers(_normalize_inline_tex(block.caption.strip()), citation_map, ordered_citations)
                lines.append(f"*{caption_text}*")
            lines.append("")
            continue

        if block.type == "table":
            if block.caption:
                caption_text = _assign_citation_numbers(_normalize_inline_tex(block.caption.strip()), citation_map, ordered_citations)
                lines.append(f"*{caption_text}*")
            lines.extend([_latex_fence(block.latex or ""), ""])
            continue

        if block.type == "citation":
            citation_text = _assign_citation_numbers(_normalize_inline_tex(block.metadata.get('raw', block.text)), citation_map, ordered_citations)
            lines.extend([f"[Citation] {citation_text}", ""])
            continue

        env_name = block.metadata.get("name", "")
        if block.type == "raw_latex" and env_name in {"comment", "CCSXML"}:
            continue

        fallback = block.latex or _normalize_inline_tex(block.text)
        lines.extend([_latex_fence(_assign_citation_numbers(fallback, citation_map, ordered_citations)), ""])

    if ordered_citations:
        lines.extend(["## References", ""])
        bibliography = result.metadata.get("bibliography", {})
        for index, key in enumerate(ordered_citations, start=1):
            entry = bibliography.get(key, key)
            lines.append(f"[{index}] {entry}")

    return "\n".join(lines).strip() + "\n"


def write_markdown(result: ParseResult, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_markdown(result), encoding="utf-8")
