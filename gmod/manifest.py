"""Manifest of the catalog files and the published-versions registry (H7; stdlib plus the vendored `gart`, no network).

`build_manifest(root, version)` fingerprints what `validate_catalog` reads (`COVERED_TOP` and `COVERED_DIRS`: `licenses.json`,
`memory-rules.json`, `models/*.json`, `machines/*.json`), not every `*.json`; `check_published` reports what breaks
invariant 4 (a published catalog does not change without a version bump), with the stable codes `manifest.*`.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from gart.canon import CanonError, content_hash, file_hash, loads_strict

from gmod.catalog import Problem

MANIFEST_KIND = "gmod.manifest/0"
MANIFEST_FILE = "manifest.json"
PUBLISHED_FILE = "published.json"
PUBLISHED_KIND = "gmod.published/0"
COVERED_TOP = ("licenses.json", "memory-rules.json")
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
    """Posix paths (relative to `root`) of the files the manifest covers, sorted: `licenses.json`, `memory-rules.json`,
    `models/*.json` and `machines/*.json`, exactly what `validate_catalog` reads (nothing nested, nothing else)."""
    root = Path(root)
    found = [p for name in COVERED_TOP for p in [root / name]]
    for sub in COVERED_DIRS:
        if not (root / sub).is_symlink():
            found.extend((root / sub).glob("*.json"))
    return sorted({p.relative_to(root).as_posix() for p in found if p.is_file() and not p.is_symlink()})


def symlinks(root: str | Path) -> list[str]:
    """Posix paths (relative to `root`) of every symbolic link, file or directory, under `root`, sorted."""
    root = Path(root)
    found = []
    for base, dirs, names in os.walk(root, followlinks=False):
        for name in dirs + names:
            if os.path.islink(os.path.join(base, name)):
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
    """`manifest.published_kind` if `pub` (the parsed `published.json`) is not a `gmod.published/0` document."""
    if isinstance(pub, dict) and pub.get("kind") == PUBLISHED_KIND:
        return None
    found = pub.get("kind") if isinstance(pub, dict) else type(pub).__name__
    return Problem(PUBLISHED_FILE, "/kind", "manifest.published_kind", {"found": repr(found)})


def check_published(root: str | Path, version: str) -> list[Problem]:
    """The problems of invariant 4: missing or stale manifest, wrong version, a published version whose digest changed."""
    root = Path(root)
    problems: list[Problem] = [Problem(link, "", "manifest.symlink", {"path": link}) for link in symlinks(root)]
    path = root / MANIFEST_FILE
    if not path.exists():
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
    if pub_path.exists():
        pub = _read(pub_path, PUBLISHED_FILE, problems)
        if pub is not None and (wrong := _published_kind(pub)):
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
    old = base.get("versions") if isinstance(base, dict) else None
    if not isinstance(old, dict):
        # Fail closed: a malformed base would otherwise let any removal or rewrite through.
        return [Problem(PUBLISHED_FILE, "/versions", "manifest.published_versions", {})]
    problems: list[Problem] = []
    pub = _read(Path(root) / PUBLISHED_FILE, PUBLISHED_FILE, problems) if (Path(root) / PUBLISHED_FILE).exists() else None
    if pub is not None and (wrong := _published_kind(pub)):
        return problems + [wrong]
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
    if path.exists():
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
