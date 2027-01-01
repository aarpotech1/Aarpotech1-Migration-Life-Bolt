"""Linux Disc Doctor tests: every organ exercised through the front door."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from discdoctor import cli


class DiscDoctorTests(unittest.TestCase):
    def test_selftest(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(["selftest"])
        self.assertEqual(code, 0)
        self.assertIn('"ok": true', buf.getvalue())

    def test_subzero_through_front_door(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(
                ["subzero", "--backend", "part", "--source", "/dev/sdz2", "--output", "/tmp/dd.7z"]
            )
        self.assertEqual(code, 0)
        self.assertIn("+ mount", buf.getvalue())

    def test_partition_through_front_door(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(["partition", "--disk", "/dev/sdz", "--size", "50G"])
        self.assertEqual(code, 0)
        self.assertIn("mkpart", buf.getvalue())

    def test_sector_scan_on_image(self) -> None:
        from discdoctor import sector

        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(os.urandom(4 * 1024 * 1024))
            name = fh.name
        try:
            result = sector.scan(name, points=8)
        finally:
            os.unlink(name)
        self.assertEqual(result["summary"]["points"], 8)
        self.assertEqual(result["summary"]["size_bytes"], 4 * 1024 * 1024)
        self.assertEqual(len(result["samples"]), 8)

    def test_view_report(self) -> None:
        from discdoctor import sector, view

        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(os.urandom(1024 * 1024))
            name = fh.name
        try:
            page = view.build_report(sector.scan(name, points=16))
        finally:
            os.unlink(name)
        self.assertIn("Sector map", page)
        self.assertEqual(page.count('class="cell"'), 16)

    def test_dedup_scan_and_link(self) -> None:
        from discdoctor import defrag

        with tempfile.TemporaryDirectory() as td:
            a = Path(td) / "a.bin"
            b = Path(td) / "b.bin"
            payload = os.urandom(4096)
            a.write_bytes(payload)
            b.write_bytes(payload)
            groups = defrag.find_duplicates(td)
            self.assertEqual(len(groups), 1)
            self.assertEqual(groups[0]["wasted_bytes"], 4096)
            _groups, actions = defrag.link_duplicates(td, execute=True)
            self.assertTrue(actions)
            self.assertEqual(os.stat(a).st_ino, os.stat(b).st_ino)
            self.assertEqual(b.read_bytes(), payload)

    def test_defrag_analyze(self) -> None:
        from discdoctor import defrag

        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "f.bin").write_bytes(os.urandom(2048))
            report = defrag.analyze(td)
        self.assertEqual(report["files"], 1)
        self.assertEqual(report["total_bytes"], 2048)
        # filefrag measures extents where the filesystem allows it
        # (ext4 as root); on tmpfs it cannot, and the report says so
        # with a 0 measured count instead of inventing a number.
        self.assertIn(report["measured"], (0, 1))


if __name__ == "__main__":
    unittest.main()
