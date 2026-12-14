"""Test the reading paths and break-even arithmetic without a model or network."""

import contextlib
from fractions import Fraction
import io
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import benchmark as bench


class BenchmarkTests(unittest.TestCase):
    def test_example_baselines_and_exclusion_of_transfer_brief(self):
        # Pin the published byte counts so a fixture edit prompts a fresh measurement.
        read = Path.read_bytes
        seen = []

        def capture(path):
            seen.append(path.relative_to(bench.LIBRARY).as_posix())
            return read(path)

        with patch.object(Path, "read_bytes", capture):
            rows = bench.measure(bench.LIBRARY)
        self.assertEqual(rows["all"], (12, 2713, None))
        self.assertEqual(rows["guided"], (4, 1127, None))
        self.assertEqual(rows["direct"], (3, 381, None))
        self.assertNotIn("transfer.md", seen)
        self.assertIn("work/first-cut/cover.md", seen)
        self.assertIn("work/east-gate/check.md", seen)
        self.assertEqual(len(seen), len(set(seen)))

    def test_broken_current_link_invalidates_the_guided_comparison(self):
        read = Path.read_bytes

        def without_link(path):
            return read(path).replace(b"](cover.md)", b"](missing.md)")

        with patch.object(Path, "read_bytes", without_link):
            with self.assertRaisesRegex(ValueError, "cover.md"):
                bench.measure(bench.LIBRARY)

    def test_positive_net_requires_more_than_exact_break_even(self):
        # 8 - 3 - 0.1 * 3 = 4.7, so exactly ten reads only repay the overhead.
        self.assertEqual(bench.payoff(8, 3, 47, Fraction("0.1"), 3, 10),
                         (Fraction("4.7"), 0, 11))
        self.assertEqual(bench.payoff(8, 3, 47, Fraction("0.1"), 3, 11)[1],
                         Fraction("4.7"))

    def test_no_net_gain_for_a_cheaper_baseline_or_full_fallback(self):
        self.assertEqual(bench.payoff(3, 4, 5, 0, 9, 10), (-1, -15, None))
        self.assertEqual(bench.payoff(8, 4, 0, 1, 4, 10), (0, 0, None))
        self.assertEqual(bench.payoff(8, 4, 0, 0, 4, 0), (4, 0, 1))

    def test_default_cli_uses_only_bytes(self):
        stdout = io.StringIO()
        with patch.dict(sys.modules, {"tiktoken": None}), contextlib.redirect_stdout(stdout):
            self.assertEqual(bench.main([]), 0)
        output = stdout.getvalue()
        self.assertNotIn("o200k_base", output)
        self.assertRegex(output, r"All\s+1586\s+1586\s+1\b")
        self.assertRegex(output, r"Direct \(known paths\)\s+-746\s+-746\s+never")

    def test_token_mode_sums_independent_encodings_and_models_in_tokens(self):
        # A one-token-per-file stub makes unit mixups and concatenation observable.
        encoder = SimpleNamespace(encode_ordinary=lambda text: [1])

        def load(name):
            self.assertEqual(name, "o200k_base")
            return encoder

        stdout = io.StringIO()
        fake = SimpleNamespace(get_encoding=load)
        args = ["--tokens", "--runs", "3", "--fixed-cost", "12",
                "--fallback-probability", "0.5", "--fallback-cost", "4"]
        with patch.dict(sys.modules, {"tiktoken": fake}), contextlib.redirect_stdout(stdout):
            self.assertEqual(bench.main(args), 0)
        output = stdout.getvalue()
        self.assertRegex(output, r"Guided\s+4\s+1127\s+4\b")
        self.assertRegex(output, r"All\s+6\s+6\s+3\b")

    def test_invalid_model_inputs_are_rejected(self):
        for option, value in (("--runs", "-1"), ("--fixed-cost", "-1"),
                              ("--fallback-cost", "-1"), ("--fallback-probability", "1.1"),
                              ("--fallback-probability", "nan"), ("--fallback-probability", "-0.1")):
            with self.subTest(option=option, value=value), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exc:
                    bench.main([option, value])
                self.assertEqual(exc.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
