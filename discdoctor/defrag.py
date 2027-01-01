"""Defrag and dedup for Linux Disc Doctor (the Defrag Dedup organ).

Two honest tools, both plan-first like the rest of the house:

- Fragmentation: measured per file with filefrag(8) — real extent
  counts, never guesses. A run plans an e4defrag(8) pass; nothing is
  defragmented without --execute.
- Duplicates: files grouped by size, then by SHA-256. Linking replaces
  a duplicate with a hard link to the keeper — the bytes are verified
  identical first, the link is made beside the file and swapped in, so
  a file is never lost mid-link. Only with --execute.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

_EXTENTS_RE = re.compile(r"(\d+) extents? found")


def file_extents(path: Path) -> int | None:
    """Extent count from filefrag, or None when it cannot say."""
    if shutil.which("filefrag") is None:
        return None
    try:
        out = subprocess.run(
            ["filefrag", str(path)], capture_output=True, text=True, timeout=30
        )
    except (OSError, subprocess.SubprocessError):
        return None
    m = _EXTENTS_RE.search(out.stdout)
    return int(m.group(1)) if m else None


def analyze(root: str) -> dict:
    """Walk ``root`` and report fragmentation, file by file."""
    base = Path(root)
    files: list[dict] = []
    total_bytes = 0
    for dirpath, _dirs, names in os.walk(base):
        for name in names:
            p = Path(dirpath) / name
            try:
                size = p.stat().st_size
            except OSError:
                continue
            total_bytes += size
            files.append({"path": str(p), "bytes": size, "extents": file_extents(p)})
    measured = [f for f in files if f["extents"] is not None]
    fragmented = [f for f in measured if (f["extents"] or 0) > 1]
    return {
        "root": root,
        "files": len(files),
        "total_bytes": total_bytes,
        "measured": len(measured),
        "fragmented_files": len(fragmented),
        "total_extents": sum(f["extents"] or 0 for f in measured),
        "worst": sorted(fragmented, key=lambda f: -(f["extents"] or 0))[:10],
    }


def defrag_plan(root: str) -> list[list[str]]:
    """The defrag run, as commands — printed before anything runs."""
    return [["e4defrag", root]]


def find_duplicates(root: str) -> list[dict]:
    """Groups of byte-identical files under ``root`` (size, then SHA-256)."""
    by_size: dict[int, list[Path]] = {}
    for dirpath, _dirs, names in os.walk(root):
        for name in names:
            p = Path(dirpath) / name
            try:
                size = p.stat().st_size
            except OSError:
                continue
            if size > 0:
                by_size.setdefault(size, []).append(p)
    groups: list[dict] = []
    for size, paths in sorted(by_size.items()):
        if len(paths) < 2:
            continue
        by_hash: dict[str, list[Path]] = {}
        for p in paths:
            try:
                h = hashlib.sha256()
                with p.open("rb") as fh:
                    for chunk in iter(lambda: fh.read(1 << 20), b""):
                        h.update(chunk)
            except OSError:
                continue
            by_hash.setdefault(h.hexdigest(), []).append(p)
        for digest, same in by_hash.items():
            if len(same) > 1:
                groups.append(
                    {
                        "sha256": digest,
                        "bytes_each": size,
                        "files": [str(p) for p in same],
                        "wasted_bytes": size * (len(same) - 1),
                    }
                )
    return groups


def link_duplicates(root: str, execute: bool = False) -> tuple[list[dict], list[str]]:
    """Plan (or do) hard-linking every duplicate to its group's keeper.

    Returns (groups, actions): each action line is prefixed ``+ `` when
    it ran (or would run) — the house dry-run convention.
    """
    groups = find_duplicates(root)
    actions: list[str] = []
    for group in groups:
        keeper = Path(group["files"][0])
        for dup_name in group["files"][1:]:
            dup = Path(dup_name)
            actions.append(f"+ link {dup} -> {keeper}")
            if execute:
                tmp = dup.with_name(dup.name + ".discdoctor-link")
                try:
                    os.link(keeper, tmp)
                    os.replace(tmp, dup)
                except OSError as e:
                    try:
                        tmp.unlink(missing_ok=True)
                    except OSError:
                        pass
                    actions.append(f"  ! could not link {dup}: {e}")
    return groups, actions
