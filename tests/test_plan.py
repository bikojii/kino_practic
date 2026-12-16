import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path
from shutil import copytree

from planner import plan, overlaps
from run import ROOT, load, prepare, save


class TestPlan(unittest.TestCase):
    def setUp(self):
        self.data = load(ROOT / "data")
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        prepare(self.db, self.data)
        self.halls = self.data["halls"]
        self.films = {f["id"]: f for f in self.data["films"]}
        self.req = self.data["requests"]
        self.rows = plan(self.halls, self.films, self.req)

    def test_reference(self):
        with (ROOT / "tests/expected.csv").open(encoding="utf-8") as file:
            self.assertEqual(list(csv.reader(file))[1:], [list(map(str, r)) for r in self.rows])

    def test_touch_both_sides(self):
        self.assertFalse(overlaps([(600, 715)], 715, 800))
        self.assertFalse(overlaps([(600, 715)], 510, 600))

    def test_containment(self):
        self.assertTrue(overlaps([(600, 715)], 590, 720))
        self.assertTrue(overlaps([(600, 715)], 610, 700))

    def test_one_minute(self):
        self.assertTrue(overlaps([(600, 715)], 714, 790))

    def test_open(self):
        slots = [dict(self.req[0], start=s) for s in ("479", "480")]
        self.assertEqual([r[1] for r in plan(self.halls, self.films, slots)], ["HOURS", "OK"])

    def test_after_close(self):
        req = dict(self.req[12], start="1291")
        self.assertEqual(plan(self.halls, self.films, [req])[0][1], "HOURS")

    def test_order_halls(self):
        self.assertEqual(plan(self.halls[::-1], self.films, self.req), self.rows)

    def test_priority(self):
        pair = self.req[7:9]
        self.assertEqual([r[1] for r in plan(self.halls, self.films, pair)], ["OK", "BUSY"])
        self.assertEqual([r[2] for r in plan(self.halls, self.films, pair[::-1])], ["H3", "H4"])

    def test_format(self):
        self.assertEqual(plan(self.halls[:1], self.films, [self.req[5]])[0][1], "UNSUITABLE")

    def test_forbidden_overlap(self):
        save(self.db, "python", self.rows[:1])
        with self.assertRaisesRegex(sqlite3.IntegrityError, "overlap"):
            save(self.db, "python", [("R03", "OK", "H1", 775, 790)])

    def test_bad_finish(self):
        with self.assertRaisesRegex(sqlite3.IntegrityError, "invalid screening"):
            save(self.db, "python", [("R01", "OK", "H1", 699, 714)])

    def test_foreign_key(self):
        with self.assertRaises(sqlite3.IntegrityError):
            save(self.db, "python", [("X", "BUSY", "", "", "")])

    def test_duplicate(self):
        save(self.db, "python", self.rows)
        with self.assertRaises(sqlite3.IntegrityError):
            save(self.db, "python", self.rows[:1])

    def test_summary(self):
        for engine in ("java", "python"):
            save(self.db, engine, self.rows)
        self.assertEqual(self.db.execute("SELECT COUNT(*), SUM(demand), SUM(capacity) "
                                         "FROM schedule GROUP BY engine").fetchall(),
                         [(9, 615, 840)] * 2)

    def test_bad_date(self):
        with tempfile.TemporaryDirectory() as temp:
            path = copytree(ROOT / "data", Path(temp) / "data")
            file = path / "requests.csv"
            file.write_text(file.read_text().replace("2026-12-19", "2026-02-30"))
            with self.assertRaises(ValueError):
                load(path)


if __name__ == "__main__":
    unittest.main()
