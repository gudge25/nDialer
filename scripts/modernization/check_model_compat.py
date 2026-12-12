#!/usr/bin/env python3
"""Read-only inventory of Django model-layer migration risks.

This scanner parses Python source without importing the application. It is a
triage tool: findings require manual review and are not an automatic migration.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path

RELATION_FIELDS = {"ForeignKey", "OneToOneField", "ManyToManyField"}
REQUIRES_ON_DELETE = {"ForeignKey", "OneToOneField"}
GENERIC_FIELDS = {"GenericForeignKey", "GenericRelation"}
SIGNALS = {"connect", "disconnect"}


def _attribute_name(node):
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return ""


def scan(root):
    source_root = root / "newfies"
    files = sorted(source_root.rglob("*.py")) if source_root.exists() else []
    report = {
        "source_files_scanned": 0,
        "relation_fields": [],
        "generic_relations": [],
        "signal_registrations": [],
        "transaction_usage": [],
        "model_lifecycle_overrides": [],
        "parse_errors": [],
        "limitations": [
            "Static AST inventory only; aliases, dynamic declarations and imported base classes may be unresolved.",
            "A missing on_delete argument is a migration review item, not proof of the desired deletion policy.",
            "The scanner does not inspect live PostgreSQL constraints or production data.",
        ],
    }
    for path in files:
        relative = path.relative_to(root).as_posix()
        if "/migrations/" in relative or "/south_migrations/" in relative:
            continue
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=relative)
        except (OSError, UnicodeError, SyntaxError) as exc:
            report["parse_errors"].append({"file": relative, "error": str(exc)})
            continue
        report["source_files_scanned"] += 1
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = _attribute_name(node.func)
            if name in RELATION_FIELDS:
                has_on_delete = any(keyword.arg == "on_delete" for keyword in node.keywords)
                report["relation_fields"].append({
                    "file": relative, "line": node.lineno, "field": name,
                    "explicit_on_delete": has_on_delete,
                    "requires_on_delete": name in REQUIRES_ON_DELETE,
                })
            elif name in GENERIC_FIELDS:
                report["generic_relations"].append({
                    "file": relative, "line": node.lineno, "field": name,
                })
            elif name in SIGNALS and isinstance(node.func, ast.Attribute):
                report["signal_registrations"].append({
                    "file": relative, "line": node.lineno, "operation": name,
                })
            elif name == "atomic":
                report["transaction_usage"].append({
                    "file": relative, "line": node.lineno,
                })
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for decorator in node.decorator_list:
                    if _attribute_name(decorator) == "atomic":
                        report["transaction_usage"].append({
                            "file": relative, "line": decorator.lineno,
                        })
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in {"save", "delete"}:
                report["model_lifecycle_overrides"].append({
                    "file": relative, "line": node.lineno, "method": node.name,
                })
    report["summary"] = {
        "relation_fields": len(report["relation_fields"]),
        "missing_explicit_on_delete": sum(item["requires_on_delete"] and not item["explicit_on_delete"] for item in report["relation_fields"]),
        "generic_relations": len(report["generic_relations"]),
        "signal_registrations": len(report["signal_registrations"]),
        "transaction_usage": len(report["transaction_usage"]),
        "model_lifecycle_overrides": len(report["model_lifecycle_overrides"]),
        "parse_errors": len(report["parse_errors"]),
    }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = scan(args.root.resolve())
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print("Model-layer Python files scanned:", report["source_files_scanned"])
        for key, value in report["summary"].items():
            print("{}: {}".format(key, value))
        for item in report["relation_fields"]:
            if not item["explicit_on_delete"]:
                print("missing on_delete: {}:{} {}".format(item["file"], item["line"], item["field"]))


if __name__ == "__main__":
    main()
