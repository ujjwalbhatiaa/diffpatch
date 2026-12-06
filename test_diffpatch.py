import subprocess
import sys
import unittest
from pathlib import Path

import diffpatch
from diffpatch import PatchError, apply_patch, parse_patch, unified_diff


class UnifiedDiffTests(unittest.TestCase):
    def test_empty_inputs(self):
        self.assertEqual(apply_patch([], unified_diff([], [])), [])

    def test_no_change_roundtrip(self):
        lines = ["a", "b", "c"]
        self.assertEqual(apply_patch(lines, unified_diff(lines, lines)), lines)

    def test_insert_line(self):
        old = ["a", "c"]
        new = ["a", "b", "c"]
        self.assertEqual(apply_patch(old, unified_diff(old, new)), new)

    def test_delete_line(self):
        old = ["a", "b", "c"]
        new = ["a", "c"]
        self.assertEqual(apply_patch(old, unified_diff(old, new)), new)

    def test_replace_line(self):
        old = ["a", "b", "c"]
        new = ["a", "x", "c"]
        self.assertEqual(apply_patch(old, unified_diff(old, new)), new)

    def test_append_at_end(self):
        old = ["a"]
        new = ["a", "b", "c"]
        self.assertEqual(apply_patch(old, unified_diff(old, new)), new)

    def test_prepend_at_start(self):
        old = ["b", "c"]
        new = ["a", "b", "c"]
        self.assertEqual(apply_patch(old, unified_diff(old, new)), new)

    def test_multiple_hunks(self):
        old = [f"line{i}" for i in range(30)]
        new = old[:]
        new[2] = "changed2"
        new[27] = "changed27"
        new.insert(15, "inserted15")
        self.assertEqual(apply_patch(old, unified_diff(old, new)), new)

    def test_custom_filenames_in_header(self):
        p = unified_diff(["a"], ["b"], fromfile="old.txt", tofile="new.txt")
        self.assertIn("--- old.txt", p)
        self.assertIn("+++ new.txt", p)

    def test_empty_lines_content(self):
        old = ["a", "", "b"]
        new = ["a", "", "", "b"]
        self.assertEqual(apply_patch(old, unified_diff(old, new)), new)

    def test_unicode_content(self):
        old = ["café", "naïve"]
        new = ["café", "résumé"]
        self.assertEqual(apply_patch(old, unified_diff(old, new)), new)


class ParseTests(unittest.TestCase):
    def test_parse_single_hunk(self):
        p = unified_diff(["a", "b"], ["a", "x"], fromfile="f1", tofile="f2")
        fromfile, tofile, hunks = parse_patch(p)
        self.assertEqual(fromfile, "f1")
        self.assertEqual(tofile, "f2")
        self.assertEqual(len(hunks), 1)

    def test_hunk_line_tags(self):
        p = unified_diff(["a", "b"], ["a", "x"])
        _, _, hunks = parse_patch(p)
        tags = {t for t, _ in hunks[0].lines}
        self.assertIn("-", tags)
        self.assertIn("+", tags)

    def test_no_hunks_raises(self):
        with self.assertRaises(PatchError):
            parse_patch("--- a\n+++ b\n")

    def test_bad_hunk_header_raises(self):
        with self.assertRaises(PatchError):
            parse_patch("--- a\n+++ b\n@@ nonsense @@\n")


class ApplyErrorTests(unittest.TestCase):
    def test_context_mismatch(self):
        p = unified_diff(["a", "b", "c"], ["a", "x", "c"])
        with self.assertRaises(PatchError):
            apply_patch(["a", "DIFFERENT", "c"], p)

    def test_removal_mismatch(self):
        p = unified_diff(["gone", "keep"], ["keep"])
        with self.assertRaises(PatchError):
            apply_patch(["other", "keep"], p)

    def test_patch_on_empty_source(self):
        p = unified_diff(["a"], ["a", "b"])
        with self.assertRaises(PatchError):
            apply_patch([], p)


class CliTests(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run(
            [sys.executable, "diffpatch.py", *args],
            capture_output=True, text=True, cwd=Path(__file__).parent,
        )

    def test_diff_and_apply_roundtrip(self):
        tmp = Path(__file__).parent / "_tmp_old.txt"
        tmp2 = Path(__file__).parent / "_tmp_new.txt"
        tmp.write_text("one\ntwo\nthree\n")
        tmp2.write_text("one\n2\nthree\nfour\n")
        try:
            r1 = self._run("diff", str(tmp), str(tmp2))
            self.assertEqual(r1.returncode, 0)
            self.assertIn("-two", r1.stdout)
            patch = Path(__file__).parent / "_tmp.patch"
            patch.write_text(r1.stdout)
            r2 = self._run("apply", str(tmp), str(patch))
            self.assertEqual(r2.returncode, 0)
            self.assertEqual(r2.stdout, "one\n2\nthree\nfour\n")
        finally:
            for f in ("_tmp_old.txt", "_tmp_new.txt", "_tmp.patch"):
                (Path(__file__).parent / f).unlink(missing_ok=True)

    def test_bad_command_returns_2(self):
        self.assertEqual(self._run("nope", "a", "b").returncode, 2)

    def test_missing_file_returns_1(self):
        self.assertEqual(self._run("diff", "nope1", "nope2").returncode, 1)

    def test_output_flag(self):
        tmp = Path(__file__).parent / "_tmp_o.txt"
        out = Path(__file__).parent / "_tmp_out.patch"
        tmp.write_text("x\n")
        try:
            r = self._run("diff", str(tmp), str(tmp), "-o", str(out))
            self.assertEqual(r.returncode, 0)
            self.assertTrue(out.exists())
        finally:
            tmp.unlink(missing_ok=True)
            out.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
