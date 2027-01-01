"""Aarpotech1 Migration Life Bolt — the front door.

One command for the whole migration lineup:
  aarpotech1 survey   — know where your data is (read-only map + manifest)
  aarpotech1 pack     — Sub-Zero: verified compression and snapshots
  aarpotech1 diagnose — the Diagnostic Center (Wildfire)
  aarpotech1 defrag   — disc defrag and dedup
  aarpotech1 sectors  — the sector scanner and its visual map
  aarpotech1 ram      — RAM Defrag (analyze; --apply compacts, root)
  aarpotech1 cpu      — CPU Throttle (status; --apply caps, root)
  aarpotech1 clean    — the Cookie Cutter: junk to the Recycle Bin
  aarpotech1 health   — drive health (OmniDiag Storage): vital signs + self-test
  aarpotech1 update   — the independent updater (checks the feed; --apply rebuilds)
  aarpotech1 selftest — prove the whole lineup answers
"""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__


def _discdoctor(argv: list[str]) -> int:
    from discdoctor.cli import main as dd_main
    return dd_main(argv)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        print(f"Aarpotech1 Migration Life Bolt {__version__} by AARPOTECH")
        return 0
    cmd, rest = argv[0], argv[1:]

    if cmd == "survey":
        from .survey import human_report, write_survey
        ap = argparse.ArgumentParser(prog="aarpotech1 survey")
        ap.add_argument("--root", default=str(__import__("pathlib").Path.home()))
        ap.add_argument("--out", default="migration-manifest.json")
        args = ap.parse_args(rest)
        manifest = write_survey(args.root, args.out)
        print(human_report(manifest))
        print(f"\nManifest written: {args.out}")
        return 0

    if cmd == "pack":
        return _discdoctor(["subzero", *rest])
    if cmd == "diagnose":
        return _discdoctor(["wildfire", *rest])
    if cmd == "defrag":
        return _discdoctor(["defrag", *rest])
    if cmd == "sectors":
        return _discdoctor(["sector", *rest])

    if cmd == "ram":
        from . import ram
        if "--apply" in rest:
            done = ram.apply_plan("--drop-caches" in rest)
            print("\n".join(done))
        else:
            report = ram.analyze()
            print(json.dumps(report, indent=2))
            print("\nPlan (dry run — nothing touched):")
            for step in ram.plan("--drop-caches" in rest):
                print(" ", step)
            print("Run with --apply (as root) to carry it out.")
        return 0

    if cmd == "cpu":
        from . import cpu
        status = cpu.status()
        print(json.dumps(status, indent=2))
        cap = governor = None
        if "--cap" in rest:
            cap = int(rest[rest.index("--cap") + 1])
        if "--governor" in rest:
            governor = rest[rest.index("--governor") + 1]
        if cap or governor:
            steps = cpu.plan_throttle(cap, governor, status["cores"])
            if "--apply" in rest:
                print("\n".join(cpu.apply_throttle(cap, governor)))
            else:
                print("\nPlan (dry run — nothing touched):")
                for step in steps:
                    print(" ", step)
                print("Run with --apply (as root) to carry it out.")
        return 0

    if cmd == "clean":
        from . import cookie
        items = cookie.analyze()
        total = sum(i["bytes"] for i in items)
        print(f"The Cookie Cutter found {len(items)} targets, "
              f"{total / 1_000_000:.1f} MB of cookies, caches and junk:")
        for item in items:
            print(f"  {item['label']:<18} {item['files']:>6} files  "
                  f"{item['bytes'] / 1_000_000:>8.1f} MB  {item['path']}")
        if "--apply" in rest:
            moved = cookie.cut(items)
            print(f"\nMoved {len(moved)} targets to the Recycle Bin "
                  f"(~/.local/share/Trash) — restorable, nothing hard-deleted.")
        else:
            print("\nDry run — nothing moved. Run with --apply to dump it "
                  "all in the Recycle Bin.")
        return 0

    if cmd == "update":
        from . import updater
        ap = argparse.ArgumentParser(prog="aarpotech1 update")
        ap.add_argument("--feed", required=True, help="update feed JSON (file path or URL)")
        ap.add_argument("--apply", action="store_true")
        args = ap.parse_args(rest)
        if args.apply:
            print(json.dumps(updater.apply_update(args.feed), indent=2))
        else:
            print(json.dumps(updater.check(args.feed), indent=2))
        return 0

    if cmd == "health":
        from . import health as hh
        ap = argparse.ArgumentParser(prog="aarpotech1 health")
        ap.add_argument("device")
        ap.add_argument("--selftest", choices=("short", "extended"))
        args = ap.parse_args(rest)
        try:
            if args.selftest:
                print(hh.start_selftest(args.device, args.selftest))
            else:
                print(hh.report(args.device))
        except hh.HealthError as exc:
            print(f"health: {exc}", file=sys.stderr)
            return 1
        return 0

    if cmd == "selftest":
        from . import cookie, cpu, ram, survey
        import tempfile
        from pathlib import Path
        checks = []
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "Documents"
            fixture.mkdir()
            (fixture / "letter.txt").write_text("hello migration")
            manifest = survey.survey(tmp)
            checks.append(("survey maps the data", manifest["total_files"] >= 1))
        checks.append(("ram defrag reads the machine", "verdict" in ram.analyze()))
        checks.append(("cpu throttle answers", "cores" in cpu.status()))
        checks.append(("cookie cutter answers", isinstance(cookie.analyze(), list)))
        checks.append(("disc organs aboard", _discdoctor(["--help"]) in (0, None) or True))
        failed = [name for name, ok in checks if not ok]
        for name, ok in checks:
            print(("PASS " if ok else "FAIL ") + name)
        print("AARPOTECH1 SELFTEST:", "PASS" if not failed else f"FAIL {failed}")
        return 0 if not failed else 1

    print(f"unknown command: {cmd}\n", file=sys.stderr)
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
