import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from check_trailing_whitespace import MAX_ANNOTATIONS, check_bytes


SCRIPT = Path(__file__).with_name("check_trailing_whitespace.py").resolve()
CLEAN = "---\ntitle: Example\nnotes: >\n  Some text\n  on two lines.\n---\n"
# The plain run must not inherit GITHUB_ACTIONS=true when this suite itself runs in Actions.
PLAIN = {**os.environ, "GITHUB_ACTIONS": "false"}
ACTIONS = {**os.environ, "GITHUB_ACTIONS": "true"}


def run(root, *args, env=PLAIN):
    return subprocess.run([sys.executable, SCRIPT, *args], cwd=root, capture_output=True, text=True, env=env)


def write(root, name, contents):
    path = Path(root) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(contents.encode("utf-8"))


class TrailingWhitespaceTest(unittest.TestCase):
    def test_clean_file_passes(self):
        self.assertEqual(check_bytes(CLEAN.encode()), [])
        self.assertEqual(check_bytes(b""), [])

    def test_each_problem_is_found_on_its_line(self):
        for contents, line, start in (
            ("---\ntitle: Example \n---\n", 2, "This line ends with a space."),
            ("---\ntitle: Example\t\n---\n", 2, "This line ends with a tab."),
            ("---\ntitle: Example\n---\nSome text  \nmore\n", 4, "This line ends with 2 spaces."),
            ("---\ntitle: Example\n---", 3, "The file does not end with a line break."),
        ):
            with self.subTest(contents=contents):
                problems = check_bytes(contents.encode())
                self.assertEqual(len(problems), 1, problems)
                self.assertEqual(problems[0][0], line)
                self.assertTrue(problems[0][1].startswith(start), problems[0][1])

    def test_double_space_message_says_how_to_break_a_line(self):
        [(_, message)] = check_bytes(b"text  \n")
        self.assertIn("<br>", message)
        self.assertIn("blank line", message)

    def test_windows_line_endings_are_not_trailing_spaces(self):
        self.assertEqual(check_bytes(CLEAN.replace("\n", "\r\n").encode()), [])
        self.assertEqual(check_bytes(b"one\r\ntwo \r\n"), [(2, check_bytes(b"x \n")[0][1])])

    def test_whole_folders_are_checked_and_other_files_ignored(self):
        with TemporaryDirectory() as root:
            write(root, "_datasets/clean.md", CLEAN)
            write(root, "_datasets/bad space.md", "---\ntitle: Example \n---\n")
            write(root, "_organizations/æ-org.md", "---\ntitle: Org\n---\n\ttext\t\n")
            write(root, "_datasets/notes.txt", "not markdown \n")
            write(root, "about.md", "outside the catalog \n")
            write(root, "_dataset_categories/other.md", "outside the catalog \n")
            result = run(root)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Checked 3 file(s)", result.stdout)
            self.assertIn("_datasets/bad space.md, line 2: This line ends with a space.", result.stderr)
            self.assertIn("_organizations/æ-org.md, line 4: This line ends with a tab.", result.stderr)
            self.assertIn("Found 2 problem(s) in 2 file(s)", result.stderr)
            self.assertNotIn("about.md", result.stderr)
            self.assertNotIn("other.md", result.stderr)
            self.assertNotIn("notes.txt", result.stderr)
            self.assertNotIn("::error", result.stdout)

            # Named files outside the two folders are skipped too.
            self.assertEqual(run(root, "about.md", "_datasets/clean.md").returncode, 0)

    def test_clean_folders_exit_zero(self):
        with TemporaryDirectory() as root:
            write(root, "_datasets/clean.md", CLEAN)
            write(root, "_organizations/org.md", CLEAN)
            result = run(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")

    def test_github_actions_marks_the_line(self):
        with TemporaryDirectory() as root:
            write(root, "_datasets/new, data.md", "---\ntitle: Example\nnotes: text \n---\n")
            result = run(root, env=ACTIONS)
            self.assertEqual(result.returncode, 1)
            message = "This line ends with a space. Delete the space at the end of the line."
            self.assertIn(f"::error file=_datasets/new%2C data.md,line=3::{message}\n", result.stdout)
            self.assertIn(f"_datasets/new, data.md, line 3: {message}", result.stderr)
            self.assertIn("python3 scripts/python/check_trailing_whitespace.py", result.stderr)

    def test_annotations_are_capped_but_every_problem_is_counted(self):
        with TemporaryDirectory() as root:
            write(root, "_datasets/many.md", "x \n" * (MAX_ANNOTATIONS + 5))
            result = run(root, env=ACTIONS)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.count("::error"), MAX_ANNOTATIONS)
            self.assertEqual(result.stderr.count("This line ends with a space."), MAX_ANNOTATIONS + 5)
            self.assertIn(f"Found {MAX_ANNOTATIONS + 5} problem(s) in 1 file(s)", result.stderr)


if __name__ == "__main__":
    unittest.main()
