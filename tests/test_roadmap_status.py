"""The roadmap row of a task says "hecho" exactly when its spec (docs/tasks/<id>.md) says "hecho"."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROW = re.compile(r"^\| (H\d+) \|.*\| ([^|]*?) \|\s*$")


def _done(text: str) -> bool:
    return text.strip().lower().startswith("hecho")


class RoadmapStatusTest(unittest.TestCase):
    def test_done_in_spec_and_roadmap_agree(self):
        rows = {}
        for line in (ROOT / "docs" / "roadmap.md").read_text(encoding="utf-8").splitlines():
            m = ROW.match(line)
            if m:
                rows[m.group(1)] = m.group(2)
        specs = sorted((ROOT / "docs" / "tasks").glob("H*.md"))
        self.assertTrue(specs)
        for spec in specs:
            tid = spec.stem
            m = re.search(r"^- \*\*Estado:\*\* (.*)$", spec.read_text(encoding="utf-8"), re.M)
            self.assertIsNotNone(m, f"{tid}: no Estado line")
            self.assertIn(tid, rows, f"{tid}: no roadmap row")
            self.assertEqual(_done(m.group(1)), _done(rows[tid]),
                             f"{tid}: spec says {m.group(1)!r}, roadmap says {rows[tid]!r}")


if __name__ == "__main__":
    unittest.main()
