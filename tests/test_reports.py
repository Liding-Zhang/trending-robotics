"""Regression tests for published PDF retention."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.report import save_reports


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

                editions = save_reports(site, day, content)
                self.assertEqual(editions, sorted(expected, reverse=True))
                self.assertEqual(
                    {p.stem: p.read_bytes() for p in reports.iterdir()},
                    {**expected, "latest": content},
                )


if __name__ == "__main__":
    unittest.main()
