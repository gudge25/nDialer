#!/usr/bin/env python3
"""Read-only inventory of legacy Django APIs and runtime settings.

This is a triage aid, not a proof of incompatibility or a migration tool.
It scans source text without importing the application or changing files.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

RULES = [
    ("urlconf.patterns", r"^\s*from\s+django\.conf\.urls\s+import\s+.*\bpatterns\b|^\s*urlpatterns\s*=\s*patterns\s*\("),
    ("urlconf.url", r"^\s*from\s+django\.conf\.urls\s+import\s+.*\burl\b"),
    ("urlconf.urlresolvers", r"^\s*from\s+django\.core\.urlresolvers\s+import\b"),
    ("translation.ugettext", r"^\s*from\s+django\.utils\.translation\s+import\s+.*\bugettext(?:_lazy)?\b"),
    ("encoding.force_unicode", r"^\s*from\s+django\.utils\.encoding\s+import\s+.*\bforce_unicode\b"),
    ("removed.django_importlib", r"^\s*from\s+django\.utils\s+import\s+importlib\b"),
    ("templates.legacy_context_processors", r"django\.core\.context_processors"),
    ("templates.render_to_response", r"\brender_to_response\s*\("),
    ("templates.request_context", r"\bRequestContext\s*\("),
    ("middleware.old_setting", r"^\s*MIDDLEWARE_CLASSES\s*="),
    ("templates.old_dirs_setting", r"^\s*TEMPLATE_DIRS\s*="),
    ("templates.old_processors_setting", r"^\s*TEMPLATE_CONTEXT_PROCESSORS\s*="),
    ("auth.session_auth_middleware", r"SessionAuthenticationMiddleware"),
    ("auth.profile_module", r"^\s*AUTH_PROFILE_MODULE\s*="),
    ("orm.commit_on_success", r"\bcommit_on_success\b"),
    ("orm.get_query_set", r"\bget_query_set\s*\("),
    ("orm.old_loading_api", r"django\.db\.models\.loading"),
    ("compat.django_six", r"django\.utils\.six"),
    ("signals.providing_args", r"\bproviding_args\s*="),
    ("forms.nullboolean", r"\bNullBooleanField\b"),
    ("admin.old_media_prefix", r"^\s*ADMIN_MEDIA_PREFIX\s*="),
]

LEGACY_PACKAGES = {
    "django", "celery", "django-celery", "kombu", "djangorestframework",
    "south", "psycopg2", "redis", "django-redis-cache", "django-bower",
    "django-dajaxice-ng", "django-dajax-ng", "django-audiofield",
}

def uncommented_lines(path: Path):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        return
    for number, line in enumerate(lines, 1):
        stripped = line.lstrip()
        if not stripped or stripped.startswith("#"):
            continue
        yield number, line

def scan(root: Path):
    findings = {name: [] for name, _ in RULES}
    source_files = list((root / "newfies").rglob("*.py"))
    for path in source_files:
        rel = path.relative_to(root).as_posix()
        for number, line in uncommented_lines(path) or ():
            for name, pattern in RULES:
                if re.search(pattern, line):
                    findings[name].append({
                        "file": rel,
                        "line": number,
                        "source": line.strip()[:220],
                    })

    requirements = []
    req_root = root / "requirements"
    if req_root.exists():
        for path in sorted(req_root.rglob("*.txt")):
            for number, line in uncommented_lines(path) or ():
                item = line.strip()
                if not item or item.startswith(("-r ", "--")) or item.startswith(("git+", "http:")):
                    continue
                match = re.match(r"([A-Za-z0-9_.-]+)", item)
                if match:
                    name = match.group(1).lower().replace("_", "-")
                    if name in LEGACY_PACKAGES:
                        requirements.append({
                            "file": path.relative_to(root).as_posix(),
                            "line": number,
                            "requirement": item[:220],
                        })
    return {
        "source_files_scanned": len(source_files),
        "finding_categories": {
            name: {"count": len(items), "examples": items[:8]}
            for name, items in findings.items() if items
        },
        "legacy_dependency_pins": requirements,
        "limitations": [
            "Text search can include false positives and does not resolve imports or runtime behavior.",
            "Only the listed legacy API patterns and requirements files are checked.",
            "A zero count does not prove compatibility with Django 5.2.",
        ],
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = scan(args.root.resolve())
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print("Python files scanned:", report["source_files_scanned"])
        for name, item in report["finding_categories"].items():
            print(f"{name}: {item['count']}")
            for example in item["examples"]:
                print(f"  {example['file']}:{example['line']}: {example['source']}")
        print("Legacy dependency pins:", len(report["legacy_dependency_pins"]))
        for item in report["legacy_dependency_pins"]:
            print(f"  {item['file']}:{item['line']}: {item['requirement']}")

if __name__ == "__main__":
    main()
