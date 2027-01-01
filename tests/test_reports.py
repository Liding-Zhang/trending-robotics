"""Regression tests for published PDF retention."""
from datetime import date, timedelta
from pathlib import Path
import json
from tempfile import TemporaryDirectory
import unittest

from scripts.report import CJK_FONT, dashboard_url, save_reports
from scripts import collect
from unittest.mock import patch


class ReportArchiveTests(unittest.TestCase):
    def test_gaps_and_same_day_corrections(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp)
            reports = site / "reports"
            expected = {}
            start = date(2026, 12, 20)
            for revision, offset in enumerate((0, 1, 3, 6, 10, 11, 14, 18, 18, 25)):
                day = start + timedelta(days=offset)
                content = f"edition {day}, revision {revision}".encode()
                expected[str(day)] = content
                if len(expected) > 7:
                    del expected[min(expected)]

                editions = save_reports(site, day, content, b"zh " + content)
                self.assertEqual(editions, sorted(expected, reverse=True))
                for folder, prefix in [(reports, b""), (reports / "zh", b"zh ")]:
                    self.assertEqual(
                        {p.stem: p.read_bytes() for p in folder.glob("*.pdf")},
                        {key: prefix + value for key, value in {**expected, "latest": content}.items()},
                    )

    def test_incomplete_pair_is_not_listed(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp)
            day = date(2026, 12, 31)
            save_reports(site, day, b"en", b"zh")
            (site / "reports/zh/2026-12-31.pdf").unlink()
            editions = save_reports(site, day + timedelta(days=1), b"en2", b"zh2")
            self.assertEqual(editions, ["2027-01-01"])
            self.assertFalse((site / "reports/2026-12-31.pdf").exists())

    def test_language_and_field_links(self):
        for zh, lang in [(True, "zh"), (False, "en")]:
            self.assertEqual(
                dashboard_url("/", zh, "leaderboard", category="SLAM & Vision"),
                f"/?lang={lang}&category=SLAM+%26+Vision#leaderboard",
            )


@unittest.skipUnless(Path(CJK_FONT).is_file(), "Install fonts-wqy-microhei for the publishing test")
class PublishTests(unittest.TestCase):
    def test_bilingual_snapshot(self):
        project = {"name": "robot/example", "stars": 200, "category": "Simulation",
                   "created": "2026-12-01", "history": [2] * 30}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            site = root / "docs"
            site.mkdir()
            (site / "assets").mkdir()
            for name in ("favicon.png", "studio.jpg"):
                (site / "assets" / name).symlink_to(collect.SITE / "assets" / name)
            with patch.object(collect, "SITE", site), patch.object(collect, "ROOT", root):
                collect.publish([project], [], date(2027, 1, 1), "owner/trends")
            data = json.loads((site / "data.json").read_text())
            self.assertEqual(data["reports"], ["2027-01-01"])
            self.assertEqual(data["fieldsZh"]["Simulation"], "仿真")
            for lang, readme, directory, poster in [
                ("en", "README.md", "reports", "weekly.png"),
                ("zh", "README.zh-CN.md", "reports/zh", "weekly-zh.png"),
            ]:
                page = (root / readme).read_text()
                self.assertIn(f"?lang={lang}&mode=rising#leaderboard", page)
                self.assertIn(f"{directory}/latest.pdf?v={data['reportVersion']}", page)
                self.assertIn(poster, page)
                self.assertTrue((site / "assets" / poster).is_file())
                pdf = (site / directory / "latest.pdf").read_bytes()
                self.assertTrue(pdf.startswith(b"%PDF"))
                self.assertEqual(pdf, (site / directory / "2027-01-01.pdf").read_bytes())
                self.assertEqual(b"WenQuanYi" in pdf, lang == "zh")


if __name__ == "__main__":
    unittest.main()
