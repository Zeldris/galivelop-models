#!/usr/bin/env python3
"""Bump the project version in one step: `pyproject.toml`, `CHANGELOG.md` and the catalog manifest.

Usage: python3 scripts/bump_version.py X.Y.Z [--date YYYY-MM-DD] [--root DIR]

Refuses (exit 1, nothing written) if X.Y.Z is not semver, is not newer than the current one, is already in `CHANGELOG.md` or `catalog/published.json`, or `CHANGELOG.md` has no
`## [Unreleased]` section. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gmod.export import project_version  # noqa: E402

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
VERSION_LINE = re.compile(r'^(version\s*=\s*)"([^"]+)"(\s*(?:#.*)?)$')
UNRELEASED = re.compile(r"^## \[Unreleased\][ \t]*(?=\r?$)", re.M)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def read_text(path: Path) -> str:
    """The text of `path` with its line endings untouched (CRLF stays CRLF)."""
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


def stage_text(path: Path, text: str) -> Path:
    """Write `text` to a temporary file next to `path` and return it (the caller replaces `path` with it)."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return tmp


def write_text(path: Path, text: str) -> None:
    os.replace(stage_text(path, text), path)


def snapshot(path: Path) -> bytes | None:
    return path.read_bytes() if path.exists() else None


def restore(path: Path, data: bytes | None) -> None:
    """Put `path` back as it was (best effort: this runs while handling another error)."""
    try:
        if data is None:
            path.unlink(missing_ok=True)
        else:
            tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
            tmp.write_bytes(data)
            os.replace(tmp, path)
    except OSError:
        pass


def valid_date(text: str) -> bool:
    if not DATE.match(text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def rewrite_version(text: str, new: str) -> str | None:
    """`text` with the `version` line of `[project]` set to `new` (a trailing comment is kept), or None."""
    in_project, done, out = False, False, []
    for line in text.splitlines(keepends=True):
        if line.startswith("["):
            in_project = line.strip() == "[project]"
        elif in_project and not done:
            body = line.rstrip("\r\n")
            m = VERSION_LINE.match(body)
            if m:
                line = f'{m.group(1)}"{new}"{m.group(3)}{line[len(body):]}'
                done = True
        out.append(line)
    return "".join(out) if done else None


def bump(root: Path, new: str, today: str) -> str | None:
    """Do the bump under `root`; returns an error message or None."""
    if not SEMVER.match(new):
        return f"'{new}' is not a semver version (X.Y.Z)"
    if not valid_date(today):
        return f"'{today}' is not a date (YYYY-MM-DD)"
    pyproject = root / "pyproject.toml"
    changelog = root / "CHANGELOG.md"
    try:
        py_text = read_text(pyproject)
        log_text = read_text(changelog)
    except (OSError, UnicodeError) as exc:
        return f"cannot read {exc.filename or 'file'}: {exc}"
    try:
        current = project_version(pyproject)
    except ValueError:
        return "pyproject.toml has no `version = \"...\"` line in [project]"
    if not SEMVER.match(current):
        return f"current version '{current}' is not semver"
    if current == new:
        return f"version {new} is already the current version"
    if tuple(map(int, new.split("."))) < tuple(map(int, current.split("."))):
        return f"version {new} is older than the current version {current}"
    if re.search(rf"^## \[{re.escape(new)}\]", log_text, re.M):
        return f"CHANGELOG.md already has a `## [{new}]` section"
    published = root / "catalog" / "published.json"
    if published.is_file():
        try:
            versions = json.loads(published.read_text(encoding="utf-8")).get("versions", {})
        except (OSError, ValueError, AttributeError):
            versions = {}
        if isinstance(versions, dict) and new in versions:
            return f"catalog/published.json already lists {new}"
    if not UNRELEASED.search(log_text):
        return "CHANGELOG.md has no `## [Unreleased]` section"
    new_py = rewrite_version(py_text, new)
    if new_py is None:
        return "pyproject.toml has no `version = \"...\"` line in [project]"
    nl = "\r\n" if "\r\n" in log_text else "\n"
    new_log = UNRELEASED.sub(f"## [Unreleased]{nl}{nl}## [{new}] - {today}", log_text, count=1)
    from gmod.manifest import publish_version, write_manifest
    catalog = root / "catalog"
    backups = {path: snapshot(path) for path in (catalog / "published.json", catalog / "manifest.json", pyproject, changelog)}
    staged: list[tuple[Path, Path]] = []
    try:
        # the files most likely to fail (permissions) first, into temporaries; nothing real is touched yet
        staged.append((stage_text(pyproject, new_py), pyproject))
        staged.append((stage_text(changelog, new_log), changelog))
        problems = publish_version(catalog, new)  # writes only if the catalog is valid
        if problems:
            return "manifest publish failed: " + "; ".join(f"{p.code} {p.file}" for p in problems)
        write_manifest(catalog, new)
        for tmp, target in staged:
            os.replace(tmp, target)
    except OSError as exc:
        for path, data in backups.items():
            restore(path, data)
        return f"cannot write {exc.filename or 'file'}: {exc}"
    finally:
        for tmp, _ in staged:
            tmp.unlink(missing_ok=True)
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
