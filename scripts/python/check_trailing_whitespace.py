"""Check that dataset and organization files have no spaces or tabs at the end of a line.

Every line of every .md file in _datasets/ and _organizations/ must not end in a space or a tab,
and each file must end with a line break. Run it from the repository folder:

    python3 scripts/python/check_trailing_whitespace.py

With no arguments it checks both folders; with file paths, just those files (a file outside the
two folders is skipped). Uses the Python standard library only.
"""

import os
import sys
from pathlib import Path


FOLDERS = ("_datasets", "_organizations")
# GitHub shows at most 10 error annotations per step; the rest are still printed and counted.
MAX_ANNOTATIONS = 10


def in_scope(path):
    return path.suffix == ".md" and path.parts[:1] in [(folder,) for folder in FOLDERS]


def catalog_paths(root=Path(".")):
    """Every .md file under the two folders, found with pathlib so any file name works."""
    return sorted(path.relative_to(root) for folder in FOLDERS for path in (root / folder).rglob("*.md")
                  if path.is_file())


def line_problem(line):
    """Say what is wrong with the end of one line (without its line break), or return None."""
    trailing = line[len(line.rstrip(b" \t")):]
    if not trailing:
        return None
    if b"\t" in trailing:
        return "This line ends with a tab. Delete the tab and any spaces at the end of the line."
    if len(trailing) == 1:
        return "This line ends with a space. Delete the space at the end of the line."
    return (f"This line ends with {len(trailing)} spaces. Delete the spaces at the end of the line. "
            "(In Markdown, two spaces at the end of a line make a line break; this catalog does not use them. "
            "For a new paragraph, leave a blank line; for a line break, write <br>.)")


def check_bytes(data):
    """Return (line number, message) for each problem in a file's contents."""
    if not data:
        return []
    lines = data.split(b"\n")
    missing_newline = lines[-1] != b""
    if not missing_newline:
        lines.pop()
    problems = []
    for number, line in enumerate(lines, start=1):
        # A Windows line ending (\r\n) is a line break, not a trailing space.
        problem = line_problem(line[:-1] if line.endswith(b"\r") else line)
        if problem:
            problems.append((number, problem))
    if missing_newline:
        problems.append((len(lines), "The file does not end with a line break. "
                                     "Add one by pressing Enter at the end of the last line."))
    return problems


def escape(text, attribute=False):
    """Escape text for a GitHub Actions workflow command."""
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if attribute else text


def main(args):
    if args:
        paths = [Path(name) for name in args]
        paths = [path for path in paths if in_scope(path)]
    else:
        paths = catalog_paths()
    annotate = os.environ.get("GITHUB_ACTIONS") == "true"
    found = 0
    files = 0
    for path in paths:
        try:
            problems = check_bytes(path.read_bytes())
        except OSError as error:
            problems = [(None, f"could not read the file: {error.strerror}")]
        files += bool(problems)
        for line, message in problems:
            found += 1
            print(f"{path}, line {line}: {message}" if line else f"{path}: {message}", file=sys.stderr)
            if annotate and found <= MAX_ANNOTATIONS:
                location = f"file={escape(path.as_posix(), True)}" + (f",line={line}" if line else "")
                print(f"::error {location}::{escape(message)}")
    print(f"Checked {len(paths)} file(s) in {' and '.join(folder + '/' for folder in FOLDERS)}.")
    if found:
        print(f"Found {found} problem(s) in {files} file(s), listed above.", file=sys.stderr)
        if annotate and found > MAX_ANNOTATIONS:
            print(f"Only the first {MAX_ANNOTATIONS} are marked on the pull request; "
                  "the full list is in this log.", file=sys.stderr)
        print("Fix the lines named above and push again. To check on your computer first, run\n"
              "python3 scripts/python/check_trailing_whitespace.py from the repository folder.",
              file=sys.stderr)
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
