"""The independent updater — the Life Bolt updates itself.

House law: build on update, rebuild on install and update. This organ
reads the update feed (a small JSON file naming the newest version, the
package address and its SHA-256), compares it with the version aboard,
and on --apply downloads the new package, verifies the hash before
anything is installed, and rebuilds by installing the verified package.
A hash that does not match is refused, always.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

from . import __version__


def load_feed(feed: str) -> dict:
    if feed.startswith(("http://", "https://")):
        with urllib.request.urlopen(feed, timeout=30) as resp:  # noqa: S310 (feed is the user's own)
            return json.loads(resp.read().decode("utf-8"))
    return json.loads(Path(feed).read_text(encoding="utf-8"))


def check(feed: str) -> dict:
    data = load_feed(feed)
    latest = str(data["version"])
    return {"current": __version__, "latest": latest,
            "update_available": latest != __version__, "feed": data}


def download_and_verify(url: str, expected_sha256: str, dest: Path) -> Path:
    with urllib.request.urlopen(url, timeout=120) as resp:  # noqa: S310
        dest.write_bytes(resp.read())
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    if digest.lower() != expected_sha256.lower():
        dest.unlink(missing_ok=True)
        raise ValueError(f"hash mismatch — expected {expected_sha256[:16]}…, "
                         f"got {digest[:16]}…; the package was refused")
    return dest


def apply_update(feed: str, workdir: str = "/tmp") -> dict:
    status = check(feed)
    if not status["update_available"]:
        return {"applied": False, "reason": f"already at {status['current']}"}
    data = status["feed"]
    package = Path(workdir) / f"aarpotech1-{data['version']}.zip"
    download_and_verify(data["package_url"], data["sha256"], package)
    proc = subprocess.run([sys.executable, "-m", "pip", "install", "--force-reinstall",
                           str(package)], capture_output=True, text=True)
    if proc.returncode != 0:
        return {"applied": False, "reason": "install failed", "detail": proc.stderr[-400:]}
    return {"applied": True, "version": data["version"], "package": str(package)}
