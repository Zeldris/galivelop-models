"""`python3 -m gmod.export <dest> [--with-code]`: a vendorable copy of the catalog (H7; stdlib, no network)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import gart
import gmod
from gart.canon import file_hash

from gmod.catalog import validate_catalog, validate_document
from gmod.manifest import MANIFEST_FILE, build_manifest, check_published

REPO = Path(__file__).resolve().parent.parent
VERSION_RE = re.compile(r'^version\s*=\s*"([^"]+)"\s*$')


def project_version(pyproject: str | Path) -> str:
    """The `version = "..."` of `[project]` in `pyproject` (a regex: `tomllib` is not in Python 3.10)."""
    in_project = False
    for line in Path(pyproject).read_text(encoding="utf-8").splitlines():
        if line.startswith("["):
            in_project = line.strip() == "[project]"
        elif in_project and (m := VERSION_RE.match(line)):
            return m.group(1)
    raise ValueError("export.no_version")


def _commit(repo: Path) -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else "unknown"


def _sources(catalog: Path, with_code: bool) -> dict[str, Path]:
    """Destination path (posix, relative to the destination) -> source file."""
    manifest = build_manifest(catalog, "")
    found = {f"catalog/{rel}": catalog / rel for rel in manifest.files}
    found[f"catalog/{MANIFEST_FILE}"] = catalog / MANIFEST_FILE
    if with_code:
        for pkg, src, patterns in (("gmod", Path(gmod.__file__).resolve().parent, ("*.py", "schemas/*.json", "locales/*.json")),
                                   ("gart", Path(gart.__file__).resolve().parent, ("*.py", "VENDOR.json"))):
            for pattern in patterns:
                for p in src.glob(pattern):
                    found[f"{pkg}/{p.relative_to(src).as_posix()}"] = p
    return dict(sorted(found.items()))


def main(argv: list[str] | None = None, repo: Path = REPO, catalog: Path | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    with_code = "--with-code" in args
    args = [a for a in args if a != "--with-code"]
    if len(args) != 1:
        print("usage: python3 -m gmod.export <dest> [--with-code]", file=sys.stderr)
        return 2
    dest = Path(args[0])
    catalog = repo / "catalog" if catalog is None else catalog
    version = project_version(repo / "pyproject.toml")
    problems = validate_catalog(catalog) + check_published(catalog, version)
    if problems:
        for p in problems:
            print(f"{p.file}:{p.pointer}: {p.code} {json.dumps(p.params, sort_keys=True, ensure_ascii=False)}", file=sys.stderr)
        return 1
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        print(f"export.dest_not_empty {json.dumps({'dest': str(dest)})}", file=sys.stderr)
        return 2
    sources = _sources(catalog, with_code)
    for rel, src in sources.items():
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(src.read_bytes())
    digest = json.loads((catalog / MANIFEST_FILE).read_text(encoding="utf-8"))["digest"]
    vendor = {"kind": "gmod.vendor/0", "source": {"repo": "galivelop-models", "commit": _commit(repo)},
              "version": version, "digest": digest, "files": {rel: file_hash(dest / rel) for rel in sources}}
    errors = validate_document(vendor, "gmod.vendor/0")
    if errors:
        print(f"export.vendor_invalid {errors}", file=sys.stderr)
        return 1
    (dest / "VENDOR.json").write_text(json.dumps(vendor, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
