"""Drive health — the OmniDiag Storage organ.

Reads a hard drive's or SSD's vital signs (model, temperature,
power-on hours, error count, wear, healthy-or-not) through the
OmniDiag Storage library, spliced into this application under
``vendor/omnidiag-storage/`` and reached through its ``omnidiag``
command-line tool. Linux only — the library speaks to the kernel's
NVMe and SCSI interfaces directly. Probing is read-only; a self-test
starts only when the user asks for one by name.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys


class HealthError(Exception):
    """The health tool is missing or the probe could not be read."""


def find_tool() -> str | None:
    """Locate the bundled ``omnidiag`` tool, or one on PATH."""
    env = os.environ.get("OMNIDIAG_BIN")
    if env and os.path.isfile(env):
        return env
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = os.path.join(meipass, "omnidiag")
        if os.path.isfile(bundled):
            return bundled
    pkg_bin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", "omnidiag")
    if os.path.isfile(pkg_bin):
        return pkg_bin
    return shutil.which("omnidiag")


def probe(device: str) -> dict:
    """Return the drive's health snapshot as a dict."""
    tool = find_tool()
    if tool is None:
        raise HealthError(
            "the omnidiag tool is not built — run vendor/omnidiag-storage/build.sh"
        )
    proc = subprocess.run(
        [tool, "probe", device], capture_output=True, text=True, timeout=60
    )
    if proc.returncode != 0:
        raise HealthError(proc.stderr.strip() or f"probe of {device} failed")
    return json.loads(proc.stdout)


def start_selftest(device: str, mode: str = "short") -> str:
    """Start a drive self-test (short or extended) at the user's word."""
    if mode not in ("short", "extended"):
        raise HealthError("self-test mode must be 'short' or 'extended'")
    tool = find_tool()
    if tool is None:
        raise HealthError(
            "the omnidiag tool is not built — run vendor/omnidiag-storage/build.sh"
        )
    proc = subprocess.run(
        [tool, "selftest", device, mode], capture_output=True, text=True, timeout=120
    )
    if proc.returncode != 0:
        raise HealthError(proc.stderr.strip() or f"self-test on {device} failed")
    return proc.stdout.strip()


def report(device: str) -> str:
    """A plain-language health report for one drive."""
    snap = probe(device)
    lines = [
        f"Drive health — {snap.get('device', device)}",
        f"  Model:    {snap.get('model') or 'unknown'}",
        f"  Serial:   {snap.get('serial') or 'unknown'}",
        f"  Protocol: {snap.get('protocol', 'unknown')}",
        f"  Temperature: {snap.get('temp_c', 0)} C",
        f"  Power-on hours: {snap.get('power_on_hours', 0)}",
        f"  Media / realloc errors: {snap.get('errors', 0)}",
        f"  Wear: {snap.get('wear_pct', 0)}%",
        "  Verdict: " + ("HEALTHY" if snap.get("healthy") else "ATTENTION — the drive reports a problem"),
    ]
    return "\n".join(lines)
