"""`python3 -m gmod.export <dest> [--with-code]`: a vendorable copy of the catalog (H7, H9; stdlib, no network).

`export_catalog` does the copy and raises `ExportError`; it prints only when an interruption or an `ExportError` of its own
leaves paths it could not remove (`export.cleanup_failed` on stderr, with the destination as given). `main` and `gmod export`
present the `ExportError`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import gart
import gmod
from gart.canon import file_hash

from gmod.catalog import Problem, validate_catalog, validate_document
from gmod.manifest import MANIFEST_FILE, build_manifest, check_published

REPO = Path(__file__).resolve().parent.parent
VERSION_RE = re.compile(r'^version\s*=\s*"([^"]+)"\s*(?:#.*)?$')
VENDOR_FILE = "VENDOR.json"
TEMP_PREFIX = ".gmod-export-"
TEMP_RE = re.compile(r"^\.gmod-export-[0-9a-f]{16}$")
# Variables that point git at a repository other than the one of the working directory (git sets them in hooks).
GIT_LOCATION = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")


class ExportError(Exception):
    """A failed export: `status` is the exit code; either `problems` (of the catalog) or `code` and `params`."""

    def __init__(self, status: int, code: str | None = None, params: dict | None = None,
                 problems: list[Problem] | None = None):
        super().__init__(status, code, params, problems)
        self.status = status
        self.code = code
        self.params = params or {}
        self.problems = problems or []


def project_version(pyproject: str | Path) -> str:
    """The `version = "..."` of `[project]` in `pyproject` (a regex: `tomllib` is not in Python 3.10)."""
    in_project = False
    for line in Path(pyproject).read_text(encoding="utf-8").splitlines():
        if line.startswith("["):
            in_project = line.strip() == "[project]"
        elif in_project and (m := VERSION_RE.match(line)):
            return m.group(1)
    raise ValueError("export.no_version")


def _git(repo: Path, *args: str) -> bytes | None:
    """The output of a git command run in `repo`, or None if git is missing or fails."""
    env = {k: v for k, v in os.environ.items() if k not in GIT_LOCATION}
    try:
        out = subprocess.run(["git", "--no-optional-locks", *args], cwd=repo, env=env, capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def _commit(repo: Path) -> str:
    """The short commit of `repo`, with `-dirty` if it has changes; `unknown` unless `repo` is the root of a git tree."""
    top = _git(repo, "rev-parse", "--show-toplevel")
    if top is None or Path(os.fsdecode(top.rstrip(b"\r\n"))).resolve() != repo.resolve():
        return "unknown"
    head = _git(repo, "rev-parse", "--short", "HEAD")
    changes = _git(repo, "status", "--porcelain", "--untracked-files=normal")
    if head is None or not head.strip() or changes is None:
        return "unknown"
    return os.fsdecode(head.strip()) + ("-dirty" if changes.strip() else "")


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


def _version(repo: Path) -> str:
    pyproject = repo / "pyproject.toml"
    try:
        return project_version(pyproject)
    except (OSError, UnicodeError):
        raise ExportError(1, "export.no_repo", {"path": str(repo)}) from None
    except ValueError:
        raise ExportError(1, "export.no_version", {"path": str(pyproject)}) from None


def _write_copy(into: Path, sources: dict[str, Path], catalog: Path, version: str, commit: str) -> None:
    """The files of `sources` and their `VENDOR.json`, written under `into`.

    An `OSError` reading a catalog source or the manifest is `export.catalog_unreadable`; reading a code file
    (`--with-code`) is `export.code_unreadable`, which names that file; one writing is left to the caller
    (`export.copy_failed`).
    """
    def unreadable(exc: OSError) -> ExportError:
        return ExportError(1, "export.catalog_unreadable", {"catalog": str(catalog), "error": str(exc)})

    for rel, src in sources.items():
        target = into / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = src.read_bytes()
        except OSError as exc:
            if rel.startswith("catalog/"):
                raise unreadable(exc) from exc
            raise ExportError(1, "export.code_unreadable", {"file": str(src), "error": str(exc)}) from exc
        target.write_bytes(data)
    try:
        digest = json.loads((catalog / MANIFEST_FILE).read_text(encoding="utf-8"))["digest"]
    except OSError as exc:
        raise unreadable(exc) from exc
    vendor = {"kind": "gmod.vendor/0", "source": {"repo": "galivelop-models", "commit": commit},
              "version": version, "digest": digest, "files": {rel: file_hash(into / rel) for rel in sources}}
    errors = validate_document(vendor, "gmod.vendor/0")
    if errors:
        raise ExportError(1, "export.vendor_invalid", {"errors": [list(e) for e in errors]})
    (into / VENDOR_FILE).write_text(json.dumps(vendor, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def _remove(path: Path, left: list[str]) -> None:
    """Delete `path`; what cannot be deleted is added to `left` instead of being silenced or raised."""
    def failed(function, failed_path, _info):  # `rmtree` `onerror`: `(function, path, exc_info)`
        left.append(str(failed_path))

    try:
        if path.is_dir() and not path.is_symlink():
            # `onerror` is deprecated since Python 3.12 in favour of `onexc` (its callback gets the exception, not
            # `exc_info`); the minimum is 3.10, so switch to `onexc` when the minimum reaches 3.12 (H19).
            shutil.rmtree(path, onerror=failed)
            if os.path.lexists(path) and str(path) not in left:
                left.append(str(path))
        elif os.path.lexists(path):
            path.unlink()
    except OSError:
        left.append(str(path))


def _undo(dest: Path, tmp: Path, names: list[str], renaming: bool, parents: list[Path],
          left: list[str] | None = None) -> list[str]:
    """Take back what a failed `_publish` did, every step on its own; the paths that could not be removed.

    `left` is filled as it goes, so a caller that is interrupted in the middle still has what failed up to then.
    """
    left = [] if left is None else left
    # what is no longer in the temporary has been moved: an interruption may arrive right after a rename
    if renaming and not os.path.lexists(tmp):
        _remove(dest, left)
    for name in names:
        if not os.path.lexists(tmp / name):
            _remove(dest / name, left)
    _remove(tmp, left)
    for parent in parents:
        try:
            parent.rmdir()
        except OSError:
            pass
    return sorted(set(left))


def _report_left(shown: str, left: list[str]) -> None:
    print(f"export.cleanup_failed {json.dumps({'dest': shown, 'left': left}, ensure_ascii=False)}", file=sys.stderr)


def _remaining(dest: Path, tmp: Path, names: list[str], renaming: bool) -> list[str]:
    """What an interrupted `_undo` may have left: the temporary, what was moved out of it, a renamed `dest`."""
    found = [tmp] + [dest / name for name in names] + ([dest] if renaming else [])
    return [str(p) for p in found if os.path.lexists(p)]


def _publish(dest: Path, sources: dict[str, Path], catalog: Path, version: str, commit: str, shown: str | None = None) -> None:
    """Write the copy in a temporary directory and move it to `dest`, all or nothing.

    A missing `dest` gets the temporary as a sibling, renamed to it. An empty one (also `.` or a link to a directory)
    stays: the temporary goes inside, on its file system, and its entries are moved out, `VENDOR.json` last.
    If the undoing leaves something behind, the failure is `export.cleanup_failed` (it names what is left and the
    original error); an interruption or an `ExportError` of its own (its code is the cause) is kept and the leftovers go to stderr.
    An interruption while undoing wins over the first failure, and what the undoing had not reached (`_remaining`) goes
    to stderr with what it had already failed to remove.
    A SIGKILL with a missing `dest` leaves the sibling temporary in `dest.parent`; `_stale_temps` looks only inside `dest`,
    so that case is not named (H18: documented in `docs/tasks/H9.md`, not detected).
    """
    shown = str(dest) if shown is None else shown
    inside = dest.is_dir()
    parents = [] if inside else [p for p in dest.parents if not p.exists()]  # to be created, the deepest first
    tmp = (dest if inside else dest.parent) / f"{TEMP_PREFIX}{os.urandom(8).hex()}"
    names: list[str] = []
    renaming = False
    try:
        if not inside:
            dest.parent.mkdir(parents=True, exist_ok=True)
        tmp.mkdir()  # not `tempfile.mkdtemp`: the permissions follow the umask
        _write_copy(tmp, sources, catalog, version, commit)
        if inside:
            names = sorted((p.name for p in tmp.iterdir()), key=lambda n: (n == VENDOR_FILE, n))
            for name in names:
                os.rename(tmp / name, dest / name)
            tmp.rmdir()
        else:
            renaming = True
            os.rename(tmp, dest)
    except BaseException as exc:
        left: list[str] = []
        try:
            left = _undo(dest, tmp, names, renaming, parents, left)
        except BaseException:  # an interruption inside the undoing: what it did not reach may still be there
            _report_left(shown, sorted(set(left) | set(_remaining(dest, tmp, names, renaming))))
            raise
        if left:
            if isinstance(exc, Exception) and not isinstance(exc, ExportError):
                raise ExportError(1, "export.cleanup_failed", {"dest": shown, "left": left, "error": str(exc)}) from exc
            _report_left(shown, left)
        raise


def _stale_temps(dest: Path) -> list[str]:
    """The names in `dest` that are temporaries left by an interrupted export."""
    return sorted(p.name for p in dest.iterdir() if TEMP_RE.match(p.name))


def export_catalog(dest: str | Path, repo: str | Path, catalog: str | Path | None = None, with_code: bool = False) -> None:
    """Copy the catalog of `repo` (or `catalog`), and with `with_code` the code, to `dest`; raise `ExportError`."""
    shown, dest, repo = str(dest), Path(dest), Path(repo)
    catalog = repo / "catalog" if catalog is None else Path(catalog)
    version = _version(repo)
    try:
        problems = validate_catalog(catalog) + check_published(catalog, version)
    except OSError as exc:
        raise ExportError(1, "export.catalog_unreadable", {"catalog": str(catalog), "error": str(exc)}) from exc
    if problems:
        raise ExportError(1, problems=problems)
    try:
        if os.path.lexists(dest) and not dest.is_dir():
            raise ExportError(2, "export.dest_not_empty", {"dest": shown})
        if os.path.lexists(dest):
            if any(dest.iterdir()):
                stale = _stale_temps(dest)
                if stale:  # named, not deleted (it may be running in another process); other files may be moved ones
                    raise ExportError(2, "export.stale_temp", {"dest": shown, "temps": stale})
                raise ExportError(2, "export.dest_not_empty", {"dest": shown})
    except OSError as exc:
        raise ExportError(1, "export.dest_unreadable", {"dest": shown, "error": str(exc)}) from exc
    commit = _commit(repo)  # before writing anything: a destination inside the repo would make it dirty
    try:
        sources = _sources(catalog, with_code)
    except OSError as exc:
        raise ExportError(1, "export.catalog_unreadable", {"catalog": str(catalog), "error": str(exc)}) from exc
    try:
        _publish(dest, sources, catalog, version, commit, shown)
    except OSError as exc:
        raise ExportError(1, "export.copy_failed", {"dest": shown, "error": str(exc)}) from exc


def main(argv: list[str] | None = None, repo: Path = REPO, catalog: Path | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    with_code = "--with-code" in args
    args = [a for a in args if a != "--with-code"]
    if len(args) != 1:
        print("usage: python3 -m gmod.export <dest> [--with-code]", file=sys.stderr)
        return 2
    try:
        export_catalog(args[0], repo, catalog, with_code)
    except ExportError as exc:
        for p in exc.problems:
            print(f"{p.file}:{p.pointer}: {p.code} {json.dumps(p.params, sort_keys=True, ensure_ascii=False)}", file=sys.stderr)
        if exc.code:
            print(f"{exc.code} {json.dumps(exc.params, sort_keys=True, ensure_ascii=False)}", file=sys.stderr)
        return exc.status
    return 0


if __name__ == "__main__":
    sys.exit(main())
