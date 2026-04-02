from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import re


@dataclass
class SourceSpan:
    file: str
    start_line: int
    end_line: int


@dataclass
class Block:
    id: str
    type: str
    text: str = ""
    raw_text: str | None = None
    level: int | None = None
    title: str | None = None
    latex: str | None = None
    equation_format: str | None = None
    asset_path: str | None = None
    caption: str | None = None
    citations: list[str] = field(default_factory=list)
    section_path: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    source_span: SourceSpan | None = None

    def to_dict(self, citation_index: dict[str, int] | None = None) -> dict[str, Any]:
        cleaned_text = _normalize_block_text(self, citation_index or {})
        data = {
            "id": self.id,
            "type": self.type,
            "text": cleaned_text,
        }
        if self.metadata:
            data["metadata"] = self.metadata
        if self.raw_text is not None:
            data["raw_text"] = self.raw_text
        if self.level is not None:
            data["level"] = self.level
        if self.title is not None:
            data["title"] = self.title
        if self.latex is not None:
            data["latex"] = self.latex
        if self.equation_format is not None:
            data["equation_format"] = self.equation_format
        if self.asset_path is not None:
            data["asset_path"] = self.asset_path
        if self.caption is not None:
            data["caption"] = self.caption
        if self.citations:
            data["citations"] = self.citations
        if self.section_path:
            data["section_path"] = self.section_path
        if self.source_span is not None:
            data["source_span"] = {
                "file": self.source_span.file,
                "start_line": self.source_span.start_line,
                "end_line": self.source_span.end_line,
            }
        return data


_CITE_COMMAND_RE = re.compile(
    r"\\cite[a-zA-Z*]*\{((?:[^{}]|\\\{|\\\})*)(?<!\\)\}"
)
_INLINE_COMMANDS = [
    (re.compile(r"\\url\{([^}]*)\}"), r"<\1>"),
    (re.compile(r"\\textbf\{([^}]*)\}"), r"\1"),
    (re.compile(r"\\emph\{([^}]*)\}"), r"\1"),
    (re.compile(r"\\textit\{([^}]*)\}"), r"\1"),
    (re.compile(r"\\footnote\{([^}]*)\}"), r" (Footnote: \1)"),
    (re.compile(r"\\label\{([^}]*)\}"), ""),
    (re.compile(r"\\vspace\{[^}]*\}"), ""),
    (re.compile(r"\\hspace\{[^}]*\}"), ""),
    (re.compile(r"\\maketitle\b"), ""),
    (re.compile(r"\\ccsdesc\[[^\]]*\]\{[^}]*\}"), ""),
]


def _replace_citations(text: str, citation_index: dict[str, int]) -> str:
    def replace(match: re.Match[str]) -> str:
        keys = [key.strip() for key in match.group(1).split(",") if key.strip()]
        if not keys:
            return ""
        numbers: list[str] = []
        for key in keys:
            number = citation_index.get(key)
            numbers.append(str(number) if number is not None else key)
        return "[" + ", ".join(numbers) + "]"

    return _CITE_COMMAND_RE.sub(replace, text)


def _strip_wrapping_command(text: str, command: str) -> str:
    prefix = f"\\{command}{{"
    if not text.startswith(prefix):
        return text

    depth = 0
    for index in range(len(prefix) - 1, len(text)):
        ch = text[index]
        if ch == "{" and (index == 0 or text[index - 1] != "\\"):
            depth += 1
        elif ch == "}" and (index == 0 or text[index - 1] != "\\"):
            depth -= 1
            if depth == 0:
                inner = text[len(prefix):index]
                suffix = text[index + 1 :].strip()
                return (inner + (" " + suffix if suffix else "")).strip()
    return text


def _normalize_block_text(block: Block, citation_index: dict[str, int]) -> str:
    if block.type == "raw_latex" and block.metadata.get("name") in {"comment", "CCSXML"}:
        return ""

    source = block.text or block.title or block.caption or block.latex or block.raw_text or ""
    text = source.strip()

    if block.type == "section" and block.title:
        text = block.title.strip()
    elif block.type == "equation" and block.latex:
        text = block.latex.strip()
        text = re.sub(r"^\\begin\{[^}]+\}\s*", "", text)
        text = re.sub(r"\\end\{[^}]+\}\s*$", "", text)
        text = re.sub(r"^\\\[\s*", "", text)
        text = re.sub(r"\s*\\\]$", "", text)
        text = re.sub(r"^\$\$\s*", "", text)
        text = re.sub(r"\s*\$\$$", "", text)
    elif block.type in {"figure", "table"} and block.caption:
        text = block.caption.strip()

    text = _strip_wrapping_command(text, "paragraph")
    text = _replace_citations(text, citation_index)

    for pattern, replacement in _INLINE_COMMANDS:
        text = pattern.sub(replacement, text)

    text = text.replace("\\~", " ")
    text = text.replace("\\\\", "\n")
    text = text.replace("~", " ")
    text = re.sub(r"\\(?:small|normalsize|large|Large|footnotesize|scriptsize|tiny)\b", "", text)
    text = re.sub(r"\\(?:begin|end)\{[^}]+\}", "", text)
    text = re.sub(r"\\[a-zA-Z@]+\*?(?:\[[^\]]*\])?", "", text)
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


@dataclass
class ParseWarning:
    code: str
    message: str
    file: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = {"code": self.code, "message": self.message}
        if self.file is not None:
            data["file"] = self.file
        return data


@dataclass
class ParseResult:
    blocks: list[Block]
    warnings: list[ParseWarning]
    assets: list[dict[str, str]]
    metadata: dict[str, Any] = field(default_factory=dict)
