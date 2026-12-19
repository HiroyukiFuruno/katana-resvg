"""変更した実装ファイルの200行上限を検査する。"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

LIMIT = 200
EXTENSIONS = {
    ".rs", ".py", ".sh", ".bash", ".zsh", ".ps1", ".js", ".ts", ".tsx",
    ".jsx", ".mjs", ".mts", ".cjs", ".c", ".h", ".cpp", ".cc", ".mm",
    ".hpp", ".swift", ".just", ".tf",
}

def git(*args: str) -> list[Path]:
    output = subprocess.check_output(["git", *args])
    return [Path(item) for item in output.decode().split("\0") if item]


def changed_paths(base: str) -> list[Path]:
    if base == "worktree":
        return git("diff", "--no-renames", "HEAD", "--name-only", "--diff-filter=AMT", "-z") + git(
            "ls-files", "-z", "--others", "--exclude-standard"
        )
    if not base.strip("0"):
        return git("ls-files", "-z")
    return git("diff", "--no-renames", base, "HEAD", "--name-only", "--diff-filter=AMT", "-z")


def check(paths: list[Path]) -> list[str]:
    failures = []
    for path in paths:
        if path.suffix.lower() not in EXTENSIONS or not path.is_file():
            continue
        count = len(path.read_bytes().splitlines())
        if count > LIMIT:
            failures.append(f"{path}: {count} > {LIMIT}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("base", nargs="?", help="base revision for the changed-file diff")
    parser.add_argument("--paths", nargs="*", type=Path, help="check these paths directly")
    args = parser.parse_args()
    if args.paths is not None:
        paths = args.paths
    elif args.base:
        paths = changed_paths(args.base)
    else:
        paths = changed_paths("worktree")
    failures = check(paths)
    for failure in failures:
        print(failure, file=sys.stderr)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
