"""CPU Throttle — the processor organ of the Life Bolt.

Reads the machine's cpufreq picture (per-core current speed, the floor
and the ceiling, the governor at the wheel) and, with root and an
explicit --apply, throttles the top speed — the standard way to cool a
hot machine or stretch a battery: write the cap to scaling_max_freq, or
set the governor. Dry-run by default: it prints the plan first, in the
house style of the partition maker. Reading needs no root; writing does.
"""
from __future__ import annotations

from pathlib import Path

SYSFS = Path("/sys/devices/system/cpu")


def _read(path: Path) -> str | None:
    try:
        return path.read_text().strip()
    except OSError:
        return None


def status(base: Path = SYSFS) -> dict:
    cores = []
    for cpu in sorted(base.glob("cpu[0-9]*")):
        freq = cpu / "cpufreq"
        if not freq.is_dir():
            continue
        def khz(name: str) -> int | None:
            raw = _read(freq / name)
            return int(raw) if raw and raw.isdigit() else None
        cores.append({
            "core": cpu.name,
            "current_mhz": (khz("scaling_cur_freq") or 0) // 1000 or None,
            "min_mhz": (khz("scaling_min_freq") or 0) // 1000 or None,
            "max_mhz": (khz("scaling_max_freq") or 0) // 1000 or None,
            "hardware_max_mhz": (khz("cpuinfo_max_freq") or 0) // 1000 or None,
            "governor": _read(freq / "scaling_governor"),
            "driver": _read(freq / "scaling_driver"),
        })
    return {"cores": cores,
            "note": None if cores else "no cpufreq data readable on this machine "
                                        "(common in virtual machines — the throttle "
                                        "works on the bare metal the Life Bolt migrates)"}


def plan_throttle(cap_mhz: int | None, governor: str | None, cores: list[dict]) -> list[str]:
    steps = []
    for core in cores:
        if cap_mhz:
            steps.append(f"{core['core']}: cap top speed at {cap_mhz} MHz "
                         f"(scaling_max_freq = {cap_mhz * 1000})")
        if governor:
            steps.append(f"{core['core']}: set governor to {governor}")
    return steps


def apply_throttle(cap_mhz: int | None, governor: str | None, base: Path = SYSFS) -> list[str]:
    done = []
    for cpu in sorted(base.glob("cpu[0-9]*")):
        freq = cpu / "cpufreq"
        if not freq.is_dir():
            continue
        if cap_mhz:
            (freq / "scaling_max_freq").write_text(str(cap_mhz * 1000))
            done.append(f"{cpu.name}: capped at {cap_mhz} MHz")
        if governor:
            (freq / "scaling_governor").write_text(governor)
            done.append(f"{cpu.name}: governor {governor}")
    return done
