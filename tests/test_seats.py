from collections import Counter
from contextlib import redirect_stderr
from itertools import combinations
import io
import json
from pathlib import Path
import tempfile
import unittest

from seats import plan, render, main, sizes


class SeatsTests(unittest.TestCase):
    def test_size(self):
        for n in range(2, 101):
            for cap in range(2, 21):
                result = sizes(n, cap)
                self.assertEqual(sum(result), n)
                self.assertLessEqual(max(result), cap)
                self.assertLessEqual(max(result) - min(result), 1)

    def test_demo(self):
        names = Path("examples/people.txt").read_text(encoding="utf-8").splitlines()
        schedule = plan(names, 3, 3)
        self.assertEqual(schedule["repeats"], 0)
        self.assertEqual(schedule["unique_pairs"], 36)
        self.assertEqual(set(schedule["contacts"].values()), {6})
        self.assertEqual(json.loads(Path("examples/plan.json").read_text(encoding="utf-8")), schedule)

    def test_people_appear_once_per_round(self):
        names = list('ABCDEFGHIJKLM')
        for groups in plan(names, 4, 7)["rounds"]:
            self.assertEqual(sorted(p for g in groups for p in g), names)

    def test_small_group(self):
        result = plan(["A", "B"], 5, 3)
        self.assertEqual(result["repeats"], 2)
        self.assertEqual(result["max_meetings"], 3)

    def test_seed(self):
        self.assertEqual(plan(list('ABCDEF'), 2, 4, 8), plan(list('ABCDEF'), 2, 4, 8))

    def test_invalid(self):
        for bad in (["A", "a"], [], ["A"], ["", "B"], ["\x1b", "B"]):
            with self.assertRaises(ValueError):
                plan(bad, 3, 4)
        for size, rounds, tries in [(1, 3, 5), (3, 0, 5), (3, 2, 0)]:
            with self.assertRaises(ValueError):
                plan(["A", "B"], size, rounds, attempts=tries)

    def test_escaping(self):
        doc = render(plan(["<b>name</b>", "A&B"], 2, 1))
        self.assertIn("&lt;b&gt;name", doc)
        self.assertIn("A&amp;B", doc)

    def test_count_all_repeats(self):
        result = plan(list('ABCDEFGHI'), 4, 8)
        tally = Counter(tuple(sorted(pair)) for groups in result["rounds"]
                        for group in groups for pair in combinations(group, 2))
        self.assertEqual(result["unique_pairs"], len(tally))
        self.assertEqual(result["repeats"], sum(tally.values()) - len(tally))
        self.assertEqual(result["max_meetings"], max(tally.values()))

    def test_source_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "names.txt"
            path.write_text("A\nB\n")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(path), "--json", str(path)]), 2)
            self.assertEqual(path.read_text(), "A\nB\n")
