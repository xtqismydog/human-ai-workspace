"""Run with python -B -S -m unittest discover -s tests from the repository root with discovery."""
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import space_report as sr


class InventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def put(self, name, content=b"same"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_metadata_uses_no_content_reads_and_limits_largest(self):
        old = self.put("work/early.MP4", b"biggest")
        ts = time.time() - 100 * 86400
        os.utime(old, (ts, ts))
        self.put("brief.pdf")
        self.put("draft.pdf")
        with patch("builtins.open", side_effect=AssertionError("unexpected content read")):
            r = sr.report(self.root, top=1)
        self.assertEqual(r["status"], "ok")
        self.assertNotIn("duplicate_groups", r)
        self.assertEqual((r["files"], r["logical_bytes"]), (3, 15))
        self.assertEqual(r["by_type"]["video"]["logical_bytes"], 7)
        self.assertEqual(r["by_modified_age"]["90d_or_more"]["files"], 1)
        self.assertEqual([f["path"] for f in r["largest"]], ["work/early.MP4"])

    def test_exact_match_skips_unique_sizes_and_empty_files(self):
        self.put("one.mov")
        self.put("副本/二.mp4")
        self.put("3", b"else")
        self.put("unique", b"12345")
        self.put("empty", b"")
        self.put("empty2", b"")
        with patch.object(sr, "_digest", wraps=sr._digest) as digest:
            r = sr.report(self.root, duplicates=True, top=0)
        self.assertEqual(digest.call_count, 3)
        self.assertEqual(r["files"], 6)
        self.assertEqual(r["largest"], [])
        self.assertEqual(r["duplicate_groups"], [
            {"bytes_each": 4, "repeated_logical_bytes": 4,
             "paths": ["one.mov", "副本/二.mp4"]}])

    def test_hash_collision_still_compares_every_byte(self):
        self.put("a", b"0" * sr.CHUNK + b"A")
        self.put("b", b"0" * sr.CHUNK + b"B")
        self.put("c", b"0" * sr.CHUNK + b"A")
        with patch.object(sr, "_digest", return_value=b"collision"):
            r = sr.report(self.root, True)
        self.assertEqual([g["paths"] for g in r["duplicate_groups"]], [["a", "c"]])

    def test_hard_link_is_not_a_duplicate(self):
        original = self.put("a")
        try:
            os.link(original, self.root / "alias")
        except OSError as exc:
            self.skipTest(type(exc).__name__)
        r = sr.report(self.root, True)
        self.assertEqual((r["files"], r["logical_bytes"]), (1, 4))
        self.assertEqual(r["skipped"]["hard_link_alias"], 1)
        self.assertEqual(r["repeated_logical_bytes"], 0)

    def test_matching_three_folders_counts_the_primary_once(self):
        self.put("chat/file.zip", b"same")
        self.put("chat/file(1).zip", b"diff")
        self.put("work/name.txt", b"same")
        self.put("published/video.mov", b"same")
        self.put("work/ignored.txt", b"rare")
        self.put("published/ignored.txt", b"rare")
        before = list(self.root.rglob("*"))
        with patch.object(sr, "_digest", return_value=b"collision"):
            result = sr.compare(self.root / "chat", [self.root / "work", self.root / "published"])
        self.assertEqual(result["matched_primary_bytes"], 4)
        self.assertEqual(result["cross_folder_matches"], [
            {"primary": ["file.zip"], "other": ["1/name.txt", "2/video.mov"], "bytes_each": 4}])
        self.assertEqual(before, list(self.root.rglob("*")))
        with self.assertRaises(ValueError):
            sr.compare(self.root, [self.root / "chat"])

    def test_alias_across_folders_is_not_an_independent_copy(self):
        src = self.put("one/file")
        (self.root / "two").mkdir()
        try:
            os.link(src, self.root / "two/alias")
        except OSError as exc:
            self.skipTest(type(exc).__name__)
        r = sr.compare(self.root / "one", [self.root / "two"])
        self.assertEqual(r["matched_primary_bytes"], 0)
        self.assertEqual(r["cross_folder_matches"], [])

    def test_links_inside_and_outside_the_folder_are_accounted_for(self):
        original = self.put("month/a")
        try:
            os.link(original, self.root / "month/a(1)")
            os.link(original, self.root / "elsewhere")
        except OSError as exc:
            self.skipTest(type(exc).__name__)
        r = sr.report(self.root / "month", show_links=True)
        self.assertEqual((r["paths"], r["files"], r["alias_bytes"]), (2, 1, 4))
        self.assertEqual(r["files_with_unseen_links"], 1)
        self.assertEqual(r["link_groups"][0]["reported_links"], 3)
        self.assertCountEqual(r["link_groups"][0]["paths"], ["a", "a(1)"])
        self.assertEqual(sr.report(self.root)["files_with_unseen_links"], 0)
        self.assertNotIn("link_groups", sr.report(self.root))

    def test_link_reparse_and_offline_entries_are_not_descended(self):
        for name in ("offline", "junction", "symlink"):
            self.put(name + "/file")
        original = Path.lstat

        def fake(path):
            modes = {"symlink": (stat.S_IFLNK, 0), "junction": (stat.S_IFDIR, 0x400),
                     "offline": (stat.S_IFDIR, 0x1000)}
            if path.parent == self.root and path.name in modes:
                mode, attr = modes[path.name]
                return SimpleNamespace(st_mode=mode, st_file_attributes=attr)
            return original(path)

        with patch.object(Path, "lstat", fake):
            r = sr.report(self.root, True)
            with self.assertRaises(ValueError):
                sr.report(self.root / "junction")
        self.assertEqual(r["files"], 0)
        self.assertEqual(r["skipped"], {"link_or_reparse_point": 2, "offline": 1})

    def test_change_after_hashing_disqualifies_the_bucket(self):
        first = self.put("a")
        self.put("b")
        original = sr._digest

        def changing(item):
            value = original(item)
            if item.path == first:
                first.write_bytes(b"changed")
            return value

        with patch.object(sr, "_digest", changing):
            r = sr.report(self.root, True)
        self.assertEqual(r["status"], "partial")
        self.assertEqual(r["duplicate_groups"], [])
        self.assertEqual(r["issues"][0]["error"], "ChangedDuringScan")

    def test_open_failure_preserves_unaffected_groups_and_redacts_path(self):
        denied = self.put("a")
        self.put("b")
        self.put("c")
        original = sr._opener

        def deny(path, flags):
            if Path(path) == denied:
                raise PermissionError(str(denied))
            return original(path, flags)

        with patch.object(sr, "_opener", deny):
            r = sr.report(self.root, True)
        self.assertEqual(r["status"], "partial")
        self.assertEqual(r["issues"], [{"path": "a", "stage": "hash", "error": "PermissionError"}])
        self.assertEqual(r["duplicate_groups"][0]["paths"], ["b", "c"])
        self.assertNotIn(self.root.name, json.dumps(r))

    def test_missing_and_empty_roots_are_rejected(self):
        for root in ("", str(self.root / "missing")):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(sr.main(["--root", root]), 2)
            self.assertEqual(json.loads(output.getvalue())["status"], "error")
            self.assertNotIn(self.root.name, output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            sr.main([])

    def test_cli_leaves_tree_and_mtimes_unchanged(self):
        self.put("demo.mp4")
        self.put("sub/copy.mov")

        def snapshot():
            return {p: (p.lstat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
                    for p in self.root.rglob("*")}

        old, output = snapshot(), io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(sr.main(["--duplicates", "--root", str(self.root)]), 0)
        self.assertEqual(old, snapshot())
        self.assertEqual(json.loads(output.getvalue())["repeated_logical_bytes"], 4)
        self.assertNotIn(self.root.name, output.getvalue())


if __name__ == "__main__":
    unittest.main()
