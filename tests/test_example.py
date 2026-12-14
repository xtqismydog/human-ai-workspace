"""Exercise the README path from a fresh local directory."""
from pathlib import Path
import re
import sys
import subprocess
import tempfile
import unittest
from urllib.parse import unquote
import json

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/human-ai-workspace/scripts/workspace_helper.py"


class HandoffExample(unittest.TestCase):
    def test_example_is_reproducible_and_older_bytes_are_reachable(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp).resolve() / "demo"
            py = [sys.executable, "-B", "-S", "-X", "utf8"]
            command = py + [str(ROOT / "examples/start.py"), str(target)]
            first = subprocess.run(command, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            entry = target / "review/current/ACCEPTANCE_NOTE.md"
            saved = entry.read_bytes()
            again = subprocess.run(command, capture_output=True)
            self.assertNotEqual(again.returncode, 0)
            self.assertEqual(saved, entry.read_bytes())
            data = json.loads(subprocess.check_output(py + [str(CLI), "recall", "--root", str(target)]))
            self.assertEqual(len(data["current"]), 3)
            self.assertEqual(len(data["sessions"]), 2)
            for item in data["current"]:
                f = target / item["target"]
                self.assertEqual(f.read_bytes(), (ROOT / "examples/library" / f.name).read_bytes())
            old = target / data["sessions"][-1]["rounds"][0]["page"]
            prior = ROOT / "examples/library/work/first-cut/cover.md"
            found = []
            for page in [entry, *target.rglob("REVIEW.md")]:
                for href in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                    linked = (page.parent / unquote(href)).resolve()
                    self.assertTrue(linked.is_file(), linked)
                    if page == old:
                        found.append(linked.read_bytes())
            self.assertIn(prior.read_bytes(), found)
            self.assertNotEqual(prior.read_bytes(), (ROOT / "examples/library/cover.md").read_bytes())
