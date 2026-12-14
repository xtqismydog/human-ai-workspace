"""Only synthetic inputs under temporary directories are used."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import importlib.util

SCRIPT = Path(__file__).resolve().parents[1] / "skills/human-ai-workspace/scripts/handoff.py"
SPEC = importlib.util.spec_from_file_location("handoff", SCRIPT)
handoff = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(handoff)


class HandoffTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.root = self.base / "project"
        (self.root / "work").mkdir(parents=True)
        self.brief = self.root / "NOTE.md"
        self.brief.write_text("# 交接\n原片请从素材库取回。", encoding="utf-8")
        self.artifact = self.root / "work" / "封面.txt"
        self.artifact.write_bytes(b"selected")
        self.original = self.root / "raw.mp4"
        self.original.write_bytes(b"not selected")
        self.out = self.base / "capsule.zip"

    def cli(self, *extra, code=0):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            actual = handoff.main(["--root", str(self.root), "--brief", "NOTE.md", *map(str, extra)])
        self.assertNotIn(self.base.name, output.getvalue())
        self.assertEqual(actual, code, output.getvalue())
        return json.loads(output.getvalue())

    def test_preview_no_writes_then_verify_selected_bytes_only(self):
        before = {f: f.stat().st_mtime_ns for f in self.base.rglob("*")}
        selected = ["--include", "work/封面.txt"]
        plan = self.cli(*selected)
        self.assertEqual(before, {f: f.stat().st_mtime_ns for f in self.base.rglob("*")})
        self.assertEqual(plan["status"], "preview")
        self.assertEqual(plan["total_bytes"], self.brief.stat().st_size + self.artifact.stat().st_size)
        saved = self.cli(*selected, "--out", self.out)
        self.assertEqual(saved["status"], "verified")
        self.assertTrue(saved["output_verified"])
        with zipfile.ZipFile(self.out) as archive:
            expected = {"START.md": self.brief, "files/work/封面.txt": self.artifact}
            self.assertEqual(archive.namelist(), [*expected, "SHA256SUMS"])
            sums = archive.read("SHA256SUMS").decode("utf-8")
            for name, file in expected.items():
                self.assertEqual(archive.read(name), file.read_bytes())
                self.assertIn(f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {name}\n", sums)
            self.assertNotIn("raw.mp4", sums)
            self.assertNotIn(self.base.name, sums)

    def test_reject_escape_hidden_credential_directory_and_duplicates(self):
        (self.base / "outside").write_bytes(b"outside")
        (self.root / ".hidden").write_bytes(b"hidden")
        (self.root / "credentials.json").write_bytes(b"private")
        for name in ("../outside", "..\\outside", str(self.artifact), "work", "NOTE.md",
                     ".hidden", "credentials.json", r"C:\project\secret", "work:stream"):
            with self.subTest(name=name):
                self.cli("--include", name, "--out", self.out, code=2)
                self.assertFalse(self.out.exists())

    def test_output_must_be_new_and_external(self):
        inside = self.root / "work" / "package.zip"
        self.cli("--out", inside, code=2)
        self.assertFalse(inside.exists())
        self.out.write_bytes(b"previous")
        self.cli("--out", self.out, code=2)
        self.assertEqual(self.out.read_bytes(), b"previous")

    def test_over_budget_lists_every_selection_but_writes_nothing(self):
        with self.original.open("wb") as file:
            file.truncate(8 * 1024 * 1024)
        args = ("--include", "raw.mp4", "--include", "work/封面.txt", "--out", self.out)
        failed = self.cli(*args, code=2)
        self.assertEqual(failed["excess_bytes"], self.brief.stat().st_size + self.artifact.stat().st_size)
        self.assertEqual([f["source"] for f in failed["files"]], ["NOTE.md", "raw.mp4", "work/封面.txt"])
        self.assertFalse(self.out.exists())
        self.assertEqual(self.cli(*args, "--max-mib", 9)["status"], "verified")

    def test_invalid_plain_text_brief_is_not_written(self):
        for content in (b"", b"\x00binary", b"\xff"):
            self.brief.write_bytes(content)
            self.cli("--out", self.out, code=2)
            self.assertFalse(self.out.exists())

    def test_links_and_windows_attributes_are_rejected(self):
        original = Path.lstat
        for mode, flags in [(stat.S_IFLNK, 0), (stat.S_IFREG, 0x400), (stat.S_IFREG, 0x1000),
                            (stat.S_IFREG, 0x2)]:
            def fake(path):
                if path == self.artifact:
                    return SimpleNamespace(st_file_attributes=flags, st_mode=mode, st_nlink=1)
                return original(path)

            with patch.object(Path, "lstat", fake):
                self.cli("--include", "work/封面.txt", "--out", self.out, code=2)
                self.assertFalse(self.out.exists())

    def test_reject_real_hard_link(self):
        try:
            os.link(self.original, self.root / "alias")
        except OSError as exc:
            self.skipTest(type(exc).__name__)
        self.cli("--include", "alias", "--out", self.out, code=2)
        self.assertFalse(self.out.exists())

    def test_tampered_reread_is_not_reported_as_verified(self):
        original = handoff._digest

        def mismatch(stream, *args):
            return "wrong" if isinstance(stream, zipfile.ZipExtFile) else original(stream, *args)

        with patch.object(handoff, "_digest", mismatch):
            failed = self.cli("--out", self.out, code=2)
        self.assertEqual(failed["status"], "error")
        self.assertFalse(failed["output_verified"])
        self.assertIn("SHA-256", failed["error"])


if __name__ == "__main__":
    unittest.main()
