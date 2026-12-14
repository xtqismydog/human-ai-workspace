"""Foreground observer tests use private temporary data and a fake clock."""
import contextlib
import io
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import after_work as aw


class Clock:
    def __init__(self, events=None):
        self.now = 0
        self.events = events or {}

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        if not 0 < seconds <= 30 or self.now > 6000:
            raise AssertionError("unexpected wait")
        self.now += seconds
        event = self.events.pop(self.now, None)
        if event:
            event()


class AfterWorkTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.root = self.home / "project"
        (self.root / "review").mkdir(parents=True)
        self.note = self.root / "README.md"
        self.note.write_bytes(b"one")
        self.output = self.home / "check.md"

    def run_cli(self, *extra, clock=None, code=0):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            actual = aw.main(["--root", str(self.root), "--idle-minutes", "1", *map(str, extra)],
                             clock=clock or Clock())
        self.assertEqual(actual, code)
        self.assertNotIn(self.home.name, output.getvalue())
        return output.getvalue()

    def test_full_wait_no_unrequested_reads_or_writes(self):
        clock = Clock()
        def snapshot():
            return {p: (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
                    for p in self.home.rglob("*")}
        before = snapshot()
        with patch("builtins.open", side_effect=AssertionError("unexpected read")):
            text = self.run_cli(clock=clock)
        self.assertEqual(clock.now, 60)
        self.assertIn("README.md", text)
        self.assertIn("未比对", text)
        self.assertEqual(before, snapshot())

    def test_default_and_version_inventory(self):
        folder = self.root / "output" / "v2"
        folder.mkdir(parents=True)
        (folder / "draft.dat").write_bytes(b"one")
        clock, output = Clock(), io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(aw.main(["--root", str(self.root), "--duplicates"], clock=clock), 0)
        self.assertEqual(clock.now, 90 * 60)
        self.assertIn("output/v2", output.getvalue())
        self.assertIn("draft.dat", output.getvalue())

    def test_return_to_work_restarts_quiet_interval(self):
        clock = Clock({30: lambda: self.note.write_bytes(b"new version")})
        self.run_cli(clock=clock)
        self.assertEqual(clock.now, 90)

    def test_busy_and_review_lock_both_require_fresh_interval(self):
        for name in (".workspace-busy", "review/.workspace-review.lock"):
            with self.subTest(name=name):
                lock = self.root / name
                clock = Clock({30: lock.touch, 90: lock.unlink})
                self.run_cli(clock=clock)
                self.assertEqual(clock.now, 150)

    def test_change_during_inventory_discards_stale_report(self):
        original = aw.space_report.report
        clock, observed = Clock(), []

        def changing(*args, **kwargs):
            observed.append(clock.now)
            data = original(*args, **kwargs)
            if len(observed) == 1:
                (self.root / "render.mp4").write_bytes(b"finished")
            return data

        with patch.object(aw.space_report, "report", changing):
            text = self.run_cli(clock=clock)
        self.assertEqual(observed, [60, 120])
        self.assertIn("render.mp4", text)

    def test_default_wait_depends_on_io(self):
        for flags, minutes in [([], 60), (["--duplicates"], 90), (["--duplicates", "--idle-minutes", "5"], 5)]:
            clock = Clock()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(aw.main(["--root", str(self.root), *flags], clock), 0)
            self.assertEqual(clock.now, minutes * 60)

    def test_finder_after_quiet_window(self):
        output = self.home / "snapshot.html"
        self.run_cli("--finder", output)
        before = output.read_bytes()
        self.assertIn(b"local-file-finder", before)
        self.assertIn(b"README.md", before)
        self.run_cli("--finder", output, code=2)
        self.assertEqual(output.read_bytes(), before)
        self.run_cli("--finder", self.root / "bad.html", code=2)

    def test_recheck_after_finder(self):
        snapshots = []
        clock = Clock()
        def build(root):
            snapshots.append(clock.now)
            if len(snapshots) == 1:
                self.note.write_bytes(b"second edition")
                return b"stale"
            return b"final"
        with patch.object(aw, "_snapshot", build):
            self.run_cli("--finder", self.home / "snapshot.html", clock=clock)
        self.assertEqual(snapshots, [60, 120])
        self.assertEqual((self.home / "snapshot.html").read_bytes(), b"final")

    def test_duplicates_external_report_and_no_overwrite(self):
        (self.root / "copy.txt").write_bytes(b"one")
        self.assertEqual(self.run_cli("--out", self.output, "--duplicates"), "")
        text = self.output.read_text(encoding="utf-8")
        self.assertNotIn(self.home.name, text)
        self.assertIn("1 组", text)
        self.run_cli("--out", self.output, code=2)
        self.assertEqual(text, self.output.read_text(encoding="utf-8"))
        inside = self.root / "bad.md"
        self.run_cli("--out", inside, code=2)
        self.assertFalse(inside.exists())

    def test_other_writer_creating_output_while_waiting(self):
        clock = Clock({30: lambda: self.output.write_bytes(b"other")})
        self.run_cli("--out", self.output, clock=clock, code=2)
        self.assertEqual(self.output.read_bytes(), b"other")

    def test_reparse_points_are_skipped_and_output_parent_links_rejected(self):
        skipped = self.root / "review"
        (skipped / "hidden.mp4").write_bytes(b"private video")
        external = self.home / "redirect"
        external.mkdir()
        original = Path.lstat

        def mocked(path):
            if path in (skipped, external):
                return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
            return original(path)

        with patch.object(Path, "lstat", mocked):
            self.assertNotIn("hidden.mp4", self.run_cli())
            self.run_cli("--out", external / "report.md", code=2)
        self.assertFalse((external / "report.md").exists())

    def test_cancel_and_invalid_time_do_not_write(self):
        clock = Clock()
        with patch.object(clock, "sleep", side_effect=KeyboardInterrupt):
            self.run_cli("--out", self.output, clock=clock, code=130)
        self.run_cli("--poll-seconds", "nan", "--out", self.output, code=2)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
