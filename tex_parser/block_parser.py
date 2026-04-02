from __future__ import annotations

import re
from typing import Iterable

from .models import Block, ParseWarning, SourceSpan

SECTION_CMD_TO_LEVEL = {
    "section": 1,
    "subsection": 2,
    "subsubsection": 3,
    "paragraph": 4,
}

SECTION_RE = re.compile(r"^\\(section|subsection|subsubsection|paragraph)\*?\{(.+?)\}\s*(.*)$")
BEGIN_ENV_RE = re.compile(r"^\\begin\{([a-zA-Z*]+)\}(?:\[[^\]]*\])?\s*$")
END_ENV_RE = re.compile(r"^\\end\{([a-zA-Z*]+)\}\s*$")
INCLUDE_GRAPHICS_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
CITE_RE = re.compile(r"\\cite[a-zA-Z*]*\{([^}]+)\}")

EQUATION_ENVS = {
    "equation",
    "equation*",
    "align",
    "align*",
    "gather",
    "gather*",
    "multline",
    "multline*",
}
KNOWN_ENVS = EQUATION_ENVS | {
    "figure",
    "figure*",
    "teaserfigure",
    "table",
    "table*",
    "theorem",
    "lemma",
    "proof",
    "abstract",
    "itemize",
    "enumerate",
}

FIGURE_ENVS = {"figure", "figure*", "teaserfigure"}
TABLE_ENVS = {"table", "table*"}


def _extract_env_body(latex: str, env: str) -> str:
    lines = latex.splitlines()
    if len(lines) < 2:
        return ""
    if lines[0].strip().startswith(f"\\begin{{{env}}}") and lines[-1].strip() == f"\\end{{{env}}}":
        return "\n".join(lines[1:-1]).strip()
    return latex


def _extract_command_argument(latex: str, command: str) -> str | None:
    marker = f"\\{command}"
    start = latex.find(marker)
    if start < 0:
        return None

    brace_start = latex.find("{", start + len(marker))
    if brace_start < 0:
        return None

    depth = 0
    for idx in range(brace_start, len(latex)):
        ch = latex[idx]
        if ch == "{" and (idx == 0 or latex[idx - 1] != "\\"):
            depth += 1
        elif ch == "}" and (idx == 0 or latex[idx - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return latex[brace_start + 1 : idx].strip()
    return None


def _extract_citation_keys(text: str) -> list[str]:
    keys: list[str] = []
    seen: set[str] = set()
    for match in CITE_RE.finditer(text):
        for key in match.group(1).split(","):
            citation_key = key.strip()
            if citation_key and citation_key not in seen:
                seen.add(citation_key)
                keys.append(citation_key)
    return keys


def _section_path(section_stack: list[tuple[int, str]]) -> list[str]:
    return [title for _, title in section_stack]


def _attach_context(block: Block, section_stack: list[tuple[int, str]], raw_text: str | None = None) -> Block:
    block.section_path = _section_path(section_stack)
    block.raw_text = raw_text if raw_text is not None else (block.latex or block.text or None)
    citations = _extract_citation_keys(block.raw_text or "")
    if not citations and block.latex:
        citations = _extract_citation_keys(block.latex)
    block.citations = citations
    return block


def _strip_comment(line: str) -> str:
    escaped = False
    for i, ch in enumerate(line):
        if ch == "\\":
            # A backslash escapes only the immediately following character.
            escaped = True
            continue
        if ch == "%" and not escaped:
            return line[:i]
        # Any non-backslash character (including '%') clears the escape state.
        escaped = False
    return line


def _new_id(counter: list[int]) -> str:
    counter[0] += 1
    return f"b{counter[0]:05d}"


def _flush_paragraph(
    blocks: list[Block],
    counter: list[int],
    paragraph_lines: list[str],
    start_line: int,
    end_line: int,
    section_stack: list[tuple[int, str]],
) -> None:
    if not paragraph_lines:
        return
    text = "\n".join(paragraph_lines).strip()
    if not text:
        paragraph_lines.clear()
        return
    blocks.append(
        _attach_context(
            Block(
            id=_new_id(counter),
            type="paragraph",
            text=text,
            source_span=SourceSpan(file="merged.tex", start_line=start_line, end_line=end_line),
            ),
            section_stack,
            raw_text=text,
        )
    )
    paragraph_lines.clear()


def _make_env_block(
    env: str,
    latex_lines: Iterable[str],
    counter: list[int],
    start_line: int,
    end_line: int,
    warnings: list[ParseWarning],
    section_stack: list[tuple[int, str]],
) -> Block:
    latex = "\n".join(latex_lines)
    span = SourceSpan(file="merged.tex", start_line=start_line, end_line=end_line)

    if env in EQUATION_ENVS:
        return _attach_context(
            Block(
            id=_new_id(counter),
            type="equation",
            latex=latex,
            equation_format=env,
            text="",
            source_span=span,
            ),
            section_stack,
            raw_text=latex,
        )

    if env in FIGURE_ENVS:
        cap = _extract_command_argument(latex, "caption")
        img = INCLUDE_GRAPHICS_RE.search(latex)
        return _attach_context(
            Block(
            id=_new_id(counter),
            type="figure",
            latex=latex,
            caption=(cap or ""),
            asset_path=(img.group(1).strip() if img else None),
            text="",
            source_span=span,
            ),
            section_stack,
            raw_text=latex,
        )

    if env in TABLE_ENVS:
        cap = _extract_command_argument(latex, "caption")
        return _attach_context(
            Block(
            id=_new_id(counter),
            type="table",
            latex=latex,
            caption=(cap or ""),
            text="",
            source_span=span,
            ),
            section_stack,
            raw_text=latex,
        )

    if env == "abstract":
        body = _extract_env_body(latex, env)
        return _attach_context(
            Block(
            id=_new_id(counter),
            type="abstract",
            text=body,
            latex=latex,
            source_span=span,
            ),
            section_stack,
            raw_text=latex,
        )

    if env in KNOWN_ENVS:
        return _attach_context(
            Block(
            id=_new_id(counter),
            type="environment",
            metadata={"name": env},
            latex=latex,
            text="",
            source_span=span,
            ),
            section_stack,
            raw_text=latex,
        )

    warnings.append(
        ParseWarning(
            code="UNKNOWN_ENVIRONMENT",
            message=f"Unknown environment preserved as raw latex: {env}",
            file="merged.tex",
        )
    )
    return _attach_context(
        Block(
        id=_new_id(counter),
        type="raw_latex",
        metadata={"name": env},
        latex=latex,
        text="",
        source_span=span,
        ),
        section_stack,
        raw_text=latex,
    )


def parse_blocks(tex_content: str) -> tuple[list[Block], list[ParseWarning]]:
    lines = tex_content.splitlines()
    blocks: list[Block] = []
    warnings: list[ParseWarning] = []
    counter = [0]

    paragraph_lines: list[str] = []
    paragraph_start = 1

    in_env = False
    env_name = ""
    env_start_line = 1
    env_lines: list[str] = []

    in_math = False
    math_start_line = 1
    math_lines: list[str] = []
    in_document = False
    section_stack: list[tuple[int, str]] = []

    for idx, raw in enumerate(lines, start=1):
        line = _strip_comment(raw).rstrip()
        stripped = line.strip()

        if stripped == "\\begin{document}":
            in_document = True
            _flush_paragraph(blocks, counter, paragraph_lines, paragraph_start, idx - 1, section_stack)
            continue

        if stripped == "\\end{document}":
            _flush_paragraph(blocks, counter, paragraph_lines, paragraph_start, idx - 1, section_stack)
            break

        if not in_document:
            continue

        if in_env:
            env_lines.append(line)
            end_match = END_ENV_RE.match(stripped)
            if end_match and end_match.group(1) == env_name:
                blocks.append(
                    _make_env_block(
                        env_name,
                        env_lines,
                        counter,
                        env_start_line,
                        idx,
                        warnings,
                        section_stack,
                    )
                )
                in_env = False
                env_name = ""
                env_lines = []
            continue

        if in_math:
            math_lines.append(line)
            if stripped.endswith("$$") or stripped == "\\]":
                blocks.append(
                    _attach_context(
                        Block(
                            id=_new_id(counter),
                            type="equation",
                            latex="\n".join(math_lines),
                            equation_format="display",
                            text="",
                            source_span=SourceSpan(file="merged.tex", start_line=math_start_line, end_line=idx),
                        ),
                        section_stack,
                        raw_text="\n".join(math_lines),
                    )
                )
                in_math = False
                math_lines = []
            continue

        section_match = SECTION_RE.match(stripped)
        if section_match:
            _flush_paragraph(blocks, counter, paragraph_lines, paragraph_start, idx - 1, section_stack)
            cmd, title, remainder = section_match.group(1), section_match.group(2).strip(), section_match.group(3).strip()
            level = SECTION_CMD_TO_LEVEL[cmd]
            while section_stack and section_stack[-1][0] >= level:
                section_stack.pop()
            blocks.append(
                _attach_context(
                    Block(
                    id=_new_id(counter),
                    type="section",
                    level=level,
                    title=title,
                    text=title,
                    source_span=SourceSpan(file="merged.tex", start_line=idx, end_line=idx),
                    ),
                    section_stack,
                    raw_text=line,
                )
            )
            section_stack.append((level, title))
            if remainder:
                blocks.append(
                    _attach_context(
                        Block(
                            id=_new_id(counter),
                            type="paragraph",
                            text=remainder,
                            source_span=SourceSpan(file="merged.tex", start_line=idx, end_line=idx),
                        ),
                        section_stack,
                        raw_text=remainder,
                    )
                )
            continue

        begin_match = BEGIN_ENV_RE.match(stripped)
        if begin_match:
            _flush_paragraph(blocks, counter, paragraph_lines, paragraph_start, idx - 1, section_stack)
            in_env = True
            env_name = begin_match.group(1)
            env_start_line = idx
            env_lines = [line]
            continue

        if stripped.startswith("$$") or stripped.startswith("\\["):
            _flush_paragraph(blocks, counter, paragraph_lines, paragraph_start, idx - 1, section_stack)
            in_math = True
            math_start_line = idx
            math_lines = [line]
            if stripped.startswith("\\[") and "\\]" in stripped and stripped != "\\[":
                blocks.append(
                    _attach_context(
                        Block(
                            id=_new_id(counter),
                            type="equation",
                            latex=line,
                            equation_format="display",
                            text="",
                            source_span=SourceSpan(file="merged.tex", start_line=idx, end_line=idx),
                        ),
                        section_stack,
                        raw_text=line,
                    )
                )
                in_math = False
                math_lines = []
            if (stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 2) or (
                stripped.startswith("$$") and stripped.count("$$") > 1
            ):
                blocks.append(
                    _attach_context(
                        Block(
                            id=_new_id(counter),
                            type="equation",
                            latex=line,
                            equation_format="display",
                            text="",
                            source_span=SourceSpan(file="merged.tex", start_line=idx, end_line=idx),
                        ),
                        section_stack,
                        raw_text=line,
                    )
                )
                in_math = False
                math_lines = []
            continue

        if not stripped:
            _flush_paragraph(blocks, counter, paragraph_lines, paragraph_start, idx - 1, section_stack)
            paragraph_start = idx + 1
            continue

        cite = CITE_RE.search(stripped)
        if cite and stripped == cite.group(0):
            _flush_paragraph(blocks, counter, paragraph_lines, paragraph_start, idx - 1, section_stack)
            blocks.append(
                _attach_context(
                    Block(
                        id=_new_id(counter),
                        type="citation",
                        text=cite.group(1),
                        metadata={"raw": stripped},
                        source_span=SourceSpan(file="merged.tex", start_line=idx, end_line=idx),
                    ),
                    section_stack,
                    raw_text=stripped,
                )
            )
            continue

        if not paragraph_lines:
            paragraph_start = idx
        paragraph_lines.append(line)

    _flush_paragraph(blocks, counter, paragraph_lines, paragraph_start, len(lines), section_stack)

    if in_env:
        warnings.append(
            ParseWarning(
                code="UNCLOSED_ENVIRONMENT",
                message=f"Environment not closed: {env_name}",
                file="merged.tex",
            )
        )
        blocks.append(
            _attach_context(
                Block(
                id=_new_id(counter),
                type="raw_latex",
                latex="\n".join(env_lines),
                metadata={"name": env_name},
                text="",
                source_span=SourceSpan(file="merged.tex", start_line=env_start_line, end_line=len(lines)),
                ),
                section_stack,
                raw_text="\n".join(env_lines),
            )
        )

    if in_math:
        warnings.append(
            ParseWarning(
                code="UNCLOSED_MATH_BLOCK",
                message="Display math block not closed",
                file="merged.tex",
            )
        )
        blocks.append(
            _attach_context(
                Block(
                id=_new_id(counter),
                type="equation",
                latex="\n".join(math_lines),
                equation_format="display",
                text="",
                source_span=SourceSpan(file="merged.tex", start_line=math_start_line, end_line=len(lines)),
                ),
                section_stack,
                raw_text="\n".join(math_lines),
            )
        )

    return blocks, warnings
