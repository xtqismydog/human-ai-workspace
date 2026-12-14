"""Run with python -B -S -m unittest discover -s tests from the repository root."""
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import find_notes as fn


class FindNotesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.a = self.home / "项目甲"
        self.b = self.home / "项目乙"
        self.a.mkdir()
        self.b.mkdir()

    def put(self, name, text):
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8-sig")

    def test_cli_two_projects_same_basename_utf8_no_writes(self):
        self.put("项目甲/README.md", "# 设计\n看封面\n")
        self.put("项目乙/README.md", "# 封面\n修改过标题")

        def snapshot():
            return {p: (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
                    for p in self.home.rglob("*")}

        original = snapshot()
        raw = subprocess.check_output([
            sys.executable, "-B", "-S", "-X", "utf8", fn.__file__,
            "--root", self.a, "--root", self.b, "--query", "封面"])
        result = json.loads(raw.decode("utf-8"))
        self.assertIn("封面".encode(), raw)
        self.assertNotIn(self.home.name.encode(), raw)
        self.assertEqual(snapshot(), original)
        self.assertEqual([(m["project"], m["path"], m["line"], m["heading"])
                          for m in result["matches"]],
                         [("项目甲", "README.md", 2, "设计"), ("项目乙", "README.md", 1, "封面")])

    def test_only_predefined_and_explicit_notes_no_crawl(self):
        self.put("项目甲/PROJECT_CARD.md", "a+b")
        self.put("项目甲/review/current/ACCEPTANCE_NOTE.md", "A+B")
        self.put("项目甲/work/README.md", "A+B")
        self.put("项目甲/work/note.md", "a+b")
        with patch.object(os, "scandir", side_effect=AssertionError("unexpected crawl")):
            result = fn.search([self.a], "a+B", ["work/note.md"])
        self.assertEqual([m["path"] for m in result["matches"]],
                         ["PROJECT_CARD.md", "review/current/ACCEPTANCE_NOTE.md", "work/note.md"])
        self.assertEqual(fn.search([self.a], "a.*")["matches"], [])

    def test_comments_code_link_destinations_and_absolute_paths_are_hidden(self):
        self.put("项目甲/README.md", (
            "<!-- private\nprivate -->\n"
            "~~~ps\nprivate\n~~~\n"
            "\x60\x60\x60text\nprivate\n\x60\x60\x60\n"
            "    private\n"
            "[id]: relative/private\n"
            "## [封面](<C:/private files/file(1).md>) <!-- private -->\n"
            "[封面](relative/private(2).png) 已修改\n"
            "封面 C:\\private dir\\main\n"
            "封面 /Users/private/main\n"
            "封面 https://private.local/\n"))
        result = fn.search([self.a], "封面")
        self.assertEqual(len(result["matches"]), 5)
        self.assertIn("已修改", result["matches"][1]["excerpt"])
        self.assertEqual(fn.search([self.a], "private")["matches"], [])
        self.assertNotIn("private", json.dumps(result))

    def test_traversal_invalid_notes_and_network_roots_are_rejected(self):
        for name in ("../secret.md", "..\\secret.md", "a/../../escape.md",
                     "/other.md", "C:\\other.md", "a.txt", "a:stream.md", "\\\\server\\x.md"):
            with self.subTest(name=name), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as failure:
                    fn.main(["--root", str(self.a), "--note", name, "--query", "x"])
                self.assertEqual(failure.exception.code, 2)
        with self.assertRaises(ValueError):
            fn.search(["//host/share"], "x")

    def test_directory_reparse_point_and_file_symlink_are_not_read(self):
        self.put("项目甲/README.md", "hidden")
        self.put("项目甲/review/current/ACCEPTANCE_NOTE.md", "hidden")
        original = Path.lstat

        def fake(path):
            if path == self.a / "review":
                return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
            if path == self.a / "README.md":
                return SimpleNamespace(st_mode=stat.S_IFLNK)
            if self.a / "review" in path.parents:
                self.fail("followed a reparse point")
            return original(path)

        with patch.object(Path, "lstat", fake), patch("builtins.open", side_effect=AssertionError):
            result = fn.search([self.a], "hidden")
        self.assertEqual(result["status"], "partial")
        self.assertEqual(len(result["issues"]), 2)
        self.assertEqual(result["matches"], [])

    def test_limit_excerpt_length_and_empty_project(self):
        self.assertEqual(fn.search([self.b], "x")["status"], "ok")
        self.put("项目甲/README.md", "a" * 300 + "target" + "b" * 300 + "\ntarget")
        result = fn.search([self.a], "target", limit=1)
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["matches"]), 1)
        excerpt = result["matches"][0]["excerpt"]
        self.assertIn("target", excerpt)
        self.assertLessEqual(len(excerpt), 142)


if __name__ == "__main__":
    unittest.main()
