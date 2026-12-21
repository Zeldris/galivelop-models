"""Validation of the catalog against the `gmod.*` JSON Schemas (H1; stdlib plus the vendored `gart`, no network).

`validate_catalog(root)` returns a list of `Problem(file, pointer, code, params)`; empty means the catalog is valid.
Schema errors keep the `gart` code (`required`, `pattern`, `type`...). What a schema without `if`/`anyOf` cannot say
is checked here, with codes prefixed `catalog.` (docs/ddd.md section 5, invariants 1 and 3).
"""
from __future__ import annotations

import copy
import os
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path
from typing import Any, NamedTuple

from gart.canon import CanonError, loads_strict
from gart.kind_id import KindId, KindIdError
from gart.schema import check_schema, validate

SCHEMAS_DIR = Path(__file__).resolve().parent / "schemas"  # package data (pyproject: gmod = ["schemas/*.json"])
SCHEMA_FILES = {
    "gmod.model/0": "gmod.model.0.json",
    "gmod.machine/0": "gmod.machine.0.json",
    "gmod.licenses/0": "gmod.licenses.0.json",
    "gmod.memory_rules/0": "gmod.memory_rules.0.json",
    "gmod.manifest/0": "gmod.manifest.0.json",
    "gmod.published/0": "gmod.published.0.json",
    "gmod.vendor/0": "gmod.vendor.0.json",
    "gmod.page/0": "gmod.page.0.json",
    "gmod.stores/0": "gmod.stores.0.json",
}


class Problem(NamedTuple):
    file: str  # path relative to the catalog root, "/" separated
    pointer: str  # JSON Pointer inside the file ("" is the root)
    code: str
    params: dict


_schemas: dict[Path, dict] = {}  # absolute schema path -> its checked document, never handed out


def load_schema(kind: str, schemas_dir: str | Path | None = None) -> dict:
    """The checked schema of `kind` (`gmod.model/0`...), read once per path; each call gets its own copy."""
    path = (Path(schemas_dir or SCHEMAS_DIR) / SCHEMA_FILES[kind]).absolute()
    schema = _schemas.get(path)
    if schema is None:
        schema = loads_strict(path.read_text(encoding="utf-8"))
        check_schema(schema)
        _schemas[path] = schema
    return copy.deepcopy(schema)


def _floats(doc: Any) -> list[tuple[str, str, dict]]:
    """A `catalog.float` per float of `doc`, by pointer: no `gmod.*` schema has `number` and `gart` takes 1.0 for an
    integer (invariant 10)."""
    out: list[tuple[str, str, dict]] = []
    stack = [("", doc)]
    while stack:
        pointer, value = stack.pop()
        if isinstance(value, float):
            out.append((pointer, "catalog.float", {"found": value}))
        elif isinstance(value, dict):
            stack.extend((f"{pointer}/{str(k).replace('~', '~0').replace('/', '~1')}", v) for k, v in value.items())
        elif isinstance(value, list):
            stack.extend((f"{pointer}/{i}", v) for i, v in enumerate(value))
    return sorted(out, key=lambda e: e[0])


def validate_document(doc: Any, expected_kind: str, schemas_dir: Path | None = None) -> list[tuple[str, str, dict]]:
    """Schema errors of `doc` as `(pointer, code, params)`, or its floats if there are none; the `kind` must be
    `expected_kind`."""
    kind = doc.get("kind") if isinstance(doc, dict) else None
    try:
        KindId.parse(kind)
    except KindIdError as exc:
        return [("/kind", exc.code, {"text": kind})]
    if kind != expected_kind:
        return [("/kind", "catalog.kind", {"expected": expected_kind, "found": kind})]
    errors = [(e.path, e.code, e.params) for e in validate(doc, load_schema(kind, schemas_dir))]
    return errors or _floats(doc)


def _model_checks(doc: dict) -> list[tuple[str, str, dict]]:
    """Checks of a schema-valid model that the schema cannot express (invariant 1, origin-dependent fields)."""
    out: list[tuple[str, str, dict]] = []
    for i, var in enumerate(doc["variants"]):
        vp = f"/variants/{i}"
        expected = f"{doc['id']}:{var['format']}-{var['quantization']}"
        if var["id"] != expected:
            out.append((f"{vp}/id", "catalog.variant_id", {"expected": expected, "found": var["id"]}))
        src = var["source"]
        files = var["files"]
        if src["type"] == "ollama":
            for key in ("name", "tag", "digest"):
                if key not in src:
                    out.append((f"{vp}/source", "required", {"name": key}))
            if files:
                out.append((f"{vp}/files", "catalog.files_not_allowed", {"source": "ollama"}))
            layers = var.get("layers")
            if layers is not None and sum(layers.values()) != var["bytes"]:
                out.append((f"{vp}/bytes", "catalog.bytes_sum", {"expected": sum(layers.values()), "found": var["bytes"]}))
        else:
            if not files:
                out.append((f"{vp}/files", "minItems", {"limit": 1}))
            elif sum(f["bytes"] for f in files) != var["bytes"]:
                out.append((f"{vp}/bytes", "catalog.bytes_sum", {"expected": sum(f["bytes"] for f in files), "found": var["bytes"]}))
            for j, f in enumerate(files):
                fp = f"{vp}/files/{j}"
                if src["type"] == "hf":
                    if "hf" not in f:
                        out.append((fp, "required", {"name": "hf"}))
                    else:
                        h = f["hf"]
                        want = f"https://huggingface.co/{h['repo']}/resolve/{h['revision']}/{h['path']}"
                        if f["url"] != want:
                            out.append((f"{fp}/url", "catalog.url_mismatch", {"expected": want}))
                elif "hf" in f:
                    out.append((f"{fp}/hf", "additionalProperties", {"name": "hf"}))
    return out


def _store_checks(doc: dict) -> list[tuple[str, str, dict]]:
    """Checks of a schema-valid stores document: unique ids; each candidate has `env` or `home`, not both, and `join`
    only goes with `env`."""
    out: list[tuple[str, str, dict]] = []
    seen: set[str] = set()
    for i, store in enumerate(doc["stores"]):
        if store["id"] in seen:
            out.append((f"/stores/{i}/id", "catalog.duplicate", {"id": store["id"]}))
        seen.add(store["id"])
        for j, candidate in enumerate(store["candidates"]):
            cp = f"/stores/{i}/candidates/{j}"
            if "env" not in candidate and "home" not in candidate:
                out.append((cp, "required", {"name": "env | home"}))
            elif "env" in candidate and "home" in candidate:
                out.append((f"{cp}/home", "additionalProperties", {"name": "home"}))
            if "join" in candidate and "env" not in candidate:
                out.append((f"{cp}/join", "additionalProperties", {"name": "join"}))
    return out


def _read(path: Path, rel: str, kind: str, problems: list[Problem], schemas_dir: Path | None,
          invalid: set[str] | None = None) -> Any:
    """The document of `path`, or None if it does not validate: then its problems go to `problems`, and its file name
    and its `id` (if a string) to `invalid`, so that no other check reports it as absent."""
    doc = None
    try:
        doc = loads_strict(path.read_text(encoding="utf-8"))
    except (CanonError, UnicodeDecodeError, OSError) as exc:
        errors = [("", getattr(exc, "code", "catalog.read"), {"reason": str(exc)})]
    else:
        errors = validate_document(doc, kind, schemas_dir)
    if not errors:
        return doc
    problems.extend(Problem(rel, p, c, d) for p, c, d in errors)
    if invalid is not None:
        invalid.add(path.stem)
        if isinstance(doc, dict) and isinstance(doc.get("id"), str):
            invalid.add(doc["id"])
    return None


def validate_file(path: str | Path, schemas_dir: str | Path | None = None) -> list[Problem]:
    """Validate one model or machine document alone (no cross-file checks: licenses, base, unique ids)."""
    path = Path(path)
    problems: list[Problem] = []
    try:
        doc = loads_strict(path.read_text(encoding="utf-8"))
    except (CanonError, UnicodeDecodeError, OSError) as exc:
        return [Problem(path.name, "", getattr(exc, "code", "catalog.read"), {"reason": str(exc)})]
    kind = doc.get("kind") if isinstance(doc, dict) else None
    errors = validate_document(doc, kind if kind in SCHEMA_FILES else "gmod.model/0", Path(schemas_dir) if schemas_dir else None)
    if not errors and kind == "gmod.model/0":
        errors = _model_checks(doc)
    problems.extend(Problem(path.name, p, c, d) for p, c, d in errors)
    return problems


def exists(path: Path) -> bool:
    """Like `path.exists()`, but it raises the `OSError` that Python 3.14 swallows."""
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def json_files(directory: Path) -> list[Path]:
    """The `*.json` entries of `directory`, sorted, none if it is not there; unlike `glob`, an unreadable one
    (or one that is not a directory) raises."""
    try:
        names = os.listdir(directory)
    except FileNotFoundError:
        return []
    return sorted(directory / name for name in names if fnmatch(name, "*.json"))


def validate_catalog(root: str | Path, schemas_dir: str | Path | None = None) -> list[Problem]:
    """Validate `root/{models,machines}/*.json`, `root/licenses.json`, `root/memory-rules.json` and
    `root/stores.json`; return every problem found.
    An unreadable `models` or `machines` is a `catalog.read` problem; a root that cannot be searched raises `OSError`."""
    return _scan(Path(root), schemas_dir)[0]


def _scan(root: Path, schemas_dir: str | Path | None = None) -> tuple[list[Problem], Catalog | None]:
    """The problems of the catalog in `root` and, if there are none, the `Catalog` of the documents just read."""
    sdir = Path(schemas_dir) if schemas_dir else None
    problems: list[Problem] = []
    licenses = None
    if exists(root / "licenses.json"):
        licenses = _read(root / "licenses.json", "licenses.json", "gmod.licenses/0", problems, sdir)
    else:
        problems.append(Problem("licenses.json", "", "catalog.missing", {}))
    license_ids: set[str] = set()
    if licenses:
        for i, lic in enumerate(licenses["licenses"]):
            if lic["id"] in license_ids:
                problems.append(Problem("licenses.json", f"/licenses/{i}/id", "catalog.duplicate", {"id": lic["id"]}))
            license_ids.add(lic["id"])
            if lic["id"] == "unconfirmed" and lic["uses"]:
                problems.append(Problem("licenses.json", f"/licenses/{i}/uses", "catalog.unconfirmed_uses", {}))
    rules = None
    rules_path = root / "memory-rules.json"
    if not exists(rules_path):
        problems.append(Problem("memory-rules.json", "", "catalog.missing", {}))
    else:
        rules = _read(rules_path, "memory-rules.json", "gmod.memory_rules/0", problems, sdir)
        if rules:
            seen: set[str] = set()
            for i, rule in enumerate(rules["rules"]):
                if rule["runtime"] in seen:
                    problems.append(Problem("memory-rules.json", f"/rules/{i}/runtime", "catalog.duplicate", {"id": rule["runtime"]}))
                seen.add(rule["runtime"])
                for key in ("formats", "quantizations", "computeApis"):
                    for j, item in enumerate(rule[key]):
                        if item in rule[key][:j]:
                            problems.append(Problem("memory-rules.json", f"/rules/{i}/{key}/{j}", "catalog.duplicate", {"id": item}))
    if not exists(root / "stores.json"):
        problems.append(Problem("stores.json", "", "catalog.missing", {}))
    else:
        stores = _read(root / "stores.json", "stores.json", "gmod.stores/0", problems, sdir)
        if stores:
            problems.extend(Problem("stores.json", p, c, d) for p, c, d in _store_checks(stores))
    for name, kind in (("manifest.json", "gmod.manifest/0"), ("published.json", "gmod.published/0")):
        if exists(root / name):
            _read(root / name, name, kind, problems, sdir)
    runtime_ids = None if rules is None else {rule["runtime"] for rule in rules["rules"]}
    models: dict[str, tuple[str, dict]] = {}
    invalid_models: set[str] = set()
    variant_ids: dict[str, str] = {}
    unreadable: set[str] = set()

    def listing(sub: str) -> list[Path]:
        try:
            return json_files(root / sub)
        except OSError as exc:
            unreadable.add(sub)
            problems.append(Problem(sub, "", "catalog.read", {"reason": str(exc)}))
            return []

    for path in listing("models"):
        rel = f"models/{path.name}"
        doc = _read(path, rel, "gmod.model/0", problems, sdir, invalid_models)
        if doc is None:
            continue
        found = [(p, c, d) for p, c, d in _model_checks(doc)]
        if path.stem != doc["id"]:
            found.append(("/id", "catalog.file_name", {"expected": path.stem}))
        if doc["id"] in models:
            found.append(("/id", "catalog.duplicate", {"id": doc["id"]}))
        models.setdefault(doc["id"], (rel, doc))
        for i, var in enumerate(doc["variants"]):
            if licenses is not None and var["license"] not in license_ids:
                found.append((f"/variants/{i}/license", "catalog.unknown_license", {"license": var["license"]}))
            if var["id"] in variant_ids:
                found.append((f"/variants/{i}/id", "catalog.duplicate", {"id": var["id"], "other": variant_ids[var["id"]]}))
            variant_ids.setdefault(var["id"], rel)
            if runtime_ids is not None:
                found.extend((f"/variants/{i}/runtimes/{j}/id", "catalog.no_rule", {"runtime": r["id"]})
                             for j, r in enumerate(var["runtimes"]) if r["id"] not in runtime_ids)
        problems.extend(Problem(rel, p, c, d) for p, c, d in found)
    for rel, doc in models.values():
        if "base" not in doc:
            continue
        if doc["base"] == doc["id"]:
            problems.append(Problem(rel, "/base", "catalog.base_self", {"base": doc["base"]}))
        elif doc["base"] not in models:
            if doc["base"] not in invalid_models:
                problems.append(Problem(rel, "/base", "catalog.unknown_base", {"base": doc["base"]}))
        elif "base" in models[doc["base"]][1]:
            problems.append(Problem(rel, "/base", "catalog.base_chain", {"base": doc["base"]}))
    machines: dict[str, dict] = {}
    invalid_machines: set[str] = set()
    for path in listing("machines"):
        rel = f"machines/{path.name}"
        doc = _read(path, rel, "gmod.machine/0", problems, sdir, invalid_machines)
        if doc is None:
            continue
        if path.stem != doc["id"]:
            problems.append(Problem(rel, "/id", "catalog.file_name", {"expected": path.stem}))
        if doc["id"] in machines:
            problems.append(Problem(rel, "/id", "catalog.duplicate", {"id": doc["id"]}))
        machines.setdefault(doc["id"], doc)
    if "steam-deck" not in machines and "steam-deck" not in invalid_machines and "machines" not in unreadable:
        problems.append(Problem("machines", "", "catalog.missing_machine", {"id": "steam-deck"}))
    if problems:
        return problems, None
    return problems, Catalog(tuple(models[i][1] for i in sorted(models)),
                             {lic["id"]: lic for lic in licenses["licenses"]}, machines, rules,
                             tuple(stores["stores"]))


@dataclass(frozen=True)
class Catalog:
    """A loaded, valid catalog (H4). The documents are shared, not copied: treat them as read-only."""
    models: tuple  # gmod.model/0 documents, sorted by id
    licenses: dict  # license id -> license
    machines: dict  # machine id -> gmod.machine/0 document
    rules: dict  # the gmod.memory_rules/0 document
    stores: tuple = ()  # the stores of stores.json, in its order


class CatalogError(ValueError):
    """`load_catalog` found problems in the catalog; they are in `.problems` (a list of `Problem`)."""

    def __init__(self, problems: list[Problem]):
        super().__init__("catalog.invalid", {"count": len(problems)})
        self.problems = problems


def load_catalog(root: str | Path) -> Catalog:
    """Validate `root` as `validate_catalog` does and return its documents, each file read once; any problem raises
    `CatalogError`."""
    problems, catalog = _scan(Path(root))
    if catalog is None:
        raise CatalogError(problems)
    return catalog
