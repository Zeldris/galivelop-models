"""The atlas page (H8 step 3): `atlas.json` (`gmod.page/0`) and a self-contained `index.html` in es and en.

`build_page` and `render_html` are pure (no clock, no randomness: the same input gives the same bytes); only
`write_page` touches the disk. Every catalog value goes through `html.escape`. Docs: docs/tasks/H8.md.
"""
from __future__ import annotations

import html
import json
import os
import shutil
from pathlib import Path

from gmod.catalog import Catalog, validate_document
from gmod.i18n import t

PAGE_KIND = "gmod.page/0"
LANGS = ("es", "en")
TEXT_KEYS = (
    "page.title", "page.intro", "page.version", "page.digest", "page.models", "page.machines", "page.licenses",
    "page.col.model", "page.col.tasks", "page.col.base", "page.col.variant", "page.col.format",
    "page.col.quantization", "page.col.size", "page.col.license", "page.col.machine", "page.col.ram",
    "page.col.gpus", "page.col.apis", "page.col.uses", "page.gpu.integrated", "page.gpu.discrete",
    "page.gpu.shared", "page.none", "page.footer",
)


def build_page(catalog: Catalog, manifest_doc: dict) -> dict:
    """The `gmod.page/0` document of a loaded catalog and its manifest document (codes and numbers only)."""
    models = []
    for m in sorted(catalog.models, key=lambda m: m["id"]):
        entry = {"id": m["id"], "tasks": list(m["tasks"]), "variants": [
            {"id": v["id"], "format": v["format"], "quantization": v["quantization"], "bytes": v["bytes"],
             "license": v["license"]} for v in m["variants"]]}
        if m.get("base"):
            entry["base"] = m["base"]
        models.append(entry)
    machines = [{"id": i, "ramMiB": d["ramMiB"],
                 "gpus": [{"integrated": g["integrated"], "vramMiB": g["vramMiB"], "sharedMemory": g["sharedMemory"]}
                          for g in d["gpus"]],
                 "computeApis": list(d["computeApis"])} for i, d in sorted(catalog.machines.items())]
    licenses = [{"id": i, "uses": list(d["uses"])} for i, d in sorted(catalog.licenses.items())]
    return {"kind": PAGE_KIND, "catalogVersion": manifest_doc["catalogVersion"], "digest": manifest_doc["digest"],
            "models": models, "machines": machines, "licenses": licenses}


def page_texts(lang: str) -> dict:
    """The `page.*` texts of one language."""
    return {k: t(k, lang) for k in TEXT_KEYS}


def _e(value) -> str:
    return html.escape(str(value), quote=True)


def _tx(key: str, es: dict, en: dict) -> str:
    return f'<span lang="es">{_e(es[key])}</span><span lang="en">{_e(en[key])}</span>'


def _codes(values) -> str:
    return ", ".join(f"<code>{_e(v)}</code>" for v in values)


def _table(head: list, rows: list, es: dict, en: dict) -> str:
    th = "".join(f"<th>{_tx(k, es, en)}</th>" for k in head)
    body = "\n".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table>\n<thead><tr>{th}</tr></thead>\n<tbody>\n{body}\n</tbody>\n</table>"


def _size(n: int) -> str:
    return f"{n / 1024 ** 3:.2f} GiB" if n >= 1024 ** 3 else f"{n / 1024 ** 2:.1f} MiB"


_CSS = """body{font-family:system-ui,sans-serif;margin:2rem auto;max-width:72rem;padding:0 1rem;line-height:1.4}
table{border-collapse:collapse;width:100%;margin-bottom:1.5rem}th,td{border:1px solid #bbb;padding:.3rem .5rem;text-align:left;vertical-align:top}
th{background:#eee}code{font-size:.9em}.meta{color:#444}
html[lang=es] [lang=en],html[lang=en] [lang=es]{display:none}
.langs button{margin-right:.4rem}"""

_JS = """for(const b of document.querySelectorAll("[data-lang]"))b.addEventListener("click",()=>{document.documentElement.lang=b.dataset.lang});"""


def render_html(page: dict, es: dict, en: dict) -> str:
    """The `index.html` of a `gmod.page/0` document; `es` and `en` are the `page.*` texts (see `page_texts`)."""
    none = _tx("page.none", es, en)
    model_rows = []
    for m in page["models"]:
        for n, v in enumerate(m["variants"]):
            first = [f"<code>{_e(m['id'])}</code>", _codes(m["tasks"]),
                     f"<code>{_e(m['base'])}</code>" if m.get("base") else none] if n == 0 else ["", "", ""]
            model_rows.append(first + [f"<code>{_e(v['id'])}</code>", _e(v["format"]), _e(v["quantization"]),
                                       f"{_e(_size(v['bytes']))} ({_e(v['bytes'])} B)", f"<code>{_e(v['license'])}</code>"])
    machine_rows = []
    for d in page["machines"]:
        gpus = "<br>".join(
            (_tx("page.gpu.integrated" if g["integrated"] else "page.gpu.discrete", es, en)
             + (f", {_e(g['vramMiB'])} MiB" if g["vramMiB"] is not None else "")
             + (", " + _tx("page.gpu.shared", es, en) if g["sharedMemory"] else "")) for g in d["gpus"]) or none
        machine_rows.append([f"<code>{_e(d['id'])}</code>", f"{_e(d['ramMiB'])} MiB" if d["ramMiB"] is not None else none, gpus, _codes(d["computeApis"]) or none])
    license_rows = [[f"<code>{_e(d['id'])}</code>", _codes(d["uses"]) or none] for d in page["licenses"]]
    parts = [
        "<!DOCTYPE html>",
        '<html lang="es">',
        '<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
        "<title>galivelop-models</title>",
        f"<style>\n{_CSS}\n</style></head>",
        "<body>",
        '<p class="langs"><button type="button" data-lang="es">Español</button>'
        '<button type="button" data-lang="en">English</button></p>',
        f"<h1>{_tx('page.title', es, en)}</h1>",
        f"<p>{_tx('page.intro', es, en)}</p>",
        f'<p class="meta">{_tx("page.version", es, en)}: <code>{_e(page["catalogVersion"])}</code> · '
        f'{_tx("page.digest", es, en)}: <code>{_e(page["digest"])}</code></p>',
        f"<h2>{_tx('page.models', es, en)}</h2>",
        _table(["page.col.model", "page.col.tasks", "page.col.base", "page.col.variant", "page.col.format",
                "page.col.quantization", "page.col.size", "page.col.license"], model_rows, es, en),
        f"<h2>{_tx('page.machines', es, en)}</h2>",
        _table(["page.col.machine", "page.col.ram", "page.col.gpus", "page.col.apis"], machine_rows, es, en),
        f"<h2>{_tx('page.licenses', es, en)}</h2>",
        _table(["page.col.license", "page.col.uses"], license_rows, es, en),
        f'<p class="meta">{_tx("page.footer", es, en)}</p>',
        f"<script>{_JS}</script>",
        "</body>",
        "</html>",
    ]
    return "\n".join(parts) + "\n"


def write_page(dest: Path, page: dict) -> None:
    """Write `atlas.json` and `index.html` into `dest` (created if missing); all or nothing: the document is validated
    and both files composed first, written into a sibling temporary and renamed at the end."""
    errors = validate_document(page, PAGE_KIND)
    if errors:
        raise ValueError("page.invalid", {"errors": errors})
    atlas = json.dumps(page, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    index = render_html(page, page_texts("es"), page_texts("en"))
    dest = Path(dest)
    inside = dest.is_dir()
    parents = [] if inside else [p for p in dest.parents if not p.exists()]  # to be created, the deepest first
    tmp = (dest if inside else dest.parent) / f".gmod-page-{os.urandom(8).hex()}"
    names = ["atlas.json", "index.html"]
    renaming = done = False
    try:
        if not inside:
            dest.parent.mkdir(parents=True, exist_ok=True)
        tmp.mkdir()  # not `tempfile.mkdtemp`: the permissions follow the umask
        (tmp / "atlas.json").write_text(atlas, encoding="utf-8")
        (tmp / "index.html").write_text(index, encoding="utf-8")
        if inside:  # an existing empty directory stays (mode and owner); the files move into it
            for name in names:
                os.rename(tmp / name, dest / name)
            tmp.rmdir()
        else:
            renaming = True
            os.rename(tmp, dest)
        done = True
    finally:
        if not done:
            if renaming and not os.path.lexists(tmp):
                shutil.rmtree(dest, ignore_errors=True)
            for name in names:
                if inside and not os.path.lexists(tmp / name):
                    (dest / name).unlink(missing_ok=True)
            shutil.rmtree(tmp, ignore_errors=True)
            for parent in parents:
                try:
                    parent.rmdir()
                except OSError:
                    pass
