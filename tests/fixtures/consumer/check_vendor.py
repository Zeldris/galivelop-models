"""Vendor check for a consumer of the gmod export: copy this file into your tests (stdlib only, imports nothing vendored).

`check(root)` returns a list of problems (empty when everything matches): the files under `root` must be exactly those of
`VENDOR.json` with their sha256, and the `digest` of `VENDOR.json` and of `catalog/manifest.json` must equal the digest
recomputed from the `files` of the manifest.
"""
import hashlib
import json
import sys
from pathlib import Path


def file_hash(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest_of(files):
    """The JCS hash of a dict of strings: sorted keys, no spaces, UTF-8 (same as `gart.canon.content_hash` here)."""
    text = json.dumps(files, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def check(root):
    root = Path(root)
    problems = []
    try:
        vendor = json.loads((root / "VENDOR.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"VENDOR.json: unreadable ({exc})"]
    if not isinstance(vendor, dict):
        return ["VENDOR.json: not an object"]
    listed = vendor.get("files", {})
    if not isinstance(listed, dict) or not all(isinstance(v, str) for v in listed.values()):
        return ["VENDOR.json: files is not an object of strings"]
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    actual.discard("VENDOR.json")
    for rel in sorted(actual - set(listed)):
        problems.append(f"{rel}: not in VENDOR.json")
    for rel in sorted(set(listed) - actual):
        problems.append(f"{rel}: missing")
    for rel in sorted(actual & set(listed)):
        if file_hash(root / rel) != listed[rel]:
            problems.append(f"{rel}: changed")
    try:
        manifest = json.loads((root / "catalog" / "manifest.json").read_text(encoding="utf-8"))
        if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict):
            return problems + ["catalog/manifest.json: files is not an object"]
        recomputed = digest_of(manifest["files"])
        for rel, digest in sorted(manifest["files"].items()):
            path = root / "catalog" / rel
            if not path.is_file():
                problems.append(f"catalog/{rel}: listed in catalog/manifest.json but missing")
            elif file_hash(path) != digest:
                problems.append(f"catalog/{rel}: does not match catalog/manifest.json")
        present = {p.relative_to(root / "catalog").as_posix() for p in (root / "catalog").rglob("*")
                   if p.is_file() and "__pycache__" not in p.parts}
        present.discard("manifest.json")
        for rel in sorted(present - set(manifest["files"])):
            problems.append(f"catalog/{rel}: not in catalog/manifest.json")
        if manifest.get("digest") != recomputed:
            problems.append("catalog/manifest.json: digest does not match its files")
        if vendor.get("digest") != recomputed:
            problems.append("VENDOR.json: digest does not match catalog/manifest.json")
    except (OSError, ValueError, KeyError) as exc:
        problems.append(f"catalog/manifest.json: unreadable ({exc})")
    return problems


if __name__ == "__main__":
    found = check(sys.argv[1] if len(sys.argv) > 1 else ".")
    print("\n".join(found))
    sys.exit(1 if found else 0)
