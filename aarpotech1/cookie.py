"""The Cookie Cutter — the cleaner organ of the Life Bolt.

Cuts out what a system collects without asking: browser cookies,
browser caches, thumbnail caches and temp junk. Everything it cuts goes
to the Recycle Bin (the desktop Trash) — listed, counted and restorable,
never hard-deleted. The defrag rides out after it: clean, dump to the
bin, defrag, done. Dry-run by default; --apply does the moving.
"""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

HOME = Path.home()
TARGETS = [
    ("Firefox cookies", ".mozilla/firefox", "cookies.sqlite", "cookies"),
    ("Chrome cookies", ".config/google-chrome", "Cookies", "cookies"),
    ("Chromium cookies", ".config/chromium", "Cookies", "cookies"),
    ("Brave cookies", ".config/BraveSoftware/Brave-Browser", "Cookies", "cookies"),
    ("Firefox cache", ".cache/mozilla", None, "cache"),
    ("Chrome cache", ".cache/google-chrome", None, "cache"),
    ("Chromium cache", ".cache/chromium", None, "cache"),
    ("Thumbnail cache", ".cache/thumbnails", None, "cache"),
    ("General cache", ".cache", None, "cache"),
]


def _size(path: Path) -> tuple[int, int]:
    if path.is_file():
        return 1, path.stat().st_size
    files, total = 0, 0
    for root, _dirs, names in os.walk(path):
        for name in names:
            try:
                total += (Path(root) / name).stat().st_size
                files += 1
            except OSError:
                continue
    return files, total


def analyze(home: Path = HOME) -> list[dict]:
    found, seen = [], set()
    for label, rel, only_file, kind in TARGETS:
        base = home / rel
        if not base.exists():
            continue
        if only_file:
            hits = [p for p in base.rglob(only_file) if p.is_file()]
            for hit in hits:
                if hit not in seen:
                    seen.add(hit)
                    files, total = _size(hit)
                    found.append({"label": label, "kind": kind, "path": str(hit),
                                  "files": files, "bytes": total})
        else:
            if base in seen:
                continue
            seen.add(base)
            files, total = _size(base)
            if files:
                found.append({"label": label, "kind": kind, "path": str(base),
                              "files": files, "bytes": total})
    return found


def trash_dir(home: Path = HOME) -> Path:
    return home / ".local" / "share" / "Trash"


def cut(items: list[dict], home: Path = HOME) -> list[dict]:
    """Move each item into the Recycle Bin with a .trashinfo record."""
    files_dir = trash_dir(home) / "files"
    info_dir = trash_dir(home) / "info"
    files_dir.mkdir(parents=True, exist_ok=True)
    info_dir.mkdir(parents=True, exist_ok=True)
    moved = []
    for item in items:
        src = Path(item["path"])
        if not src.exists():
            continue
        stamp = time.strftime("%Y%m%d%H%M%S")
        dest = files_dir / f"{src.name}.aarpotech1-{stamp}"
        n = 1
        while dest.exists():
            n += 1
            dest = files_dir / f"{src.name}.aarpotech1-{stamp}-{n}"
        shutil.move(str(src), str(dest))
        info = (f"[Trash Info]\nPath={src}\n"
                f"DeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n")
        (info_dir / f"{dest.name}.trashinfo").write_text(info, encoding="utf-8")
        moved.append({"from": str(src), "to": str(dest), "bytes": item["bytes"]})
    return moved
