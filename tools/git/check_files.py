#!/usr/bin/env python3
"""Keeps heavy and generated files out of git.

  check_files.py            every tracked file (CI)
  check_files.py --staged   only what is about to be committed (pre-commit hook)

Limits are per blob, in KiB. A file that is really needed and does not fit gets a line in LIMITS.
"""
import fnmatch
import subprocess
import sys

DEFAULT = 512
LIMITS = [                      # first match wins
    ("*.kicad_pcb", 8192),      # text, compresses about 4:1
    ("*.kicad_sch", 1024),
    ("projects/*/cad/drawings/*.pdf", 1536),
    ("projects/*/cad/img/*.gif", 1024),
    ("lib/3dmodels/*", 2048),
]


def git(*args: str, stdin: str | None = None) -> str:
    return subprocess.run(["git", *args], input=stdin, capture_output=True, text=True, check=True).stdout


def main() -> int:
    if "--staged" in sys.argv:
        names = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split("\0")
    else:
        names = git("ls-files", "-z").split("\0")
    names = [n for n in names if n]
    if not names:
        return 0
    bad = [f"{n}: matches .gitignore, attach it to a release instead"
           for n in git("ls-files", "-ciz", "--exclude-standard").split("\0") if n in set(names)]
    ask = "".join(f":{n}\n" for n in names)
    sizes = git("cat-file", "--batch-check=%(objectsize)", stdin=ask).splitlines()
    for name, size in zip(names, sizes, strict=True):
        limit = next((kib for pat, kib in LIMITS if fnmatch.fnmatch(name, pat)), DEFAULT)
        if int(size) > limit * 1024:
            bad.append(f"{name}: {int(size) // 1024} KiB, limit {limit} KiB")
    print("\n".join(bad), end="\n" if bad else "", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
