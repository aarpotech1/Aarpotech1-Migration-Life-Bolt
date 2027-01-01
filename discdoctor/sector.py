"""Sector scanner for Linux Disc Doctor (the SectorCheck organ).

Samples reads across a drive or disk image and times each one, so a
failing drive shows its slow sectors before it dies. Read-only: the
scanner never writes to the target. Direct I/O is used when the target
allows it, so the timings reflect the device, not the page cache.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

# Latency bands in milliseconds: a healthy spinning disk answers a
# sampled read in a few ms; a sector that takes ten times longer is
# telling you something.
OK_MS = 10.0
SLOW_MS = 50.0


def target_size(path: str) -> int:
    """Size in bytes of a file or block device."""
    fd = os.open(path, os.O_RDONLY)
    try:
        return os.lseek(fd, 0, os.SEEK_END)
    finally:
        os.close(fd)


def drive_info(path: str) -> dict:
    """Best-effort identity of a block device from /sys (read-only)."""
    info: dict = {"path": path}
    p = Path(path)
    if p.is_absolute() and p.parent.name == "dev":
        base = Path("/sys/block") / p.name
        if not base.exists():
            # Partition path (sdz2) -> its parent disk (sdz).
            name = p.name
            while name and name[-1].isdigit():
                name = name[:-1]
            base = Path("/sys/block") / name.rstrip("p")
        for field, key in (("device/model", "model"), ("device/serial", "serial"), ("device/vendor", "vendor")):
            f = base / field
            if f.is_file():
                try:
                    info[key] = f.read_text(encoding="utf-8").strip()
                except OSError:
                    pass
        size_file = base / "size"
        if size_file.is_file():
            try:
                info["sectors_512"] = int(size_file.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                pass
    return info


def band(latency_ms: float | None) -> str:
    if latency_ms is None:
        return "bad"
    if latency_ms < OK_MS:
        return "ok"
    if latency_ms < SLOW_MS:
        return "slow"
    return "bad"


def scan(path: str, points: int = 64, block: int = 65536) -> dict:
    """Sample ``points`` reads spread evenly across ``path`` and time them."""
    size = target_size(path)
    if size <= 0:
        raise ValueError(f"target has no size: {path}")
    flags = os.O_RDONLY
    direct = False
    fd = None
    if hasattr(os, "O_DIRECT"):
        try:
            fd = os.open(path, flags | os.O_DIRECT)
            direct = True
        except OSError:
            fd = None
    if fd is None:
        fd = os.open(path, flags)
    samples: list[dict] = []
    try:
        for i in range(points):
            offset = (size * i // points) // 512 * 512
            read_len = min(block, size - offset)
            read_len = read_len // 512 * 512 or 512
            start = time.perf_counter_ns()
            try:
                data = os.pread(fd, read_len, offset)
                latency = (time.perf_counter_ns() - start) / 1e6
                if len(data) < read_len:
                    latency = None
            except OSError:
                latency = None
            samples.append(
                {
                    "index": i,
                    "offset": offset,
                    "latency_ms": None if latency is None else round(latency, 3),
                    "band": band(latency),
                }
            )
    finally:
        os.close(fd)
    timed = [s["latency_ms"] for s in samples if s["latency_ms"] is not None]
    summary = {
        "points": points,
        "direct_io": direct,
        "size_bytes": size,
        "ok": sum(1 for s in samples if s["band"] == "ok"),
        "slow": sum(1 for s in samples if s["band"] == "slow"),
        "bad": sum(1 for s in samples if s["band"] == "bad"),
        "min_ms": min(timed) if timed else None,
        "avg_ms": round(sum(timed) / len(timed), 3) if timed else None,
        "max_ms": max(timed) if timed else None,
    }
    return {"target": drive_info(path), "summary": summary, "samples": samples}
