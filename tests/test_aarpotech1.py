"""Front-door tests for the Aarpotech1 organs built for this package."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from aarpotech1 import cookie, cpu, ram, survey, updater


class SurveyTest(unittest.TestCase):
    def test_survey_maps_a_fixture_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = Path(tmp) / "Documents"
            docs.mkdir()
            (docs / "letter.txt").write_text("dear linux")
            (docs / "photo.jpg").write_bytes(b"\xff\xd8" * 50)
            pics = Path(tmp) / "Pictures"
            pics.mkdir()
            (pics / "cat.png").write_bytes(b"\x89PNG" * 25)
            manifest = survey.survey(tmp)
            self.assertGreaterEqual(manifest["total_files"], 3)
            self.assertEqual(manifest["by_category"]["documents"]["files"], 1)
            self.assertEqual(manifest["by_category"]["pictures"]["files"], 2)
            report = survey.human_report(manifest)
            self.assertIn("WHERE YOUR DATA IS", report)


class CookieTest(unittest.TestCase):
    def test_cut_moves_junk_to_the_recycle_bin(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cache = home / ".cache" / "thumbnails"
            cache.mkdir(parents=True)
            (cache / "thumb.png").write_bytes(b"x" * 100)
            items = cookie.analyze(home)
            self.assertTrue(any(i["label"] == "Thumbnail cache" for i in items))
            moved = cookie.cut([i for i in items if i["label"] == "Thumbnail cache"], home)
            self.assertEqual(len(moved), 1)
            self.assertFalse(cache.exists())
            trashed = Path(moved[0]["to"])
            self.assertTrue(trashed.exists())
            info = home / ".local" / "share" / "Trash" / "info" / (trashed.name + ".trashinfo")
            self.assertTrue(info.exists())


class RamCpuTest(unittest.TestCase):
    def test_ram_analyze_shape(self):
        report = ram.analyze()
        self.assertIn("verdict", report)
        self.assertIn("zones", report)

    def test_cpu_status_shape(self):
        status = cpu.status()
        self.assertIn("cores", status)


class UpdaterTest(unittest.TestCase):
    def test_good_hash_verifies_and_bad_hash_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = Path(tmp) / "pkg.zip"
            payload.write_bytes(b"life-bolt-payload")
            good = hashlib.sha256(b"life-bolt-payload").hexdigest()
            out = Path(tmp) / "out.zip"
            updater.download_and_verify(payload.as_uri(), good, out)
            self.assertTrue(out.exists())
            with self.assertRaises(ValueError):
                updater.download_and_verify(payload.as_uri(), "0" * 64, Path(tmp) / "out2.zip")
            feed = Path(tmp) / "feed.json"
            feed.write_text(json.dumps({"version": "9.9.9", "package_url": payload.as_uri(),
                                        "sha256": good}))
            status = updater.check(str(feed))
            self.assertTrue(status["update_available"])
            self.assertEqual(status["latest"], "9.9.9")


if __name__ == "__main__":
    unittest.main()
