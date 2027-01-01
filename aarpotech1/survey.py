"""The data survey — "you're going to know where your data is."

Read-only walk of a home directory (or any root) that catalogs what a
migration has to carry: documents, pictures, music, videos, downloads,
desktop files, browser profiles and mail stores. Produces a manifest
(JSON) and a plain-language report. It never moves or deletes anything;
it draws the map the Life Bolt packs from.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

CATEGORIES = {
    "documents": {".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".pdf"},
    "spreadsheets": {".xls", ".xlsx", ".ods", ".csv"},
    "pictures": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic"},
    "music": {".mp3", ".flac", ".wav", ".ogg", ".m4a", ".aac"},
    "videos": {".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv"},
    "archives": {".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar"},
}
PROFILE_DIRS = {
    "Firefox profile": ".mozilla/firefox",
    "Chrome profile": ".config/google-chrome",
    "Chromium profile": ".config/chromium",
    "Brave profile": ".config/BraveSoftware/Brave-Browser",
    "Thunderbird mail": ".thunderbird",
}
TOP_FOLDERS = ("Documents", "Pictures", "Music", "Videos", "Downloads", "Desktop")


def _dir_size(path: Path) -> tuple[int, int]:
    files, total = 0, 0
    for root, _dirs, names in os.walk(path):
        for name in names:
            try:
                total += (Path(root) / name).stat().st_size
                files += 1
            except OSError:
                continue
    return files, total


def survey(root: str | Path) -> dict:
    root = Path(root).expanduser()
    by_category: dict[str, dict] = {k: {"files": 0, "bytes": 0} for k in CATEGORIES}
    by_category["other"] = {"files": 0, "bytes": 0}
    folders: list[dict] = []
    for name in TOP_FOLDERS:
        folder = root / name
        if folder.is_dir():
            files, total = _dir_size(folder)
            folders.append({"folder": name, "path": str(folder), "files": files, "bytes": total})
    for root_dir, _dirs, names in os.walk(root):
        for name in names:
            p = Path(root_dir) / name
            try:
                size = p.stat().st_size
            except OSError:
                continue
            bucket = by_category.get(next((k for k, exts in CATEGORIES.items()
                                           if p.suffix.lower() in exts), "other"))
            bucket["files"] += 1
            bucket["bytes"] += size
    profiles = []
    for label, rel in PROFILE_DIRS.items():
        p = root / rel
        if p.is_dir():
            files, total = _dir_size(p)
            profiles.append({"profile": label, "path": str(p), "files": files, "bytes": total})
    total_files = sum(v["files"] for v in by_category.values())
    total_bytes = sum(v["bytes"] for v in by_category.values())
    return {
        "tool": "Aarpotech1 Migration Life Bolt — data survey",
        "root": str(root),
        "taken_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_files": total_files,
        "total_bytes": total_bytes,
        "by_category": by_category,
        "top_folders": folders,
        "profiles": profiles,
    }


def human_report(manifest: dict) -> str:
    def mb(n: int) -> str:
        return f"{n / 1_000_000:.1f} MB" if n < 1_000_000_000 else f"{n / 1_000_000_000:.2f} GB"
    lines = [
        "WHERE YOUR DATA IS — Aarpotech1 Migration Life Bolt",
        f"Root surveyed: {manifest['root']}  ({manifest['taken_at']})",
        f"Total: {manifest['total_files']} files, {mb(manifest['total_bytes'])}",
        "",
        "By kind:",
    ]
    for kind, v in sorted(manifest["by_category"].items(), key=lambda kv: -kv[1]["bytes"]):
        if v["files"]:
            lines.append(f"  {kind:<14} {v['files']:>7} files  {mb(v['bytes']):>10}")
    lines.append("")
    lines.append("Main folders:")
    for f in manifest["top_folders"]:
        lines.append(f"  {f['folder']:<14} {f['files']:>7} files  {mb(f['bytes']):>10}  {f['path']}")
    if manifest["profiles"]:
        lines.append("")
        lines.append("Browser and mail profiles (settings, bookmarks, saved mail):")
        for p in manifest["profiles"]:
            lines.append(f"  {p['profile']:<18} {p['files']:>7} files  {mb(p['bytes']):>10}  {p['path']}")
    lines.append("")
    lines.append("This survey only reads. Nothing was moved, packed or deleted.")
    return "\n".join(lines)


def write_survey(root: str, out_path: str) -> dict:
    manifest = survey(root)
    Path(out_path).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
