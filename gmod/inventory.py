"""`inventory` (H23): which models are in the stores of this computer. Read only (invariant 13), no network.

A file of a `files` store matches a catalog file by name and bytes (and sha256 with `verify`). A variant of an `ollama`
store is found by the manifest of its `name:tag`, whose sha256 is compared with the catalog digest.

Also: the files (loose files and Ollama blobs, not manifests) that are in two or more real places, the filesystems of the
store folders, the `fit` of every found or wanted variant and the state of the wanted ones. Docs: docs/tasks/H23.md.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Mapping, Optional, Sequence, Union

from gmod.catalog import Catalog
from gmod.fit import Fit, fit
from gmod.hardware import Hardware, detect_hardware

_CHUNK = 1 << 20
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
_JUNCTION = getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)
_BLOB = re.compile(r"sha256-([0-9a-f]{64})")
_BEST_STATE = ("complete", "partial", "other_digest", "bad_sha256", "bad_size")  # best first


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
    fit: Optional[Fit] = None

    def to_dict(self) -> dict:
        return {"id": self.id, "locations": [loc.to_dict() for loc in self.locations],
                "fit": self.fit.to_dict() if self.fit else None}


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
class WantedVariant:
    id: str
    state: str  # the best state of its locations, or `missing`
    fit: Fit

    def to_dict(self) -> dict:
        return {"id": self.id, "state": self.state, "fit": self.fit.to_dict()}


@dataclass(frozen=True)
class Duplicate:
    name: str  # of the first copy
    bytes: int  # of one copy
    sha256: Optional[str]  # None without `verify`
    copies: tuple  # of (store id, path), one per real file

    @property
    def reclaimable_bytes(self) -> int:
        return self.bytes * (len(self.copies) - 1)

    def to_dict(self) -> dict:
        return {"name": self.name, "bytes": self.bytes, "sha256": self.sha256,
                "copies": [{"store": store, "path": path} for store, path in self.copies],
                "reclaimableBytes": self.reclaimable_bytes}


@dataclass(frozen=True)
class Disk:
    path: str  # the first store folder found on this filesystem
    free_bytes: int
    total_bytes: int
    stores: tuple  # ids

    def to_dict(self) -> dict:
        return {"path": self.path, "freeBytes": self.free_bytes, "totalBytes": self.total_bytes,
                "stores": list(self.stores)}


@dataclass(frozen=True)
class Inventory:
    variants: tuple  # of FoundVariant, sorted by id
    unknown: tuple  # of UnknownFile
    problems: tuple  # of InventoryProblem
    duplicates: tuple = ()  # of Duplicate
    disks: tuple = ()  # of Disk
    want: tuple = ()  # of WantedVariant, in the order asked

    def to_dict(self) -> dict:
        return {"variants": [v.to_dict() for v in self.variants], "unknown": [u.to_dict() for u in self.unknown],
                "problems": [p.to_dict() for p in self.problems],
                "duplicates": [d.to_dict() for d in self.duplicates], "disks": [d.to_dict() for d in self.disks],
                "want": [w.to_dict() for w in self.want]}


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
    """The candidates that are folders, each real folder once; an override that is not one is a problem."""
    roots: list = []
    seen: set = set()
    for path in _candidates(store, override, environ, home, system):
        try:
            is_dir, reason = stat.S_ISDIR(os.stat(path).st_mode), ""
        except (FileNotFoundError, NotADirectoryError) as exc:
            is_dir, reason = False, str(exc)
        except OSError as exc:
            _unreadable(problems, store["id"], str(path), exc)
            continue
        if not is_dir:
            if override is not None:
                problems.append(InventoryProblem(store["id"], "inventory.store_missing", str(path), reason))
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


def _hash(store: str, path: str, hashes: dict, problems: list) -> Optional[str]:
    """`_sha256`, once per path; None (and a problem, the first time) if the file cannot be read."""
    if path not in hashes:
        try:
            hashes[path] = _sha256(path)
        except OSError as exc:
            _unreadable(problems, store, path, exc)
            hashes[path] = None
    return hashes[path]


def _scan_files(store: str, root: str, catalog: Catalog, verify: bool, found: dict, unknown: list,
                problems: list, files: list, hashes: dict) -> None:
    """Add to `found` (variant id -> locations) and `unknown` what the `files` store folder `root` holds, and to `files`
    every file, as `(store, path, name, bytes)`."""
    variants = [v for model in catalog.models for v in model["variants"] if v["files"]]
    wanted: dict = {}  # (name, bytes) -> sha256 values of the catalog files
    for variant in variants:
        for f in variant["files"]:
            wanted.setdefault((f["name"], f["bytes"]), set()).add(f["sha256"])
    exact: set = set()  # (name, bytes, sha256, or None without verify) of the files that match
    stray: dict = {}  # catalog name -> [(bytes, why)] of the files with that name that match no catalog file
    names = {name for name, _ in wanted}
    for path, name, size in _walk(store, root, problems):
        files.append((store, path, name, size))
        shas = wanted.get((name, size))
        if shas is not None:
            if not verify:
                exact.add((name, size, None))
                continue
            sha = _hash(store, path, hashes, problems)
            if sha is None:  # neither matched nor unknown: what it holds is not known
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
                 problems: list, files: list, hashes: dict) -> None:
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
    held = _subfolder(store, root, "blobs", problems, "files")
    files.extend((store, *f) for f in held)
    sizes = {name: size for path, name, size in held if os.path.dirname(path) == folder}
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
        unknown.extend(UnknownFile(store, path, size) for path, name, size in held
                       if os.path.dirname(path) != folder or name not in cited)


# One scanner per layout.
_SCANNERS = {"files": _scan_files, "ollama": _scan_ollama}


def _groups(files: list, key) -> list:
    """The files that share a `key`, two or more at a time."""
    groups: dict = {}
    for f in files:
        groups.setdefault(key(f), []).append(f)
    return [group for group in groups.values() if len(group) > 1]


def _real_files(files: list, problems: list) -> list:
    """`files` with each real file once (hard link, linked folder, overlapping stores)."""
    real: dict = {}
    for f in files:
        store, path = f[:2]
        try:
            info = os.stat(path)
        except OSError as exc:
            _unreadable(problems, store, path, exc)
            continue
        real.setdefault((info.st_dev, info.st_ino) if info.st_ino else os.path.realpath(path), f)
    return list(real.values())


def _duplicates(files: list, blobs: set, verify: bool, hashes: dict, problems: list) -> tuple:
    """The same file, by name and bytes (by sha256 with `verify`), in two or more real places. `blobs` are the paths
    whose sha256 is their name, which are not read."""
    out: list = []
    candidates = [f for f in files if f[3]]  # empty files free nothing
    for group in _groups(candidates, (lambda f: f[3]) if verify else (lambda f: f[2:])):
        group = _real_files(group, problems)
        if len(group) < 2:
            continue
        if not verify:
            out.append(Duplicate(group[0][2], group[0][3], None, tuple(f[:2] for f in group)))
            continue
        hashed: list = []  # (store, path, name, bytes, sha256)
        for store, path, name, size in group:
            named = _BLOB.fullmatch(name) if path in blobs else None
            sha = named[1] if named else _hash(store, path, hashes, problems)
            if sha is not None:
                hashed.append((store, path, name, size, sha))
        out.extend(Duplicate(same[0][2], same[0][3], same[0][4], tuple(f[:2] for f in same))
                   for same in _groups(hashed, lambda f: f[4]))
    return tuple(sorted(out, key=lambda d: (-d.reclaimable_bytes, d.name, d.copies)))


def _disks(roots: list, problems: list) -> tuple:
    """One `Disk` per filesystem holding some folder of `roots` (`(store id, folder)`)."""
    disks: dict = {}  # st_dev -> (folder, usage, store ids)
    for store, root in roots:
        try:
            device = os.stat(root).st_dev
            if device not in disks:
                disks[device] = (root, shutil.disk_usage(root), [])
        except OSError as exc:
            _unreadable(problems, store, root, exc)
            continue
        if store not in disks[device][2]:
            disks[device][2].append(store)
    return tuple(Disk(root, usage.free, usage.total, tuple(ids)) for root, usage, ids in disks.values())


def inventory(catalog: Catalog, *, stores: Optional[Mapping[str, Union[str, os.PathLike]]] = None,
              want: Sequence[str] = (), verify: bool = False, machine: Union[str, dict, Hardware, None] = None,
              environ: Optional[Mapping[str, str]] = None, home: Union[str, os.PathLike, None] = None,
              system: Optional[str] = None) -> Inventory:
    """The catalog variants, unknown files, duplicates and disks of the model stores. Reads only.

    `stores` (store id -> folder) replaces the candidates of those stores. `want` (variant ids) gets the best state and
    the fit of each, found or `missing`. `machine` (a catalog machine id, a `gmod.machine/0` dict or a `Hardware`) is
    what the fit is for; None detects this computer, only if there is something to fit. An unknown store, variant or
    machine id, or an empty store folder, raises `ValueError`.
    """
    overrides = dict(stores or {})
    known = {s["id"] for s in catalog.stores}
    for store_id, folder in overrides.items():
        if store_id not in known:
            raise ValueError("inventory.unknown_store", {"store": store_id})
        if not os.fspath(folder):  # it would scan the current folder
            raise ValueError("inventory.empty_store", {"store": store_id})
    variants = {v["id"]: v for model in catalog.models for v in model["variants"]}
    want = tuple(dict.fromkeys(want))
    for variant_id in want:
        if variant_id not in variants:
            raise ValueError("cli.fit.unknown_variant", {"id": variant_id})  # the same text as `gmod fit`
    if isinstance(machine, str):
        if machine not in catalog.machines:
            raise ValueError("recommend.unknown_machine", {"machine": machine})
        machine = catalog.machines[machine]
    environ = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)
    system = (system or platform.system()).lower()
    found: dict = {}
    unknown: list = []
    problems: list = []
    roots: list = []  # (store id, folder)
    files: list = []  # (store id, path, name, bytes)
    blobs: set = set()  # paths of the files of the `ollama` stores
    hashes: dict = {}  # path -> sha256, or None if unreadable
    for store in catalog.stores:
        scan = _SCANNERS[store["layout"]]
        for root in _roots(store, overrides.get(store["id"]), environ, home, system, problems):
            roots.append((store["id"], root))
            before = len(files)
            scan(store["id"], root, catalog, verify, found, unknown, problems, files, hashes)
            if store["layout"] == "ollama":
                blobs.update(f[1] for f in files[before:])
                # `blobs/` or `manifests/` may link to another disk.
                roots.extend((store["id"], sub) for sub in (os.path.join(root, n) for n in ("blobs", "manifests"))
                             if os.path.isdir(sub))
    duplicates = _duplicates(files, blobs, verify, hashes, problems)
    disks = _disks(roots, problems)
    fits: dict = {}
    to_fit = dict.fromkeys([*sorted(found), *want])
    if to_fit:
        if machine is None:
            machine = detect_hardware()
        if isinstance(machine, Hardware):
            machine = machine.to_dict()
        fits = {i: fit(variants[i], machine, catalog.rules) for i in to_fit}
    wanted = tuple(WantedVariant(i, min((loc.state for loc in found.get(i, ())), key=_BEST_STATE.index,
                                        default="missing"), fits[i]) for i in want)
    return Inventory(tuple(FoundVariant(i, tuple(found[i]), fits[i]) for i in sorted(found)), tuple(unknown),
                     tuple(problems), duplicates, disks, wanted)
