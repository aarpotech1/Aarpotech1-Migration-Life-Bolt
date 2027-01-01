"""RAM Defrag — the memory organ of the Life Bolt.

On Linux, memory "defragmentation" is a real kernel service: external
fragmentation is measured in /proc/buddyinfo, and the kernel will
compact memory on request through /proc/sys/vm/compact_memory.
This organ reports the fragmentation picture in plain terms and, with
root and an explicit --apply, asks the kernel to compact and (optionally)
drops clean caches first with a sync, the safe order. Dry-run by default:
it prints the plan and touches nothing.
"""
from __future__ import annotations

from pathlib import Path

PAGE = 4096


def read_buddyinfo(path: str = "/proc/buddyinfo") -> list[dict]:
    zones = []
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return zones
    for line in lines:
        parts = line.split()
        if len(parts) < 5 or parts[0] != "Node":
            continue
        try:
            counts = [int(x) for x in parts[4:]]
        except ValueError:
            continue
        free_pages = sum(c * (2 ** i) for i, c in enumerate(counts))
        big_blocks = sum(counts[5:])  # blocks of 32+ pages: the roomy end
        zones.append({"zone": parts[3].rstrip(","), "free_pages": free_pages,
                      "free_mb": round(free_pages * PAGE / 1_000_000, 1),
                      "big_blocks": big_blocks, "orders": counts})
    return zones


def read_meminfo(path: str = "/proc/meminfo") -> dict:
    info = {}
    try:
        for line in Path(path).read_text().splitlines():
            if ":" in line:
                key, rest = line.split(":", 1)
                digits = rest.strip().split()
                if digits and digits[0].isdigit():
                    info[key] = int(digits[0])  # kB
    except OSError:
        pass
    return info


def analyze() -> dict:
    mem = read_meminfo()
    zones = read_buddyinfo()
    total_free_mb = round(sum(z["free_mb"] for z in zones), 1)
    verdict = ("plenty of roomy blocks — memory is in good shape"
               if all(z["big_blocks"] > 0 for z in zones) or not zones
               else "free memory is chopped into small blocks — compaction would help")
    return {"mem_total_mb": round(mem.get("MemTotal", 0) / 1000, 1),
            "mem_free_mb": round(mem.get("MemFree", 0) / 1000, 1),
            "mem_available_mb": round(mem.get("MemAvailable", 0) / 1000, 1),
            "cached_mb": round(mem.get("Cached", 0) / 1000, 1),
            "zones": zones, "free_in_blocks_mb": total_free_mb, "verdict": verdict}


def plan(drop_caches: bool) -> list[str]:
    steps = ["sync (write out anything waiting to reach the disk)"]
    if drop_caches:
        steps.append("drop clean caches: echo 1 > /proc/sys/vm/drop_caches")
    steps.append("compact memory: echo 1 > /proc/sys/vm/compact_memory")
    return steps


def apply_plan(drop_caches: bool) -> list[str]:
    import subprocess
    done = []
    subprocess.run(["sync"], check=False)
    done.append("sync done")
    if drop_caches:
        Path("/proc/sys/vm/drop_caches").write_text("1")
        done.append("clean caches dropped")
    Path("/proc/sys/vm/compact_memory").write_text("1")
    done.append("memory compaction requested from the kernel")
    return done
