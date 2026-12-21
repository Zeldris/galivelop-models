"""Manifest of the catalog files and the published-versions registry (H7; stdlib plus the vendored `gart`, no network).

`build_manifest(root, version)` fingerprints what `validate_catalog` reads (`COVERED_TOP` and `COVERED_DIRS`: `licenses.json`,
`memory-rules.json`, `stores.json`, `models/*.json`, `machines/*.json`), not every `*.json`; `check_published` reports what breaks
invariant 4 (a published catalog does not change without a version bump), with the stable codes `manifest.*`.
"""
from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from gart.canon import CanonError, content_hash, file_hash, loads_strict

from gmod.catalog import Problem, exists, json_files

MANIFEST_KIND = "gmod.manifest/0"
MANIFEST_FILE = "manifest.json"
PUBLISHED_FILE = "published.json"
PUBLISHED_KIND = "gmod.published/0"
BASE_PUBLISHED = f"origin/main:catalog/{PUBLISHED_FILE}"  # what `check_additions_only` compares against
COVERED_TOP = ("licenses.json", "memory-rules.json", "stores.json")
COVERED_DIRS = ("models", "machines")


@dataclass(frozen=True)
class Manifest:
    """The fingerprints of a catalog: `files` maps a posix path relative to the root to `sha256:<hex>`."""
    catalog_version: str
    files: dict = field(hash=False, compare=True)
    digest: str

    def to_dict(self) -> dict:
        return {"kind": MANIFEST_KIND, "catalogVersion": self.catalog_version, "files": dict(self.files), "digest": self.digest}


def catalog_files(root: str | Path) -> list[str]:
    """Posix paths (relative to `root`) of the files the manifest covers, sorted: `licenses.json`, `memory-rules.json`, `stores.json`,
    `models/*.json` and `machines/*.json`, exactly what `validate_catalog` reads (nothing nested, nothing else).
    Raises `OSError` if one of them cannot be looked at."""
    root = Path(root)
    found = [p for name in COVERED_TOP for p in [root / name]]
    for sub in COVERED_DIRS:
        if not (root / sub).is_symlink():
            found.extend(json_files(root / sub))
    return sorted({p.relative_to(root).as_posix() for p in found if stat.S_ISREG(_mode(p))})


def _mode(path: str | Path) -> int:
    """The `lstat` mode of `path`, 0 if it is not there; any other `OSError` is raised."""
    try:
        return os.lstat(path).st_mode
    except (FileNotFoundError, NotADirectoryError):
        return 0


def _walk_error(exc: OSError) -> None:
    if not isinstance(exc, (FileNotFoundError, NotADirectoryError)):
        raise exc


def symlinks(root: str | Path) -> list[str]:
    """Posix paths (relative to `root`) of every symbolic link, file or directory, under `root`, sorted.
    Raises `OSError` if part of the tree cannot be read."""
    root = Path(root)
    found = []
    for base, dirs, names in os.walk(root, onerror=_walk_error, followlinks=False):
        for name in dirs + names:
            if stat.S_ISLNK(_mode(os.path.join(base, name))):
                found.append((Path(base) / name).relative_to(root).as_posix())
    return sorted(found)


def build_manifest(root: str | Path, version: str) -> Manifest:
    root = Path(root)
    files = {rel: file_hash(root / rel) for rel in catalog_files(root)}
    return Manifest(version, files, content_hash(files))


def write_manifest(root: str | Path, version: str) -> Manifest:
    """Build the manifest and write `root/manifest.json` (sorted keys, indent 2, final newline)."""
    manifest = build_manifest(root, version)
    text = json.dumps(manifest.to_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    (Path(root) / MANIFEST_FILE).write_text(text, encoding="utf-8")
    return manifest


def _read(path: Path, rel: str, problems: list[Problem]):
    try:
        return loads_strict(path.read_text(encoding="utf-8"))
    except (CanonError, UnicodeDecodeError, OSError) as exc:
        problems.append(Problem(rel, "", getattr(exc, "code", "catalog.read"), {"reason": str(exc)}))
        return None


def _published_kind(pub) -> Problem | None:
    """The problem of `pub` (the parsed `published.json`) not being a `gmod.published/0` document, if it is not one."""
    if not isinstance(pub, dict):
        return Problem(PUBLISHED_FILE, "", "manifest.published_object", {})
    if pub.get("kind") == PUBLISHED_KIND:
        return None
    return Problem(PUBLISHED_FILE, "/kind", "manifest.published_kind", {"found": repr(pub.get("kind"))})


def _base_problem(base) -> Problem | None:
    """The same for the base of `check_additions_only`, which must also have an object as `versions`."""
    if not isinstance(base, dict):
        return Problem(BASE_PUBLISHED, "", "manifest.base_object", {})
    if base.get("kind") != PUBLISHED_KIND:
        return Problem(BASE_PUBLISHED, "/kind", "manifest.base_kind", {"found": repr(base.get("kind"))})
    if not isinstance(base.get("versions"), dict):
        return Problem(BASE_PUBLISHED, "/versions", "manifest.base_versions", {})
    return None


def check_published(root: str | Path, version: str) -> list[Problem]:
    """The problems of invariant 4: missing or stale manifest, wrong version, a published version whose digest changed."""
    root = Path(root)
    problems: list[Problem] = [Problem(link, "", "manifest.symlink", {"path": link}) for link in symlinks(root)]
    path = root / MANIFEST_FILE
    if not exists(path):
        return problems + [Problem(MANIFEST_FILE, "", "manifest.missing", {})]
    doc = _read(path, MANIFEST_FILE, problems)
    if doc is None:
        return problems
    built = build_manifest(root, version)
    stored = doc.get("files") if isinstance(doc, dict) else None
    if not isinstance(stored, dict) or not all(isinstance(v, str) for v in stored.values()):
        problems.append(Problem(MANIFEST_FILE, "/files", "manifest.stale", {"added": sorted(built.files), "removed": [], "changed": []}))
    else:
        added = sorted(set(built.files) - set(stored))
        removed = sorted(set(stored) - set(built.files))
        changed = sorted(k for k in built.files if k in stored and stored[k] != built.files[k])
        if added or removed or changed or doc.get("digest") != built.digest:
            problems.append(Problem(MANIFEST_FILE, "", "manifest.stale", {"added": added, "removed": removed, "changed": changed}))
    if not isinstance(doc, dict) or doc.get("catalogVersion") != version:
        problems.append(Problem(MANIFEST_FILE, "/catalogVersion", "manifest.version",
                                {"manifest": doc.get("catalogVersion") if isinstance(doc, dict) else None, "project": version}))
    pub_path = root / PUBLISHED_FILE
    if exists(pub_path):
        before = len(problems)
        pub = _read(pub_path, PUBLISHED_FILE, problems)
        if len(problems) == before and (wrong := _published_kind(pub)):
            return problems + [wrong]
        versions = pub.get("versions") if isinstance(pub, dict) else None
        if isinstance(versions, dict) and version in versions and versions[version] != built.digest:
            problems.append(Problem(PUBLISHED_FILE, f"/versions/{version}", "manifest.published_changed",
                                    {"version": version, "published": versions[version], "digest": built.digest}))
    return problems


def check_additions_only(root: str | Path, base: dict) -> list[Problem]:
    """The problems of `published.json` being "additions only" against `base` (its document in the protected branch):
    `manifest.published_removed` for a version that is gone and `manifest.published_changed` (`published` is the old
    digest, `digest` the new one) for one that changed."""
    # Fail closed: a malformed base would otherwise let any removal or rewrite through.
    if wrong := _base_problem(base):
        return [wrong]
    old = base["versions"]
    problems: list[Problem] = []
    pub = None
    if exists(Path(root) / PUBLISHED_FILE):
        pub = _read(Path(root) / PUBLISHED_FILE, PUBLISHED_FILE, problems)
        if not problems and (wrong := _published_kind(pub)):
            return [wrong]
    new = pub.get("versions") if isinstance(pub, dict) else None
    if not isinstance(new, dict):
        new = {}
    for version in sorted(old):
        if version not in new:
            problems.append(Problem(PUBLISHED_FILE, f"/versions/{version}", "manifest.published_removed", {"version": version}))
        elif new[version] != old[version]:
            problems.append(Problem(PUBLISHED_FILE, f"/versions/{version}", "manifest.published_changed",
                                    {"version": version, "published": old[version], "digest": new[version]}))
    return problems


def publish_version(root: str | Path, version: str) -> list[Problem]:
    """Add `version` with the current digest to `published.json` (created if missing); nothing is written and
    `manifest.published_changed` is reported if the version is already there with another digest."""
    root = Path(root)
    problems: list[Problem] = [Problem(link, "", "manifest.symlink", {"path": link}) for link in symlinks(root)]
    if not problems:
        from gmod.catalog import validate_catalog
        problems = validate_catalog(root)
    if problems:
        return problems  # the later check would fail: do not record a version that cannot be published
    digest = build_manifest(root, version).digest
    path = root / PUBLISHED_FILE
    doc = {"kind": PUBLISHED_KIND, "versions": {}}
    if exists(path):
        doc = _read(path, PUBLISHED_FILE, problems)
        if problems:
            return problems
        if wrong := _published_kind(doc):
            return [wrong]
        if not isinstance(doc.get("versions"), dict):
            return [Problem(PUBLISHED_FILE, "/versions", "manifest.published_versions", {})]
    versions = doc["versions"]
    if version in versions:
        if versions[version] == digest:
            return []
        return [Problem(PUBLISHED_FILE, f"/versions/{version}", "manifest.published_changed",
                        {"version": version, "published": versions[version], "digest": digest})]
    versions[version] = digest
    tmp = path.with_name(f".{PUBLISHED_FILE}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return []
