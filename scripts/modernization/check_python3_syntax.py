#!/usr/bin/env python3
"""Report Python files that cannot be parsed by Python 3.

This is a read-only migration aid. It does not rewrite files or change the
application runtime. Run from the repository root:

    python3 scripts/modernization/check_python3_syntax.py

The initial report is expected to contain findings while the project still
contains Python 2 code.
"""

from __future__ import print_function

import argparse
import ast
import json
import sys
from pathlib import Path


DEFAULT_SOURCE = Path("newfies")


def collect_python_files(source):
    if source.is_file():
        return [source] if source.suffix == ".py" else []
    return sorted(path for path in source.rglob("*.py")
                  if "__pycache__" not in path.parts)


def inspect_file(path, root):
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return {
            "path": str(path.relative_to(root)),
            "line": 0,
            "message": "unable to read as UTF-8: {}".format(exc),
        }

    try:
        ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        return {
            "path": str(path.relative_to(root)),
            "line": exc.lineno or 0,
            "message": exc.msg,
        }
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", default=".", help="repository root (default: current directory)"
    )
    parser.add_argument(
        "--source", default=str(DEFAULT_SOURCE),
        help="Python source directory or file relative to --root"
    )
    parser.add_argument(
        "--json", action="store_true", help="print findings as JSON"
    )
    parser.add_argument(
        "--allow-findings", action="store_true",
        help="return success even when Python 3 syntax findings exist"
    )
    args = parser.parse_args()

    root = Path(args.root).resolve()
    source = (root / args.source).resolve()
    if not source.exists():
        parser.error("source path does not exist: {}".format(source))

    findings = []
    files = collect_python_files(source)
    for path in files:
        finding = inspect_file(path, root)
        if finding:
            findings.append(finding)

    if args.json:
        print(json.dumps({
            "files_scanned": len(files),
            "syntax_findings": len(findings),
            "findings": findings,
        }, indent=2))
    else:
        print("Python files scanned: {}".format(len(files)))
        print("Python 3 syntax findings: {}".format(len(findings)))
        for finding in findings:
            print("{path}:{line}: {message}".format(**finding))

    return 0 if args.allow_findings or not findings else 1


if __name__ == "__main__":
    sys.exit(main())
