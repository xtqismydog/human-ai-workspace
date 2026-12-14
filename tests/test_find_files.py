"""Regression targets specify exact files, including selectable historical results."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "finder", REPO / "skills/human-ai-workspace/scripts/find_files.py")
ff = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ff)


class FinderTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home / "album"
        self.root.mkdir()

    def make(self, name, contents="x"):
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(contents, encoding="utf-8")
        return file

    def scan(self, cap=100, **spec):
        return ff.catalogue([dict(root="album", **spec)], self.home, cap)

    def test_sample_first_result(self):
        rows = ff.catalogue([{"root": "examples/library"}], REPO)
        targets = {"封面": "cover.md", "口播稿": "script.md", "字幕": "captions.srt",
                   "first cut 封面": "work/first-cut/cover.md",
                   "旧稿 口播": "work/first-cut/script.md",
                   "旧版 字幕": "work/first-cut/captions.srt"}
        for q, expected in targets.items():
            with self.subTest(query=q):
                item = ff.search(rows, q, 1)[0]
                self.assertEqual(item["path"], expected)
                self.assertEqual(item["kind"], "history" if "/" in expected else "current")
                self.assertTrue(Path(item["absolute"]).is_file())

    def test_duplicate_names_prioritize_the_live_link(self):
        self.make("README.md", '[最终版](a/讲稿.md "说明")\n[缩略图](a/image(1).jpg)\n'
                  '## 历史版本\n### 五月\n[第二版](b/讲稿.md)\n'
                  '<!-- [弃用资料](d/讲稿.md) -->\n[存档](history/)\n[遗失](gone/)\n')
        self.make("a/讲稿.md")
        self.make("a/image(1).jpg")
        self.make("b/讲稿.md")
        self.make("history/讲稿.md")
        self.make("密钥.txt")
        self.make("api_key.txt")
        data = self.scan(entries=["README.md", "moved.md"])
        self.assertFalse(data["truncated"])
        for q in ("讲稿", "讲稿.md"):
            self.assertEqual(ff.search(data, q, 1)[0]["path"], "a/讲稿.md")
        for q in ("遗失", "moved"):
            self.assertEqual(ff.search(data, q, 1)[0]["kind"], "missing")
        for q in ("第二版", "存档"):
            self.assertEqual(ff.search(data, q, 1)[0]["kind"], "history")
        self.assertEqual(ff.search(data, "缩略图", 1)[0]["kind"], "current")
        for q in ("弃用资料", "密钥", "api_key"):
            self.assertEqual(ff.search(data, q, 1), [])
        self.assertEqual(len(self.scan(entries=[], scan=["a"])["items"]), 2)

    def test_deep_group_and_explicit_local_html(self):
        html = self.make("review/history/deep/index.html")
        self.make("prototype.html")
        self.make("review/history/deep/run.cmd")
        self.make("review/history/deep/plan.svg")
        rows = self.scan(name="公共图书馆", shortcuts=[
            dict(path="review/history/deep/index.html", label="六个选项", aliases=["最新的六种 六套"],
                 kind="history", pin=True, allow_html=True)])
        for q in ("图书馆 最新的六种", "图书馆最新的六种", "图书馆 六套"):
            self.assertEqual(ff.search(rows, q, 1)[0]["href"], html.as_uri())
        self.assertFalse(ff.search(rows, "prototype", 1)[0]["href"])
        self.assertFalse(ff.search(rows, "plan.svg", 1)[0]["href"])
        self.assertEqual(ff.search(rows, "run", 1), [])

    def test_existing_link_missing_and_no_offsite_targets(self):
        self.make("README.md", "[主稿](<a b.pdf#one>) [旧版](old%20file.pdf) [lost](gone.md)\n"
                  "[off](https://example.org/doc.md) [other](../other.md) [server](//server/file.md)\n"
                  "[off](%2f%2fserver/file.md) [code](test.bat)\n```\n[hidden](abc.md)\n```")
        ref = self.make("a b.pdf")
        self.make("old file.pdf")
        self.make(".keys/data.md")
        self.make("credentials.txt")
        self.make("~$temp.docx")
        rows = self.scan()
        self.assertEqual(len(rows["items"]), 4)
        self.assertEqual(ff.search(rows, "主稿", 1)[0]["href"], ref.as_uri())
        self.assertEqual(ff.search(rows, "旧版", 1)[0]["kind"], "history")
        item = ff.search(rows, "lost", 1)[0]
        self.assertEqual((item["kind"], item["href"], item["folder"]), ("missing", "", ""))

    def test_guarded_targets_and_partial_scans(self):
        self.make("sub/file.md")
        self.make("a.txt")
        self.make("b.txt")
        self.assertTrue(self.scan(cap=1)["truncated"])
        with self.assertRaises(ValueError):
            self.scan(shortcuts=[dict(path="../other.pdf", label="no")])
        with self.assertRaises(ValueError):
            ff.local_path("//example/share", self.home)
        original = ff.blocked
        with patch.object(ff, "blocked", side_effect=lambda p: p.name == "sub" or original(p)):
            self.assertFalse(ff.search(self.scan(), "file", 5))

    def test_no_arbitrary_refresh(self):
        self.make("doc.md")
        output = self.home / "finder.html"
        data = self.scan(aliases=["</script><script>alert(1)</script>&"])
        raw = ff.render(data)
        self.assertNotIn(b"</script><script>alert", raw)
        self.assertNotIn(b"__CATALOG_JSON__", raw)
        ff.publish(output, raw, False)
        with self.assertRaises(FileExistsError):
            ff.publish(output, raw, False)
        replacement = ff.render(self.scan())
        ff.publish(output, replacement, True)
        self.assertEqual(output.read_bytes(), replacement)
        output.write_bytes(replacement + b"manual edit")
        with self.assertRaises(ValueError):
            ff.publish(output, raw, True)
        self.assertTrue(output.read_bytes().endswith(b"manual edit"))

    def test_names_and_aliases_never_read_the_drafts(self):
        self.make("publish_ready/short.mp4")
        self.make("note.md", "private body")
        self.make("a/cover.md")
        self.make("review/history/cover.md")
        data = self.scan()
        self.assertEqual(ff.search(data, "成片", 1)[0]["path"], "publish_ready/short.mp4")
        self.assertEqual(ff.search(data, "ＣＯＶＥＲ 旧稿", 1)[0]["kind"], "history")
        self.assertNotIn(b"private body", ff.render(data))
        with self.assertRaises(ValueError):
            ff.search(data, "!?", 3)


if __name__ == "__main__":
    unittest.main()
