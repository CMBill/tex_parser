from __future__ import annotations

import tarfile
import zipfile
from pathlib import Path


class ArchiveError(RuntimeError):
    pass


SUPPORTED_EXTS = {".zip", ".tar", ".gz", ".tgz", ".tar.gz"}


def _is_within(parent: Path, child: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _safe_extract_zip(archive_path: Path, dest_dir: Path) -> None:
    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            target = dest_dir / info.filename
            if not _is_within(dest_dir, target):
                raise ArchiveError(f"Unsafe zip entry path: {info.filename}")
        zf.extractall(dest_dir)


def _safe_extract_tar(archive_path: Path, dest_dir: Path) -> None:
    with tarfile.open(archive_path, "r:*") as tf:
        members = tf.getmembers()
        for member in members:
            target = dest_dir / member.name
            if not _is_within(dest_dir, target):
                raise ArchiveError(f"Unsafe tar entry path: {member.name}")
        tf.extractall(dest_dir, members=members)


def extract_archive(archive_path: Path, dest_dir: Path) -> Path:
    archive_path = archive_path.resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    suffixes = "".join(archive_path.suffixes[-2:])
    is_tar = archive_path.suffix in {".tar", ".gz", ".tgz"} or suffixes == ".tar.gz"

    if archive_path.suffix == ".zip":
        _safe_extract_zip(archive_path, dest_dir)
    elif is_tar:
        _safe_extract_tar(archive_path, dest_dir)
    else:
        raise ArchiveError(f"Unsupported archive type: {archive_path.suffix}")
    return dest_dir


def find_main_tex(root_dir: Path, preferred: str | None = None) -> Path:
    candidates = sorted(root_dir.rglob("*.tex"))
    if not candidates:
        raise ArchiveError("No .tex files found after extraction")

    if preferred:
        preferred_path = (root_dir / preferred).resolve()
        if preferred_path.exists():
            return preferred_path
        raise ArchiveError(f"Preferred main TeX file not found: {preferred}")

    scored: list[tuple[int, Path]] = []
    for path in candidates:
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        score = 0
        if "\\documentclass" in content:
            score += 100
        if "\\begin{document}" in content:
            score += 50
        score -= len(path.parts)
        scored.append((score, path.resolve()))

    if not scored:
        raise ArchiveError("Failed to read any TeX files")

    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[0][1]
