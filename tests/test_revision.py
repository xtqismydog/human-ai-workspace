import ctypes
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills/human-ai-workspace/scripts")
)
import revise as r


class TestEdit(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.file = self.root / "通知.docx"
        self.file.write_bytes(b"user draft")
        self.other = self.root / "通知_另一场活动.docx"
        self.other.write_bytes(b"keep")
        self.work = self.root / "work"
        self.pre = r.prepare(self.file, self.work)
        self.job = Path(self.pre["job"])
        self.cand = Path(self.pre["candidate"])
        self.cand.write_bytes(b"approved")
        self.sha = r.check(self.file, self.job)["sha256"]

    def tearDown(self):
        self.assertEqual(self.other.read_bytes(), b"keep")

    def publish(self):
        return r.check(self.file, self.job, self.sha, apply=True)

    def test_stable(self):
        self.publish()
        self.assertEqual(self.file.read_bytes(), b"approved")
        self.assertEqual(Path(self.pre["backup"]).read_bytes(), b"user draft")
        self.assertFalse(self.cand.exists())
        self.assertEqual(
            "verified", r.check(self.file, self.job, self.sha, verify=True)["status"]
        )

    def test_manual_edit(self):
        self.file.write_bytes(b"new typing")
        with self.assertRaises(r.Blocked):
            self.publish()
        self.assertEqual(self.file.read_bytes(), b"new typing")

    def test_office_owner(self):
        lock = self.root / "~$通知.docx"
        lock.write_bytes(b"owner")
        with self.assertRaises(r.Blocked):
            self.publish()
        self.assertTrue(lock.exists() and self.cand.exists())
        self.assertEqual(self.file.read_bytes(), b"user draft")
        lock.unlink()
        self.publish()

    def test_physical_lock(self):
        if os.name != "nt":
            self.skipTest("Windows")

        import ctypes.wintypes as wt

        create = ctypes.windll.kernel32.CreateFileW
        create.argtypes = [
            wt.LPCWSTR,
            wt.DWORD,
            wt.DWORD,
            wt.LPVOID,
            wt.DWORD,
            wt.DWORD,
            wt.HANDLE,
        ]
        create.restype = wt.HANDLE
        handle = create(str(self.file), 0x80000000, 1, None, 3, 128, None)
        self.assertNotIn(handle, [0, None, wt.HANDLE(-1).value])
        try:
            with self.assertRaises(PermissionError):
                self.publish()
            self.assertEqual(self.file.read_bytes(), b"user draft")
            self.assertEqual(self.cand.read_bytes(), b"approved")
        finally:
            ctypes.windll.kernel32.CloseHandle(wt.HANDLE(handle))
        self.publish()

    def test_suffix_bypass(self):
        suffix = self.root / "通知_修改版.docx"
        suffix.write_bytes(self.cand.read_bytes())
        with self.assertRaises(r.Blocked):
            r.check(suffix, self.job, self.sha, apply=True)
        with self.assertRaises(r.Blocked):
            self.publish()
        with self.assertRaises(r.Blocked):
            r.check(self.file, self.job, self.sha, verify=True)
        self.assertTrue(suffix.exists())

    def test_preview_does_not_write(self):
        self.assertEqual(self.file.read_bytes(), b"user draft")

    def test_candidate_modified(self):
        self.cand.write_bytes(b"later")
        with self.assertRaises(r.Blocked):
            self.publish()

    def test_actual_distinct_purpose(self):
        other = self.root / "另一份说明.docx"
        other.write_bytes(b"owned")
        r.check(self.file, self.job, self.sha, apply=True, separate=[other.name])
        self.assertEqual(other.read_bytes(), b"owned")

    def test_prior_backup_changed(self):
        Path(self.pre["backup"]).write_bytes(b"corrupt")
        with self.assertRaises(r.Blocked):
            self.publish()

    def test_lock_collision(self):
        with patch("revise.os.replace", side_effect=PermissionError("busy")):
            with self.assertRaises(PermissionError):
                self.publish()
        self.assertTrue(self.cand.exists())
        self.assertEqual(self.file.read_bytes(), b"user draft")
        self.publish()

    def test_older_job_conflict(self):
        pre = r.prepare(self.file, self.work)
        Path(pre["candidate"]).write_bytes(b"late publish")
        self.publish()
        with self.assertRaises(r.Blocked):
            r.check(self.file, pre["job"])

    def test_second_edit_reuses_archive(self):
        self.publish()
        new = r.prepare(self.file, self.work)
        self.assertEqual(len(list((self.work / "versions").rglob("*.docx"))), 2)
        self.assertEqual(Path(new["backup"]).read_bytes(), b"approved")

    def test_after_switch_duplicate(self):
        self.publish()
        (self.root / "通知（最终稿）.docx").write_bytes(b"copy")
        with self.assertRaises(r.Blocked):
            r.check(self.file, self.job, self.sha, verify=True)

    def test_hardlink(self):
        os.link(self.file, self.root / "alias")
        with self.assertRaises(r.Blocked):
            self.publish()

    def test_noop(self):
        self.cand.write_bytes(self.file.read_bytes())
        with self.assertRaises(r.Blocked):
            r.check(self.file, self.job)


if __name__ == "__main__":
    unittest.main(verbosity=2)
