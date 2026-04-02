from __future__ import annotations

import re
from pathlib import Path

INCLUDE_PATTERN = re.compile(r"\\(?:input|include)\{([^}]+)\}")


class IncludeCycleError(RuntimeError):
    pass


def _resolve_include_path(base: Path, include_ref: str) -> Path:
    candidate = (base / include_ref).resolve()
    if candidate.suffix:
        return candidate
    with_ext = candidate.with_suffix(".tex")
    return with_ext


def resolve_tex(main_file: Path) -> tuple[str, list[str], dict[str, tuple[int, int]]]:
    visited: set[Path] = set()
    ordered_files: list[str] = []
    source_spans: dict[str, tuple[int, int]] = {}
    lines: list[str] = []

    def _walk(path: Path) -> None:
        path = path.resolve()
        if path in visited:
            return
        visited.add(path)

        if not path.exists():
            raise FileNotFoundError(f"Included file not found: {path}")

        start = len(lines) + 1
        content = path.read_text(encoding="utf-8", errors="ignore")
        for line in content.splitlines():
            match = INCLUDE_PATTERN.search(line)
            if not match:
                lines.append(line)
                continue
            include_ref = match.group(1).strip()
            include_path = _resolve_include_path(path.parent, include_ref)
            if include_path == path:
                raise IncludeCycleError(f"Self include detected: {path}")
            _walk(include_path)
        end = len(lines)
        source_spans[str(path)] = (start, end)
        ordered_files.append(str(path))

    _walk(main_file)
    return "\n".join(lines), ordered_files, source_spans
