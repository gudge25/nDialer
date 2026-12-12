#!/usr/bin/env python3
"""Read-only inventory of Django REST Framework 2.x APIs needing review.

This is a triage scanner, not a code migrator or a proof of runtime failure.
It scans Python source text under newfies/ and never imports application code.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

RULES = [
    ("request.data", r"\\brequest\\.DATA\\b"),
    ("serializer.object", r"\\bserializer\\.object\\b|\\bself\\.object\\b"),
    ("serializer.init_data", r"\\b(?:self|serializer)\\.init_data\\b"),
    ("serializer.from_native", r"\\bfrom_native\\s*\\("),
    ("serializer.to_native", r"\\bto_native\\s*\\("),
    ("serializer.legacy_field", r"\\bserializers\\.Field\\s*\\("),
    ("view.pre_save", r"^\\s*def\\s+pre_save\\s*\\("),
    ("view.legacy_authentication_attr", r"^\\s*authentication\\s*="),
    ("view.legacy_permissions_attr", r"^\\s*permissions\\s*="),
    ("serializer.get_fields_legacy_signature", r"^\\s*def\\s+get_fields\\s*\\(self\\s*,\\s*\\*args"),
    ("action.missing_detail_review", r"@action\\s*\\(\\s*methods\\s*="),
]

def uncommented_lines(path):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return
    for number, line in enumerate(lines, 1):
        stripped = line.lstrip()
        if stripped and not stripped.startswith("#"):
            yield number, line

def scan(root):
    source_root = root / "newfies"
    files = sorted(source_root.rglob("*.py")) if source_root.exists() else []
    findings = {name: [] for name, _ in RULES}
    for path in files:
        relative = path.relative_to(root).as_posix()
        for number, line in uncommented_lines(path) or ():
            for name, pattern in RULES:
                if re.search(pattern, line):
                    findings[name].append({
                        "file": relative,
                        "line": number,
                        "source": line.strip()[:220],
                    })
    return {
        "source_files_scanned": len(files),
        "finding_categories": {
            name: {"count": len(items), "examples": items[:10]}
            for name, items in findings.items() if items
        },
        "limitations": [
            "Text search may include false positives and does not resolve symbols or runtime behavior.",
            "The action decorator check flags all legacy-style declarations for manual detail/method review.",
            "A zero count does not prove DRF 3 compatibility or preserve API behavior.",
        ],
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = scan(args.root.resolve())
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print("Python files scanned:", report["source_files_scanned"])
        for name, item in report["finding_categories"].items():
            print("{}: {}".format(name, item["count"]))
            for example in item["examples"]:
                print("  {}:{}: {}".format(example["file"], example["line"], example["source"]))

if __name__ == "__main__":
    main()
