"""Linux Disc Doctor by AArpotech1 — one application, five packages.

Front door. Each organ keeps its own engine and its own maker's name:

- ``subzero``   — Sub-Zero (Shadow Zip): read-only snapshots, verified
  compression, split volumes, disk-layout capture.
- ``partition`` — Sub-Zero's partition maker: carve a partition of your
  own chosen size.
- ``wildfire``  — Wildfire 5: system diagnostics, driver checks, the
  digitiser store, fleet agent and 7-Zip packing.
- ``defrag``    — fragmentation measured with filefrag, defrag planned
  through e4defrag; ``dedup`` finds byte-identical files and links them.
- ``sector``    — the sector scanner: sampled read latencies across a
  drive; ``view`` renders the sector map page you can look at.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from . import __version__

USAGE = """Linux Disc Doctor by AArpotech1 — one application, five packages.

Usage:
  discdoctor subzero   ...   Sub-Zero snapshots and compression
  discdoctor partition ...   Partition maker (your own size)
  discdoctor wildfire  ...   Wildfire 5 system diagnostics
  discdoctor defrag    analyze|run ROOT [--execute]
  discdoctor dedup     scan|link ROOT [--execute]
  discdoctor sector    scan TARGET [--points N]
  discdoctor view      TARGET [--points N] [--out FILE.html]
  discdoctor selftest
  discdoctor --version
"""


def _defrag(argv: list[str]) -> int:
    from . import defrag as dd

    execute = "--execute" in argv
    argv = [a for a in argv if a != "--execute"]
    if len(argv) != 2 or argv[0] not in ("analyze", "run"):
        print("Usage: discdoctor defrag analyze|run ROOT [--execute]", file=sys.stderr)
        return 2
    action, root = argv
    if action == "analyze":
        report = dd.analyze(root)
        print(f"Files: {report['files']}  ({report['total_bytes']} bytes)")
        print(f"Measured with filefrag: {report['measured']}")
        print(f"Fragmented files (>1 extent): {report['fragmented_files']}")
        print(f"Total extents: {report['total_extents']}")
        for f in report["worst"]:
            print(f"  {f['extents']} extents  {f['path']}")
        return 0
    for cmd in dd.defrag_plan(root):
        print(("+ " if execute else "+ (dry run) ") + " ".join(cmd))
    if not execute:
        print("Dry run: nothing defragmented. Add --execute (as root) to run it.")
        return 0
    import os
    import subprocess

    if os.geteuid() != 0:
        print("Error: run as root (sudo) when --execute is set.", file=sys.stderr)
        return 2
    return subprocess.run(dd.defrag_plan(root)[0]).returncode


def _dedup(argv: list[str]) -> int:
    from . import defrag as dd

    execute = "--execute" in argv
    argv = [a for a in argv if a != "--execute"]
    if len(argv) != 2 or argv[0] not in ("scan", "link"):
        print("Usage: discdoctor dedup scan|link ROOT [--execute]", file=sys.stderr)
        return 2
    action, root = argv
    if action == "scan":
        groups = dd.find_duplicates(root)
        wasted = sum(g["wasted_bytes"] for g in groups)
        print(f"Duplicate groups: {len(groups)}  Space recoverable by linking: {wasted} bytes")
        for g in groups:
            print(f"  {g['bytes_each']} bytes x{len(g['files'])}  sha256 {g['sha256'][:12]}…")
            for f in g["files"]:
                print(f"    {f}")
        return 0
    groups, actions = dd.link_duplicates(root, execute=execute)
    for line in actions:
        print(line)
    if not actions:
        print("No duplicates found.")
    elif not execute:
        print("Dry run: nothing linked. Add --execute to link them.")
    else:
        saved = sum(g["wasted_bytes"] for g in groups)
        print(f"Linked. Space recovered: {saved} bytes")
    return 0


def _sector(argv: list[str]) -> int:
    from . import sector as sec

    argv = list(argv)
    if len(argv) < 2 or argv[0] != "scan":
        print("Usage: discdoctor sector scan TARGET [--points N]", file=sys.stderr)
        return 2
    points = 64
    if "--points" in argv:
        i = argv.index("--points")
        points = int(argv[i + 1])
        del argv[i : i + 2]
    result = sec.scan(argv[1], points=points)
    s = result["summary"]
    print(f"Target: {result['target'].get('path')}  ({s['size_bytes']} bytes, {'direct' if s['direct_io'] else 'buffered'} I/O)")
    print(f"Samples: {s['points']}  healthy {s['ok']}  slow {s['slow']}  bad {s['bad']}")
    print(f"Latency ms — min {s['min_ms']}  avg {s['avg_ms']}  max {s['max_ms']}")
    return 0


def _view(argv: list[str]) -> int:
    from . import sector as sec
    from . import view as vw

    argv = list(argv)
    if not argv:
        print("Usage: discdoctor view TARGET [--points N] [--out FILE.html]", file=sys.stderr)
        return 2
    points = 64
    out = None
    if "--points" in argv:
        i = argv.index("--points")
        points = int(argv[i + 1])
        del argv[i : i + 2]
    if "--out" in argv:
        i = argv.index("--out")
        out = argv[i + 1]
        del argv[i : i + 2]
    result = sec.scan(argv[0], points=points)
    out_path = Path(out) if out else Path("disc-doctor-sector-map.html")
    out_path.write_text(vw.build_report(result), encoding="utf-8")
    print(f"Sector map written: {out_path.resolve()}")
    return 0


def _selftest() -> int:
    from . import defrag as _dd  # noqa: F401
    from . import sector as _sec  # noqa: F401
    from . import view as _vw  # noqa: F401
    from .shadowzip import __version__ as sz_version
    from .shadowzip import cli as _sz  # noqa: F401

    try:
        from wildfire import __version__ as wf_version
        from wildfire import cli as _wf  # noqa: F401

        wildfire_state = wf_version
    except Exception as e:  # pragma: no cover - reported, not hidden
        wildfire_state = f"unavailable: {e}"
    print(
        json.dumps(
            {
                "ok": True,
                "discdoctor": __version__,
                "components": {"subzero": sz_version, "wildfire": wildfire_state},
                "organs": ["subzero", "partition", "wildfire", "defrag", "dedup", "sector", "view"],
            }
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(USAGE)
        return 0
    if argv[0] in ("-V", "--version", "version"):
        print(f"discdoctor {__version__}")
        return 0
    command, rest = argv[0], argv[1:]
    if command == "subzero":
        from .shadowzip import cli as sz_cli

        return sz_cli.main(rest)
    if command == "partition":
        from .shadowzip import cli as sz_cli

        return sz_cli.main(["--make-partition"] + rest)
    if command == "wildfire":
        from wildfire import cli as wf_cli

        return wf_cli.main(rest)
    if command == "defrag":
        return _defrag(rest)
    if command == "dedup":
        return _dedup(rest)
    if command == "sector":
        return _sector(rest)
    if command == "view":
        return _view(rest)
    if command == "selftest":
        return _selftest()
    print(f"Unknown command: {command}\n\n{USAGE}", file=sys.stderr)
    return 2
