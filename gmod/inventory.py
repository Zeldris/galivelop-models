"""`inventory` (H23): which models are in the stores of this computer. Read only (invariant 13), no network.

A file of a `files` store matches a catalog file by name and bytes (and sha256 with `verify`). A variant of an `ollama`
store is found by the manifest of its `name:tag`, whose sha256 is compared with the catalog digest. Docs:
docs/tasks/H23.md.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Mapping, Optional, Sequence, Union

from gmod.catalog import Catalog
from gmod.hardware import Hardware

_CHUNK = 1 << 20
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
_JUNCTION = getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)


@dataclass(frozen=True)
class Location:
    store: str  # store id
    path: str  # the store folder
    state: str  # complete, partial, bad_size or bad_sha256; in an `ollama` store also other_digest
    bytes: int  # on disk: one file per catalog file of the variant, or the blobs its manifest cites
    missing: tuple = ()  # names of the catalog files, or digests of the blobs (absent or wrong size), not here

    def to_dict(self) -> dict:
        return {"store": self.store, "path": self.path, "state": self.state, "bytes": self.bytes,
                "missing": list(self.missing)}


@dataclass(frozen=True)
class FoundVariant:
    id: str
    locations: tuple  # of Location

    def to_dict(self) -> dict:
        return {"id": self.id, "locations": [loc.to_dict() for loc in self.locations]}


@dataclass(frozen=True)
class UnknownFile:
    store: str
    path: str
    bytes: int

    def to_dict(self) -> dict:
        return {"store": self.store, "path": self.path, "bytes": self.bytes}


@dataclass(frozen=True)
class InventoryProblem:
    store: str
    code: str
    path: str
    reason: str

    def to_dict(self) -> dict:
        return {"store": self.store, "code": self.code, "path": self.path, "reason": self.reason}


@dataclass(frozen=True)
class Inventory:
    variants: tuple  # of FoundVariant, sorted by id
    unknown: tuple  # of UnknownFile
    problems: tuple  # of InventoryProblem

    def to_dict(self) -> dict:
        return {"variants": [v.to_dict() for v in self.variants], "unknown": [u.to_dict() for u in self.unknown],
                "problems": [p.to_dict() for p in self.problems]}


def _unreadable(problems: list, store: str, path: str, exc: OSError) -> None:
    problems.append(InventoryProblem(store, "inventory.unreadable", path, str(exc)))


def _candidates(store: dict, override, environ: Mapping[str, str], home: Path, system: str) -> Iterator[Path]:
    """The folders the store may be in; an override replaces the catalog ones."""
    if override is not None:
        yield Path(override).absolute()
        return
    for candidate in store["candidates"]:
        if system not in candidate["os"]:
            continue
        if "env" in candidate:
            value = environ.get(candidate["env"], "")
            if os.path.isabs(value):  # as in XDG, an empty or relative value does not count
                yield Path(value).joinpath(*candidate.get("join", ()))
        else:
            yield home.joinpath(*candidate["home"])


def _roots(store: dict, override, environ, home, system, problems: list) -> list:
    """The candidates that are folders, each real folder once."""
    roots: list = []
    seen: set = set()
    for path in _candidates(store, override, environ, home, system):
        try:
            if not stat.S_ISDIR(os.stat(path).st_mode):
                continue
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as exc:
            _unreadable(problems, store["id"], str(path), exc)
            continue
        real = os.path.realpath(path)
        if real not in seen:
            seen.add(real)
            roots.append(str(path))
    return roots


def _walk(store: str, root: str, problems: list, links: str = "skip") -> list:
    """`(path, name, bytes)` of every regular file under `root`, by path. `links`: "skip" follows no link (or Windows
    junction); "files" follows links to files only; "all" also enters linked folders, except back into an ancestor.
    A followed link that is broken goes to `problems`."""
    files: list = []
    pending = [(root, frozenset())]  # folder, real paths of the folders above it
    while pending:
        folder, above = pending.pop()
        if links == "all":
            above = above | {os.path.realpath(folder)}
        try:
            with os.scandir(folder) as it:
                entries = list(it)
        except OSError as exc:
            _unreadable(problems, store, folder, exc)
            continue
        for entry in entries:
            try:
                linked = entry.is_symlink()
                if linked and links == "skip":
                    continue
                info = entry.stat(follow_symlinks=linked)
            except OSError as exc:
                _unreadable(problems, store, entry.path, exc)
                continue
            if stat.S_ISDIR(info.st_mode):
                if links == "all":
                    if os.path.realpath(entry.path) not in above:
                        pending.append((entry.path, above))
                elif not linked and getattr(info, "st_reparse_tag", 0) != _JUNCTION:
                    pending.append((entry.path, above))
            elif stat.S_ISREG(info.st_mode):
                files.append((entry.path, entry.name, info.st_size))
    return sorted(files)


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _scan_files(store: str, root: str, catalog: Catalog, verify: bool, found: dict, unknown: list,
                problems: list) -> None:
    """Add to `found` (variant id -> locations) and `unknown` what the `files` store folder `root` holds."""
    variants = [v for model in catalog.models for v in model["variants"] if v["files"]]
    wanted: dict = {}  # (name, bytes) -> sha256 values of the catalog files
    for variant in variants:
        for f in variant["files"]:
            wanted.setdefault((f["name"], f["bytes"]), set()).add(f["sha256"])
    exact: set = set()  # (name, bytes, sha256, or None without verify) of the files that match
    stray: dict = {}  # catalog name -> [(bytes, why)] of the files with that name that match no catalog file
    names = {name for name, _ in wanted}
    for path, name, size in _walk(store, root, problems):
        shas = wanted.get((name, size))
        if shas is not None:
            if not verify:
                exact.add((name, size, None))
                continue
            try:
                sha = _sha256(path)
            except OSError as exc:  # neither matched nor unknown: what it holds is not known
                _unreadable(problems, store, path, exc)
                continue
            if sha in shas:
                exact.add((name, size, sha))
                continue
        unknown.append(UnknownFile(store, path, size))
        if name in names:
            stray.setdefault(name, []).append((size, "bad_size" if shas is None else "bad_sha256"))
    for variant in variants:
        total = 0
        present = False
        missing: list = []
        bad: set = set()
        for f in variant["files"]:
            if (f["name"], f["bytes"], f["sha256"] if verify else None) in exact:
                total += f["bytes"]
                present = True
                continue
            # A stray of the right size with another sha256 only counts against the files of that size.
            others = [(size, why) for size, why in stray.get(f["name"], ())
                      if why == "bad_size" or size == f["bytes"]]
            if not others:
                missing.append(f["name"])
                continue
            size, why = min(others, key=lambda o: (o[1] != "bad_sha256", o[0]))
            total += size
            present = True
            bad.add(why)
        if not present:
            continue
        state = ("bad_size" if "bad_size" in bad else "bad_sha256" if bad else "partial" if missing else "complete")
        found.setdefault(variant["id"], []).append(Location(store, root, state, total, tuple(missing)))


def _subfolder(store: str, root: str, name: str, problems: list, links: str) -> list:
    """`_walk` of `root/name`, following it if it is a link; empty if it is not there. Ollama opens by path, so its
    store is read through links."""
    path = os.path.join(root, name)
    try:
        info = os.stat(path)
    except (FileNotFoundError, NotADirectoryError) as exc:
        if os.path.islink(path):  # there, but it leads nowhere
            _unreadable(problems, store, path, exc)
        return []
    except OSError as exc:
        _unreadable(problems, store, path, exc)
        return []
    if not stat.S_ISDIR(info.st_mode):
        return []
    return _walk(store, path, problems, links)


def _manifest(path: str) -> tuple:
    """`(digest, blobs)` of the manifest file: its own sha256 and `{digest: size}` of its config and layers.
    Raises `OSError`, or `ValueError` if it is not a manifest."""
    with open(path, "rb") as handle:
        data = handle.read()
    try:
        doc = json.loads(data)
    except RecursionError as exc:
        raise ValueError("JSON nested too deep") from exc
    layers = doc.get("layers") if isinstance(doc, dict) else None
    if not isinstance(layers, list):
        raise ValueError("not an Ollama manifest")
    blobs: dict = {}
    for entry in [doc.get("config"), *layers]:
        digest = entry.get("digest") if isinstance(entry, dict) else None
        size = entry.get("size") if isinstance(entry, dict) else None
        if not isinstance(digest, str) or not _DIGEST.fullmatch(digest) or type(size) is not int or size < 0:
            raise ValueError("not an Ollama manifest")
        blobs[digest] = size
    return "sha256:" + hashlib.sha256(data).hexdigest(), blobs


def _manifest_key(name: str, tag: str) -> str:
    """Where the manifest of `name:tag` is under `manifests/`; a first segment with a dot is a host."""
    parts = name.split("/")
    if len(parts) == 1:
        parts = ["registry.ollama.ai", "library", *parts]
    elif "." not in parts[0]:
        parts = ["registry.ollama.ai", *parts]
    return "/".join([*parts, tag])


def _scan_ollama(store: str, root: str, catalog: Catalog, verify: bool, found: dict, unknown: list,
                 problems: list) -> None:
    """Like `_scan_files`, for an `ollama` store folder. `verify` changes nothing: blobs are matched by name and size."""
    wanted: dict = {}  # manifest key -> catalog variants with that name:tag
    for model in catalog.models:
        for variant in model["variants"]:
            source = variant.get("source", {})
            if source.get("type") == "ollama":
                wanted.setdefault(_manifest_key(source["name"], source["tag"]), []).append(variant)
    before = len(problems)
    manifests: list = []  # (path, key, digest, blobs)
    for path, _, _ in _subfolder(store, root, "manifests", problems, "all"):
        try:
            digest, blobs = _manifest(path)
        except (OSError, ValueError) as exc:
            _unreadable(problems, store, path, exc)
            continue
        key = os.path.relpath(path, os.path.join(root, "manifests")).replace(os.sep, "/")
        manifests.append((path, key, digest, blobs))
    # An unread manifest may cite any blob, so then none is known to be an orphan.
    all_read = len(problems) == before
    folder = os.path.join(root, "blobs")
    files = _subfolder(store, root, "blobs", problems, "files")
    sizes = {name: size for path, name, size in files if os.path.dirname(path) == folder}
    cited: set = set()  # blob file names
    for path, key, digest, blobs in manifests:
        cited.update(d.replace(":", "-") for d in blobs)
        if key not in wanted:
            unknown.append(UnknownFile(store, path, sum(blobs.values())))
            continue
        here = {d: sizes.get(d.replace(":", "-")) for d in blobs}
        total = sum(size for size in here.values() if size is not None)
        missing = tuple(d for d in blobs if here[d] != blobs[d])
        for variant in wanted[key]:
            state = ("other_digest" if digest != variant["source"]["digest"] else
                     "partial" if missing else "complete")
            found.setdefault(variant["id"], []).append(Location(store, root, state, total, missing))
    if all_read:
        unknown.extend(UnknownFile(store, path, size) for path, name, size in files
                       if os.path.dirname(path) != folder or name not in cited)


# One scanner per layout.
_SCANNERS = {"files": _scan_files, "ollama": _scan_ollama}


def inventory(catalog: Catalog, *, stores: Optional[Mapping[str, Union[str, os.PathLike]]] = None,
              want: Sequence[str] = (), verify: bool = False, machine: Union[str, dict, Hardware, None] = None,
              environ: Optional[Mapping[str, str]] = None, home: Union[str, os.PathLike, None] = None,
              system: Optional[str] = None) -> Inventory:
    """The catalog variants and unknown files of the model stores. Reads only.

    `stores` (store id -> folder) replaces the candidates of those stores; an unknown id raises `ValueError`.
    `want` and `machine` are not evaluated yet (H23 step 4).
    """
    overrides = dict(stores or {})
    known = {s["id"] for s in catalog.stores}
    for store_id in overrides:
        if store_id not in known:
            raise ValueError("inventory.unknown_store", {"store": store_id})
    environ = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)
    system = (system or platform.system()).lower()
    found: dict = {}
    unknown: list = []
    problems: list = []
    for store in catalog.stores:
        scan = _SCANNERS[store["layout"]]
        for root in _roots(store, overrides.get(store["id"]), environ, home, system, problems):
            scan(store["id"], root, catalog, verify, found, unknown, problems)
    return Inventory(tuple(FoundVariant(i, tuple(found[i])) for i in sorted(found)), tuple(unknown), tuple(problems))
