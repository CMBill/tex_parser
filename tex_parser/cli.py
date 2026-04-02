from __future__ import annotations

import argparse
import logging
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .archive_loader import ArchiveError, extract_archive, find_main_tex
from .asset_manager import copy_assets
from .block_parser import parse_blocks
from .bibliography import bibliography_map
from .include_resolver import IncludeCycleError, resolve_tex
from .json_writer import write_json
from .markdown_renderer import write_markdown
from .models import ParseResult

LOGGER = logging.getLogger("tex_parser")


TITLE_RE = re.compile(r"\\title(?:\[[^\]]*\])?\{(.+?)\}", re.DOTALL)


def _extract_title(blocks: list, tex_content: str) -> str | None:
    match = TITLE_RE.search(tex_content)
    if match:
        return " ".join(match.group(1).replace("\\\\", " ").split())

    for block in blocks:
        if block.type == "section" and block.level == 1:
            return block.title
    return None


def _find_bibliography_file(work_dir: Path, main_file: Path) -> Path | None:
    preferred = main_file.with_suffix(".bbl")
    if preferred.exists():
        return preferred

    stem_matches = sorted(work_dir.rglob(f"{main_file.stem}.bbl"))
    if stem_matches:
        return stem_matches[0]

    any_bbl = sorted(work_dir.rglob("*.bbl"))
    return any_bbl[0] if any_bbl else None


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Convert TeX paper archive into structured JSON and Markdown"
    )
    parser.add_argument("input_archive", help="Path to input zip/tar archive")
    parser.add_argument("-o", "--output-dir", default="output", help="Output directory")
    parser.add_argument("--main-tex", default=None, help="Optional path to main TeX file inside archive")
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level",
    )
    return parser


def run_conversion(input_archive: Path, output_dir: Path, main_tex: str | None = None) -> ParseResult:
    with tempfile.TemporaryDirectory(prefix="tex_parser_") as tmp:
        work_dir = Path(tmp) / "extracted"
        extract_archive(input_archive, work_dir)
        main_file = find_main_tex(work_dir, preferred=main_tex)
        merged_tex, source_files, _spans = resolve_tex(main_file)
        blocks, warnings = parse_blocks(merged_tex)
        bbl_file = _find_bibliography_file(work_dir, main_file)
        bibliography = bibliography_map(bbl_file.read_text(encoding="utf-8", errors="ignore")) if bbl_file else {}
        citation_order: list[str] = []
        citation_seen: set[str] = set()
        for block in blocks:
            for citation_key in getattr(block, "citations", []):
                if citation_key not in citation_seen:
                    citation_seen.add(citation_key)
                    citation_order.append(citation_key)
        references = [
            {
                "number": index,
                "key": citation_key,
                "text": bibliography.get(citation_key, citation_key),
            }
            for index, citation_key in enumerate(citation_order, start=1)
        ]
        citation_index = {entry["key"]: entry["number"] for entry in references}

        assets_dir = output_dir / "assets"
        if assets_dir.exists():
            shutil.rmtree(assets_dir)

        assets, asset_warnings = copy_assets(blocks, work_dir, output_dir)
        warnings.extend(asset_warnings)

        metadata = {
            "input_archive": str(input_archive.resolve()),
            "main_tex": str(main_file),
            "source_files": source_files,
            "bibliography_source": str(bbl_file) if bbl_file else None,
            "bibliography": bibliography,
            "citation_order": citation_order,
            "citation_index": citation_index,
            "references": references,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "title": _extract_title(blocks, merged_tex),
            "format_version": "1.0",
        }

        result = ParseResult(
            blocks=blocks,
            warnings=warnings,
            assets=assets,
            metadata=metadata,
        )

        write_json(result, output_dir / "output.json")
        write_markdown(result, output_dir / "output.md")
        return result


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(level=getattr(logging, args.log_level), format="%(levelname)s: %(message)s")

    input_archive = Path(args.input_archive)
    output_dir = Path(args.output_dir)

    if not input_archive.exists():
        LOGGER.error("Input archive not found: %s", input_archive)
        return 2

    if output_dir.exists() and output_dir.is_file():
        LOGGER.error("Output path exists and is a file: %s", output_dir)
        return 2

    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        result = run_conversion(input_archive, output_dir, main_tex=args.main_tex)
    except (ArchiveError, IncludeCycleError, FileNotFoundError, OSError) as exc:
        LOGGER.error("Conversion failed: %s", exc)
        return 1
    except Exception as exc:  # defensive guard for CLI robustness
        LOGGER.exception("Unexpected error: %s", exc)
        return 1

    LOGGER.info(
        "Conversion completed: %d blocks, %d assets, %d warnings",
        len(result.blocks),
        len(result.assets),
        len(result.warnings),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
