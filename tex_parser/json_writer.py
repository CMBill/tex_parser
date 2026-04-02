from __future__ import annotations

import json
from pathlib import Path

from .models import ParseResult


def write_json(result: ParseResult, output_path: Path) -> None:
    citation_index = result.metadata.get("citation_index", {})
    doc_meta = {
        key: value
        for key, value in result.metadata.items()
        if key not in {"bibliography", "citation_order", "citation_index", "references"}
    }
    payload = {
        "doc_meta": doc_meta,
        "references": result.metadata.get("references", []),
        "citation_index": citation_index,
        "blocks": [block.to_dict(citation_index) for block in result.blocks],
        "assets": result.assets,
        "warnings": [w.to_dict() for w in result.warnings],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
