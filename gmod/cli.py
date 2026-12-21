"""The `gmod` command (H8): detect, fit, recommend, manifest, list, show, export, page and inventory (stdlib, no
network).

Texts come from `gmod.i18n`; `--json` writes codes and parameters only, never translated texts. Exit codes: 0 fine,
1 a negative result or a problem (does not fit, unknown id, stale manifest, invalid catalog), 2 incorrect usage
(argparse, unknown task or license use); with `--json`, usage errors are a problem list too. In `inventory`, 1 is a
`--want` variant that is not complete, and 2 also covers unknown ids and a bad catalog. Docs: docs/tasks/H8.md and H23.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Optional

import gmod
from gart.schema import CODES as SCHEMA_CODES
from gmod import export as export_mod
from gmod import page as page_mod
from gmod.catalog import Catalog, CatalogError, Problem, load_catalog, validate_catalog
from gmod.fit import fit_runtimes
from gmod.hardware import detect_hardware
from gmod.i18n import FALLBACK, available, default_lang, normalise, t
from gmod.inventory import inventory
from gmod.manifest import check_published, publish_version, write_manifest
from gmod.recommend import TASKS, recommend

def default_catalog() -> Path:
    """The `catalog/` of the source tree if a `pyproject.toml` of this project sits next to it; else `./catalog`."""
    tree = Path(gmod.__file__).resolve().parent.parent
    try:
        text = (tree / "pyproject.toml").read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        text = ""
    if re.search(r'^name\s*=\s*"galivelop-models"\s*$', text, re.MULTILINE):
        try:
            found = (tree / "catalog").is_dir()
        except OSError:  # before Python 3.14: keep it, the command reports that it cannot be read
            found = True
        if found:
            return tree / "catalog"
    return Path.cwd() / "catalog"


LIST_KINDS = ("models", "machines", "licenses")


class _Usage(Exception):
    """Incorrect usage: the message for the text output and the code and params for `--json` (by default,
    `cli.usage_error` with argparse's own message as `error`)."""

    def __init__(self, message: str, code: str = "cli.usage_error", params: Optional[dict] = None):
        super().__init__(message)
        self.code = code
        self.params = {"error": message} if params is None else params


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # argparse would print its English usage and exit; main() translates it instead
        raise _Usage(message)


def _printable(text: str) -> str:
    """`text` without lone surrogates (an argument or path that is not UTF-8): each one becomes `\\udcxx`, which a
    strict stream can write and, inside a JSON string, is a valid escape."""
    return text.encode("utf-8", "backslashreplace").decode("utf-8")


def _dump(doc: Any) -> str:
    """Readable JSON as the catalog files are written: sorted keys, indent 2, no ASCII escapes."""
    return _printable(json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False, default=str))


def _text_params(params: dict) -> dict:
    """Parameters for `t()`: a list is joined with ", " (or "—" when empty), a dict becomes JSON, None becomes "—"."""
    out = {}
    for key, value in params.items():
        if isinstance(value, (list, tuple)):
            out[key] = ", ".join(str(v) for v in value) or "—"
        elif isinstance(value, dict):
            out[key] = json.dumps(value, sort_keys=True, ensure_ascii=False)
        else:
            out[key] = "—" if value is None else value
    return out


def _code_text(code: str, params: dict, lang: str) -> str:
    """Text of a stable code; the `gart` schema codes have no scope and are looked up as `schema.<code>`;
    `fit.no_rule` has one text per `missing`."""
    if code == "fit.no_rule" and params.get("missing") in ("runtime", "format", "quantization"):
        code = "fit.no_rule." + params["missing"]
        if code == "fit.no_rule.runtime" and params.get("runtime") is None:
            code = "fit.no_rule.no_engine"
    return t("schema." + code if code in SCHEMA_CODES else code, lang, **_text_params(params))


def _errors_text(errors, lang: str) -> str:
    """Schema errors `[pointer, code, params]` as translated text joined with "; "."""
    return "; ".join(f"{pointer}: {_code_text(code, params, lang)}" for pointer, code, params in errors)


def _problem_dict(p: Problem) -> dict:
    return {"file": p.file, "pointer": p.pointer, "code": p.code, "params": p.params}


class _Out:
    def __init__(self, lang: str, as_json: bool):
        self.lang = lang
        self.json = as_json

    def t(self, key: str, **params) -> str:
        return t(key, self.lang, **_text_params(params))

    def out(self, text: str) -> None:
        print(_printable(text))

    def err(self, text: str) -> None:
        print(text, file=sys.stderr)

    def fail(self, code: str, **params) -> None:
        """An error: `--json` writes it as a problem list on stdout (nothing on stderr); text, one translated line."""
        if self.json:
            self.doc([_problem_dict(Problem("", "", code, params))])
        else:
            self.err(self.t(code, **params))

    def doc(self, doc: Any) -> None:
        print(_dump(doc))

    def problems(self, problems: list) -> None:
        """`--json`: the list on stdout; text: one translated line per problem on stderr."""
        if self.json:
            self.doc([_problem_dict(p) for p in problems])
            return
        for p in problems:
            self.err(self.t("cli.problem", file=p.file, pointer=(":" + p.pointer) if p.pointer else "",
                            text=_code_text(p.code, p.params, self.lang)))


def _parser(lang: str) -> _Parser:
    def h(key: str) -> str:
        return t(key, lang)

    common = _Parser(add_help=False)
    # SUPPRESS: an option given after the command must not be overwritten by the main parser's default (or the reverse)
    common.add_argument("--lang", default=argparse.SUPPRESS, help=h("cli.help.lang"))
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help=h("cli.help.json"))
    common.add_argument("--catalog", default=argparse.SUPPRESS, metavar="DIR", help=h("cli.help.catalog"))
    parser = _Parser(prog="gmod", description=h("cli.help.description"), parents=[common], add_help=False)
    parser.add_argument("-h", "--help", action="help", help=h("cli.help.help"))
    sub = parser.add_subparsers(dest="command", metavar="<" + h("cli.help.command").lower() + ">", parser_class=_Parser)

    def add(name: str, help_key: str) -> _Parser:
        p = sub.add_parser(name, parents=[common], help=h(help_key), description=h(help_key), add_help=False)
        p.add_argument("-h", "--help", action="help", help=parser._option_string_actions["-h"].help)
        return p

    add("detect", "cli.help.detect")
    p = add("fit", "cli.help.fit")
    p.add_argument("variant", help=h("cli.help.fit.variant"))
    p.add_argument("--machine", help=h("cli.help.machine"))
    p = add("recommend", "cli.help.recommend")
    p.add_argument("task", help=h("cli.help.recommend.task"))
    p.add_argument("--machine", help=h("cli.help.machine"))
    p.add_argument("--license-use", dest="license_use", help=h("cli.help.license_use"))
    p = add("manifest", "cli.help.manifest")
    p.add_argument("--check", action="store_true", help=h("cli.help.manifest.check"))
    p.add_argument("--publish", action="store_true", help=h("cli.help.manifest.publish"))
    p = add("list", "cli.help.list")
    p.add_argument("kind", nargs="?", default="models", choices=LIST_KINDS, help=h("cli.help.list.kind"))
    p.add_argument("--task", help=h("cli.help.list.task"))
    p = add("show", "cli.help.show")
    p.add_argument("id", help=h("cli.help.show.id"))
    p = add("export", "cli.help.export")
    p.add_argument("dest", help=h("cli.help.export.dest"))
    p.add_argument("--with-code", dest="with_code", action="store_true", help=h("cli.help.export.with_code"))
    p = add("page", "cli.help.page")
    p.add_argument("dest", help=h("cli.help.page.dest"))
    p = add("inventory", "cli.help.inventory")
    p.add_argument("--want", nargs="+", action="extend", default=[], metavar="ID", help=h("cli.help.inventory.want"))
    p.add_argument("--machine", help=h("cli.help.machine"))
    p.add_argument("--store", nargs="+", action="extend", default=[], metavar="ID=DIR",
                   help=h("cli.help.inventory.store"))
    p.add_argument("--verify", action="store_true", help=h("cli.help.inventory.verify"))
    return parser


def _pre_lang(argv: list[str]) -> str:
    """The `--lang` value, read before the real parse so the help and the usage errors come out translated; without
    one, or with one that `main` rejects, `default_lang()`."""
    pre = _Parser(add_help=False)
    pre.add_argument("--lang")
    try:
        found, _ = pre.parse_known_args(argv)
    except _Usage:  # the real parse reports it
        found = None
    value = (getattr(found, "lang", None) or "").strip().lower()
    return value if value in available() else default_lang()


def _wants_json(argv: list[str]) -> bool:
    """Whether `argv` asks for `--json` (or an abbreviation argparse accepts), read without parsing: a usage error
    leaves no parsed arguments."""
    options = argv[:argv.index("--")] if "--" in argv else argv
    return any(a.startswith("--j") and "--json".startswith(a.split("=", 1)[0]) for a in options)


def _usage_failure(exc: _Usage, lang: str, as_json: bool) -> int:
    if as_json:
        print(_dump([_problem_dict(Problem("", "", exc.code, exc.params))]))
    else:
        print(t("cli.usage_error", lang, error=str(exc)), file=sys.stderr)
    return 2


def _catalog_dir(out: _Out, root: Path, failure: str = "cli.catalog_unreadable") -> bool:
    """Whether `root` is a directory; if not, after the message (`failure` when it cannot even be asked)."""
    try:
        if root.is_dir():
            return True
        root.stat()  # Python 3.14 answers False where it cannot look: tell that apart from "not there"
    except (FileNotFoundError, NotADirectoryError):
        pass
    except OSError as exc:  # PermissionError, from `is_dir` too before Python 3.14
        out.fail(failure, path=str(root), reason=str(exc))
        return False
    out.fail("cli.no_catalog", path=str(root))
    return False


def _load(out: _Out, root: Path) -> Optional[Catalog]:
    if not _catalog_dir(out, root):
        return None
    try:
        return load_catalog(root)
    except OSError as exc:
        out.fail("cli.catalog_unreadable", path=str(root), reason=str(exc))
        return None
    except CatalogError as exc:
        out.problems(exc.problems)
        if not out.json:
            out.err(out.t("catalog.invalid", count=len(exc.problems)))
        return None


def _machine(out: _Out, cat: Catalog, machine_id: Optional[str]):
    """A machine document of the catalog, or the detected hardware; None (after a message) if the id is unknown."""
    if machine_id is None:
        return detect_hardware()
    if machine_id not in cat.machines:
        out.fail("recommend.unknown_machine", machine=machine_id)
        return None
    return cat.machines[machine_id]


def _cmd_detect(out: _Out, args, root: Path) -> int:
    hw = detect_hardware()
    if out.json:
        out.doc({"schema": "gmod.machine/0", **hw.to_dict()})  # H13: the contract grun reads (docs/tasks/H13.md)
        return 0
    unknown = out.t("cli.unknown")
    if hw.cpu:
        out.out(out.t("cli.detect.cpu", model=hw.cpu.model or unknown, cores=hw.cpu.cores, threads=hw.cpu.threads))
    else:
        out.out(out.t("cli.detect.cpu", model=unknown, cores=None, threads=None))
    out.out(out.t("cli.detect.ram", ram=hw.ram_mib) if hw.ram_mib is not None else out.t("cli.detect.ram_unknown"))
    for gpu in hw.gpus:
        out.out(out.t("cli.detect.gpu" if gpu.vram_mib is not None else "cli.detect.gpu_no_vram",
                      name=gpu.name or unknown, vendor=gpu.vendor or unknown, vram=gpu.vram_mib,
                      kind=out.t("cli.detect.gpu_integrated" if gpu.integrated else "cli.detect.gpu_discrete")))
    if not hw.gpus:
        out.out(out.t("cli.detect.no_gpu"))
    out.out(out.t("cli.detect.apis", apis=list(hw.compute_apis)))
    out.out(out.t("cli.detect.os", os=hw.os or unknown))
    return 0


def _mib(value) -> str:
    """A memory size with its unit, or a bare dash when there is no data (never "— MiB")."""
    return "—" if value is None else f"{value} MiB"


def _fit_reason(out: _Out, f) -> str:
    params = dict(f.params)
    params.setdefault("runtime", f.runtime)
    if "pool" in params:
        params["pool"] = out.t("pool." + params["pool"])
    return _code_text(f.reason, params, out.lang)


def _fit_line(out: _Out, f) -> str:
    return out.t("cli.fit.line", runtime=f.runtime, verdict=out.t("verdict." + f.verdict), estimate=_mib(f.estimate_mib),
                 available=_mib(f.available_mib), pool=out.t("pool." + f.pool) if f.pool else None,
                 reason=_fit_reason(out, f))


def _cmd_fit(out: _Out, args, root: Path) -> int:
    cat = _load(out, root)
    if cat is None:
        return 1
    variant = next((v for m in cat.models for v in m["variants"] if v["id"] == args.variant), None)
    if variant is None:
        out.fail("cli.fit.unknown_variant", id=args.variant)
        return 1
    machine = _machine(out, cat, args.machine)
    if machine is None:
        return 1
    fits = fit_runtimes(variant, machine, cat.rules)
    if out.json:
        out.doc([f.to_dict() for f in fits])
    else:
        for f in fits:
            out.out(_fit_line(out, f))
    if not any(f.verdict in ("fits", "tight") for f in fits):
        if not out.json:
            out.err(out.t("cli.fit.none", id=args.variant))
        return 1
    return 0


def _cmd_recommend(out: _Out, args, root: Path) -> int:
    cat = _load(out, root)
    if cat is None:
        return 1
    machine = _machine(out, cat, args.machine)
    if machine is None:
        return 1
    try:
        recs = recommend(args.task, machine, cat, license_use=args.license_use)
    except ValueError as exc:
        if not (len(exc.args) == 2 and isinstance(exc.args[0], str) and exc.args[0].startswith("recommend.")
                and isinstance(exc.args[1], dict)):
            raise
        out.fail(exc.args[0], **exc.args[1])
        return 2
    if out.json:
        out.doc([r.to_dict() for r in recs])
    for n, r in enumerate(recs, 1):
        if not out.json:
            out.out(out.t("cli.recommend.line", n=n, variant=r.variant, license=r.license,
                          verdict=out.t("verdict." + r.fit.verdict), estimate=_mib(r.fit.estimate_mib),
                          runtime=r.fit.runtime, pool=out.t("pool." + r.fit.pool)))
    if not recs:
        if not out.json:
            out.err(out.t("cli.recommend.empty", task=args.task))
        return 1
    return 0


def _version(out: _Out, root: Path) -> Optional[str]:
    pyproject = root.parent / "pyproject.toml"
    try:
        if not pyproject.is_file():
            out.fail("cli.no_pyproject", path=str(root.parent))
            return None
        return export_mod.project_version(pyproject)
    except (OSError, UnicodeError) as exc:
        out.fail("cli.pyproject_unreadable", path=str(pyproject), reason=str(exc))
        return None
    except ValueError as exc:
        out.fail(exc.args[0], path=str(pyproject))
        return None


def _cmd_manifest(out: _Out, args, root: Path) -> int:
    if args.publish and args.check:
        raise _Usage(out.t("cli.manifest.publish_check"), "cli.manifest.publish_check", {})
    if not _catalog_dir(out, root, "cli.catalog_unreadable" if args.check else "cli.manifest.write_failed"):
        return 1
    version = _version(out, root)
    if version is None:
        return 1
    written = None
    try:
        if args.publish:
            problems = publish_version(root, version)
            if problems:
                out.problems(problems)
                return 1
        if not args.check:
            written = write_manifest(root, version)
    except OSError as exc:
        out.fail("cli.manifest.write_failed", path=str(root), reason=str(exc))
        return 1
    try:
        problems = check_published(root, version)
    except OSError as exc:
        out.fail("cli.catalog_unreadable", path=str(root), reason=str(exc))
        return 1
    if problems:
        out.problems(problems)
        return 1
    if out.json:
        out.doc([])
    elif written is not None and args.publish:
        out.out(out.t("cli.manifest.published", version=version, digest=written.digest))
    elif written is not None:
        out.out(out.t("cli.manifest.written", count=len(written.files), version=version, digest=written.digest))
    else:
        out.out(out.t("cli.manifest.ok"))
    return 0


def _cmd_list(out: _Out, args, root: Path) -> int:
    cat = _load(out, root)
    if cat is None:
        return 1
    if args.task is not None:
        if args.task not in TASKS:
            out.fail("recommend.unknown_task", task=args.task)
            return 2
    if args.kind == "models":
        rows = [{"id": m["id"], "name": m.get("name") or m["id"], "tasks": list(m["tasks"]),
                 "variants": [v["id"] for v in m["variants"]]}
                for m in cat.models if args.task is None or args.task in m["tasks"]]
        key = "cli.list.model"
    elif args.kind == "machines":
        rows = [{"id": i, "name": d.get("name") or i} for i, d in sorted(cat.machines.items())]
        key = "cli.list.machine"
    else:
        rows = [{"id": i, "name": d.get("name") or i} for i, d in sorted(cat.licenses.items())]
        key = "cli.list.license"
    if out.json:
        out.doc(rows)
    else:
        for r in rows:
            out.out(out.t(key, **{**r, "variants": len(r.get("variants", []))}))
    return 0


def _cmd_show(out: _Out, args, root: Path) -> int:
    cat = _load(out, root)
    if cat is None:
        return 1
    found = next((m for m in cat.models if m["id"] == args.id), None)
    if found is None:
        found = next((v for m in cat.models for v in m["variants"] if v["id"] == args.id), None)
    if found is None:
        found = cat.machines.get(args.id) or cat.licenses.get(args.id)
    if found is None:
        out.fail("cli.show.not_found", id=args.id)
        return 1
    out.doc(found)
    return 0


def _cmd_export(out: _Out, args, root: Path) -> int:
    try:
        export_mod.export_catalog(args.dest, root.parent, root, args.with_code)
    except export_mod.ExportError as exc:
        if exc.problems:
            out.problems(exc.problems)
        elif out.json:
            out.problems([Problem("", "", exc.code, exc.params)])
        else:
            params = dict(exc.params)
            if "errors" in params:
                params["errors"] = _errors_text(params["errors"], out.lang)
            out.err(out.t(exc.code, **params))
        return exc.status
    if out.json:
        out.doc([])
    return 0


def _cmd_page(out: _Out, args, root: Path) -> int:
    if not _catalog_dir(out, root):
        return 1
    version = _version(out, root)
    if version is None:
        return 1
    try:
        problems = validate_catalog(root) + check_published(root, version)
        manifest_doc = None if problems else json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    except OSError as exc:
        out.fail("cli.catalog_unreadable", path=str(root), reason=str(exc))
        return 1
    if problems:
        out.problems(problems)
        return 1
    dest = Path(args.dest)
    try:
        taken = dest.is_symlink() or (dest.exists() and (not dest.is_dir() or any(dest.iterdir())))
    except OSError as exc:
        out.fail("cli.dest_unreadable", dest=str(dest), reason=str(exc))
        return 1
    if taken:
        out.fail("cli.dest_not_empty", dest=str(dest))
        return 2
    try:
        page_mod.write_page(dest, page_mod.build_page(load_catalog(root), manifest_doc))
    except OSError as exc:
        out.fail("cli.page.write_failed", dest=str(dest), reason=str(exc))
        return 1
    except ValueError as exc:
        if not exc.args or exc.args[0] != "page.invalid":
            raise
        if out.json:
            out.fail("page.invalid", errors=exc.args[1]["errors"])
        else:
            out.err(out.t("page.invalid", errors=_errors_text(exc.args[1]["errors"], out.lang)))
        return 1
    if out.json:
        out.doc([])
    else:
        out.out(out.t("cli.page.written", dest=str(dest)))
    return 0


def _size(value: int) -> str:
    """Bytes as whole MiB, rounded up."""
    return _mib(-(-value // (1024 * 1024)))


def _table(out: _Out, title: str, columns: tuple, rows: list) -> None:
    """A titled table with one `cli.inventory.col.*` header per column; nothing without rows."""
    if not rows:
        return
    cells = [[out.t("cli.inventory.col." + c) for c in columns]]
    cells += [[_printable(str(value)) for value in row] for row in rows]
    widths = [max(len(row[i]) for row in cells) for i in range(len(columns))]
    out.out("")
    out.out(out.t(title))
    for row in cells:
        out.out("  " + "  ".join(value.ljust(width) for value, width in zip(row, widths)).rstrip())


def _inventory_tables(out: _Out, result) -> None:
    """The text output. The unknown files have no total: not all of them are space to reclaim."""
    def state(value: str) -> str:
        return out.t("cli.inventory.state." + value)

    if not result.variants:
        out.out(out.t("cli.inventory.empty"))
    _table(out, "cli.inventory.variants", ("variant", "store", "state", "size", "missing", "folder"),
           [(v.id, loc.store, state(loc.state), _size(loc.bytes), ", ".join(loc.missing) or "—", loc.path)
            for v in result.variants for loc in v.locations])
    _table(out, "cli.inventory.want", ("variant", "state"), [(w.id, state(w.state)) for w in result.want])
    fits = {v.id: v.fit for v in result.variants}
    fits.update((w.id, w.fit) for w in result.want)
    _table(out, "cli.inventory.fit", ("variant", "verdict", "estimate", "available", "pool", "reason"),
           [(i, out.t("verdict." + f.verdict), _mib(f.estimate_mib), _mib(f.available_mib),
             out.t("pool." + f.pool) if f.pool else "—", _fit_reason(out, f)) for i, f in fits.items()])
    _table(out, "cli.inventory.duplicates", ("file", "size", "reclaimable", "store", "path"),
           [((d.name, _size(d.bytes), _size(d.reclaimable_bytes)) if n == 0 else ("", "", "")) + (store, path)
            for d in result.duplicates for n, (store, path) in enumerate(d.copies)])
    _table(out, "cli.inventory.unknown", ("store", "size", "path"),
           [(u.store, _size(u.bytes), u.path) for u in result.unknown])
    _table(out, "cli.inventory.disks", ("folder", "free", "total", "stores"),
           [(d.path, _size(d.free_bytes), _size(d.total_bytes), ", ".join(d.stores)) for d in result.disks])
    _table(out, "cli.inventory.problems", ("store", "problem"),
           [(p.store, _code_text(p.code, {"path": p.path, "reason": p.reason}, out.lang)) for p in result.problems])


def _cmd_inventory(out: _Out, args, root: Path) -> int:
    stores = {}
    for value in args.store:
        store_id, equals, folder = value.partition("=")
        if not equals:
            raise _Usage(out.t("cli.inventory.bad_store", value=value), "cli.inventory.bad_store", {"value": value})
        stores[store_id] = folder
    cat = _load(out, root)
    if cat is None:
        return 2
    try:
        result = inventory(cat, stores=stores, want=args.want, verify=args.verify, machine=args.machine)
    except OSError as exc:  # what the scan does not turn into a problem of its own
        out.fail("inventory.unreadable", path=str(exc.filename or "."), reason=str(exc))
        return 1
    except ValueError as exc:
        if not (len(exc.args) == 2 and isinstance(exc.args[0], str) and isinstance(exc.args[1], dict)):
            raise
        out.fail(exc.args[0], **exc.args[1])
        return 2
    if out.json:
        out.doc({"schema": "gmod.inventory/0", **result.to_dict()})
    else:
        _inventory_tables(out, result)
    incomplete = [w.id for w in result.want if w.state != "complete"]
    if incomplete and not out.json:
        out.err(out.t("cli.inventory.want_incomplete", ids=incomplete))
    return 1 if incomplete else 0


COMMANDS = {"detect": _cmd_detect, "fit": _cmd_fit, "recommend": _cmd_recommend, "manifest": _cmd_manifest,
            "list": _cmd_list, "show": _cmd_show, "export": _cmd_export, "page": _cmd_page,
            "inventory": _cmd_inventory}


def main(argv: list[str] | None = None) -> int:
    args_in = list(sys.argv[1:] if argv is None else argv)
    lang = _pre_lang(args_in)
    parser = _parser(lang)
    try:
        args = parser.parse_args(args_in)
        if args.command is None:
            raise _Usage(t("cli.missing_command", lang), "cli.missing_command", {})
    except _Usage as exc:
        as_json = _wants_json(args_in)
        if as_json:  # argparse quotes the translated `<command>` metavar: take the message of the fallback parser
            try:
                _parser(FALLBACK).parse_args(args_in)
            except _Usage as fallback:
                exc = fallback
        return _usage_failure(exc, lang, as_json)
    except SystemExit as exc:  # --help
        return exc.code if isinstance(exc.code, int) else 0
    given = getattr(args, "lang", None)
    if given is not None and given.strip().lower() not in available():
        message = t("cli.unknown_lang", default_lang()).format(lang=given, available=", ".join(sorted(available())))
        if getattr(args, "json", False):
            print(_dump([_problem_dict(Problem("", "", "cli.unknown_lang",
                                               {"lang": given, "available": sorted(available())}))]))
        else:
            print(message, file=sys.stderr)
        return 2
    lang = normalise(given or lang)
    out = _Out(lang, getattr(args, "json", False))
    root = Path(getattr(args, "catalog", None) or default_catalog())
    try:
        return COMMANDS[args.command](out, args, root)
    except _Usage as exc:
        return _usage_failure(exc, lang, out.json)


if __name__ == "__main__":
    sys.exit(main())
