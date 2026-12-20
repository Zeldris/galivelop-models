#!/usr/bin/env python3
"""Bump the project version in one step: `pyproject.toml`, `CHANGELOG.md` and the catalog manifest.

Usage: python3 scripts/bump_version.py X.Y.Z [--date YYYY-MM-DD] [--root DIR]

Refuses (exit 1, nothing written) if X.Y.Z is not semver, equals the current version or `CHANGELOG.md` has no
`## [Unreleased]` section. Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
VERSION_LINE = re.compile(r'^version = "([^"]*)"$', re.M)
UNRELEASED = re.compile(r"^## \[Unreleased\][ \t]*$", re.M)


def bump(root: Path, new: str, today: str) -> str | None:
    """Do the bump under `root`; returns an error message or None."""
    if not SEMVER.match(new):
        return f"'{new}' is not a semver version (X.Y.Z)"
    pyproject = root / "pyproject.toml"
    changelog = root / "CHANGELOG.md"
    try:
        py_text = pyproject.read_text(encoding="utf-8")
        log_text = changelog.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return f"cannot read {exc.filename or 'file'}: {exc}"
    found = VERSION_LINE.search(py_text)
    if not found:
        return "pyproject.toml has no `version = \"...\"` line"
    if found.group(1) == new:
        return f"version {new} is already the current version"
    if not UNRELEASED.search(log_text):
        return "CHANGELOG.md has no `## [Unreleased]` section"
    new_py = VERSION_LINE.sub(f'version = "{new}"', py_text, count=1)
    new_log = UNRELEASED.sub(f"## [Unreleased]\n\n## [{new}] - {today}", log_text, count=1)
    from gmod.manifest import publish_version, write_manifest
    catalog = root / "catalog"
    problems = publish_version(catalog, new)  # writes only if the catalog is valid
    if problems:
        return "manifest publish failed: " + "; ".join(f"{p.code} {p.file}" for p in problems)
    write_manifest(catalog, new)
    pyproject.write_text(new_py, encoding="utf-8")
    changelog.write_text(new_log, encoding="utf-8")
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", help="new version, X.Y.Z")
    parser.add_argument("--date", default=date.today().isoformat(), help="release date (default: today)")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)
    error = bump(args.root, args.version, args.date)
    if error:
        print(f"bump_version: {error}", file=sys.stderr)
        return 1
    print(f"bump_version: {args.version} (pyproject.toml, CHANGELOG.md, catalog manifest)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
