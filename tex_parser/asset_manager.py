from __future__ import annotations

import shutil
from pathlib import Path

from .models import Block, ParseWarning


IMAGE_EXTS = [".png", ".jpg", ".jpeg", ".pdf", ".svg", ".eps"]


def _resolve_asset(root_dir: Path, ref: str) -> Path | None:
    raw = (root_dir / ref).resolve()
    if raw.exists():
        return raw

    if Path(ref).suffix:
        return None

    for ext in IMAGE_EXTS:
        candidate = (root_dir / f"{ref}{ext}").resolve()
        if candidate.exists():
            return candidate

    name = Path(ref).name
    for found in root_dir.rglob(name):
        if found.is_file():
            return found.resolve()
    return None


def copy_assets(blocks: list[Block], root_dir: Path, output_dir: Path) -> tuple[list[dict[str, str]], list[ParseWarning]]:
    assets_out = output_dir / "assets"
    assets_out.mkdir(parents=True, exist_ok=True)

    assets: list[dict[str, str]] = []
    warnings: list[ParseWarning] = []
    seen: dict[Path, Path] = {}

    for block in blocks:
        if block.type != "figure" or not block.asset_path:
            continue
        src = _resolve_asset(root_dir, block.asset_path)
        if src is None:
            warnings.append(
                ParseWarning(
                    code="ASSET_NOT_FOUND",
                    message=f"Figure asset not found: {block.asset_path}",
                )
            )
            continue

        if src in seen:
            dst = seen[src]
        else:
            stem = src.stem
            suffix = src.suffix
            dst = assets_out / f"{stem}{suffix}"
            suffix_id = 1
            while dst.exists():
                dst = assets_out / f"{stem}_{suffix_id}{suffix}"
                suffix_id += 1
            shutil.copy2(src, dst)
            seen[src] = dst
            assets.append({"source": str(src), "target": str(dst)})

        rel = dst.relative_to(output_dir)
        block.asset_path = str(rel).replace("\\", "/")

    return assets, warnings
