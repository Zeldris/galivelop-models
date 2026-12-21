"""H8 step 2: the `gmod` command in es and en, `fit_runtimes`, and the exit codes with their messages."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import gmod
from gmod import build_manifest, check_published, fit_runtimes, validate_catalog, write_manifest
from gart.schema import check_schema, validate
from gmod.catalog import SCHEMAS_DIR, load_schema
from gmod.cli import default_catalog, main
from gmod.hardware import Cpu, Gpu, Hardware
from gmod.manifest import publish_version
from tests.test_fit import gpu, machine, rule, rules_doc, variant
from tests.test_inventory import DIFFUSION, Tree, _catalog

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
VARIANT = "qwen2.5-1.5b-instruct:gguf-q4_k_m"  # one engine (ollama); about 2059 MiB on the Steam Deck

HW = Hardware(Cpu("Test CPU", 4, 8), 16384, (Gpu("Test GPU", "AMD", True, None, True),), ("vulkan", "cpu"), "linux")
TINY = Hardware(Cpu("Tiny", 1, 1), 512, (), ("cpu",), "linux")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TempRepo(unittest.TestCase):
    """A copy of the catalog with a pyproject.toml next to it, in a temporary directory."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "repo"
        self.repo.mkdir()
        shutil.copytree(CATALOG, self.repo / "catalog")
        shutil.copy(ROOT / "pyproject.toml", self.repo / "pyproject.toml")
        self.catalog = self.repo / "catalog"
        # no published versions in the copy: a test that edits a file sees manifest.stale alone
        (self.catalog / "published.json").write_text('{"kind": "gmod.published/0", "versions": {}}\n', encoding="utf-8")


class FitRuntimesTest(unittest.TestCase):
    def test_one_fit_per_engine_in_id_order_and_fit_is_the_best(self):
        rules = rules_doc(rule("b", overheadMiB=100), rule("a", overheadMiB=5000))
        m = machine([gpu(3000)], apis=("cuda",))
        got = fit_runtimes(variant(1000, runtimes=("b", "a")), m, rules)
        self.assertEqual([(f.runtime, f.verdict) for f in got], [("a", "no"), ("b", "fits")])
        self.assertEqual(gmod.fit.fit(variant(1000, runtimes=("b", "a")), m, rules), got[1])

    def test_unknown_engine_is_listed_with_its_reason(self):
        got = fit_runtimes(variant(1000, runtimes=("x", "eng")), machine([gpu(3000)], apis=("cuda",)), rules_doc())
        self.assertEqual([(f.runtime, f.verdict, f.reason) for f in got], [("eng", "fits", "fit.ok"), ("x", "unknown", "fit.no_rule")])

    def test_no_engines(self):
        self.assertEqual(fit_runtimes(variant(1000, runtimes=()), machine(), rules_doc()), [])


class DetectTest(unittest.TestCase):
    def test_text_es_and_en(self):
        with mock.patch("gmod.cli.detect_hardware", return_value=HW):
            code, out, err = run("detect", "--lang", "es")
            self.assertEqual((code, err), (0, ""))
            self.assertIn("CPU: Test CPU (4 núcleos, 8 hilos)", out)
            self.assertIn("API de cómputo: vulkan, cpu", out)
            self.assertIn("integrada", out)
            code, out, err = run("--lang", "en", "detect")
            self.assertIn("CPU: Test CPU (4 cores, 8 threads)", out)
            self.assertIn("Compute APIs: vulkan, cpu", out)
            self.assertIn("integrated", out)

    def test_json_is_the_hardware_in_both_languages(self):
        with mock.patch("gmod.cli.detect_hardware", return_value=HW):
            es = run("detect", "--json", "--lang", "es")
            en = run("detect", "--json", "--lang", "en")
        self.assertEqual(es, en)
        self.assertEqual(json.loads(es[1]), {"schema": "gmod.machine/0", **HW.to_dict()})

    def test_json_validates_against_the_detect_schema(self):
        # H20: the output has its own schema file; it is read as shipped, not rewritten in memory
        schema = json.loads((SCHEMAS_DIR / "gmod.detect.0.json").read_text(encoding="utf-8"))
        check_schema(schema)
        partial = Hardware(cpu=Cpu(model=None, cores=None, threads=8), ram_mib=None, gpus=(), compute_apis=(), os=None)
        for hw in (partial, HW, Hardware(cpu=None, ram_mib=None, gpus=(), compute_apis=(), os=None)):
            with mock.patch("gmod.cli.detect_hardware", return_value=hw):
                doc = json.loads(run("detect", "--json")[1])
            self.assertEqual(validate(doc, schema), [], doc)
        self.assertEqual([(e.path, e.code) for e in validate({**doc, "ramMiB": 1.5}, schema)], [("/ramMiB", "type")])
        self.assertEqual([(e.code, e.params) for e in validate({**doc, "kind": "x"}, schema)],
                         [("additionalProperties", {"name": "kind"})])

    def test_detect_schema_shares_its_definitions_with_the_machine_schema(self):
        schema = json.loads((SCHEMAS_DIR / "gmod.detect.0.json").read_text(encoding="utf-8"))
        machine = load_schema("gmod.machine/0")
        hardware = ["computeApis", "cpu", "gpus", "os", "ramMiB"]
        self.assertEqual(sorted(schema["required"]), sorted([*hardware, "schema"]))
        self.assertEqual(sorted(schema["properties"]), sorted([*hardware, "schema"]))
        self.assertEqual(schema["properties"]["schema"], {"const": "gmod.machine/0"})
        self.assertIs(schema["additionalProperties"], False)
        # A detected CPU may not know its model or cores (Windows, some ARM boards); a catalog machine must
        cpu = schema["properties"]["cpu"]["properties"]
        for field, kind in (("model", "string"), ("cores", "integer")):
            self.assertEqual(cpu[field]["type"], [kind, "null"], field)
            cpu[field]["type"] = kind
        for name in hardware:
            self.assertEqual(schema["properties"][name], machine["properties"][name], name)


class FitTest(unittest.TestCase):
    def test_machine_of_the_catalog_es_and_en(self):
        code, out, err = run("fit", VARIANT, "--machine", "steam-deck", "--lang", "es")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("ollama: cabe · estimación 2059 MiB · disponible 16384 MiB · memoria compartida · Cabe con margen", out)
        code, out, err = run("fit", VARIANT, "--machine", "steam-deck", "--lang", "en")
        self.assertIn("ollama: fits · estimate 2059 MiB · available 16384 MiB · shared memory · Fits with margin", out)

    def test_json_has_codes_and_no_texts(self):
        es = run("fit", VARIANT, "--machine", "steam-deck", "--json", "--lang", "es")
        en = run("--json", "--lang", "en", "fit", VARIANT, "--machine", "steam-deck")
        self.assertEqual(es, en)
        doc = json.loads(es[1])
        self.assertEqual(doc[0]["reason"]["code"], "fit.ok")
        self.assertEqual(doc[0]["verdict"], "fits")
        self.assertNotIn("Cabe", es[1])
        self.assertNotIn("memoria", es[1])

    def test_without_machine_uses_the_detected_hardware(self):
        with mock.patch("gmod.cli.detect_hardware", return_value=HW) as detect:
            code, out, err = run("fit", VARIANT, "--lang", "en")
        detect.assert_called_once_with()
        self.assertEqual((code, err), (0, ""))
        self.assertIn("available 16384 MiB", out)

    def test_does_not_fit_exits_1_with_the_reason(self):
        with mock.patch("gmod.cli.detect_hardware", return_value=TINY):
            code, out, err = run("fit", VARIANT, "--lang", "es")
        self.assertEqual(code, 1)
        self.assertIn("ollama: no cabe", out)
        self.assertIn("No cabe: necesita", out)
        self.assertEqual(err.strip(), f"La variante {VARIANT} no tiene ningún motor que quepa.")
        with mock.patch("gmod.cli.detect_hardware", return_value=TINY):
            self.assertEqual(run("fit", VARIANT, "--lang", "en")[2].strip(), f"Variant {VARIANT} has no engine that fits.")

    def test_unknown_variant_and_machine_exit_1(self):
        self.assertEqual(run("fit", "nope:x", "--machine", "steam-deck", "--lang", "en"),
                         (1, "", "The catalog has no variant nope:x.\n"))
        self.assertEqual(run("fit", VARIANT, "--machine", "nope", "--lang", "es"), (1, "", "Máquina desconocida: nope.\n"))


class RecommendTest(unittest.TestCase):
    def test_lines_in_es_and_en(self):
        code, out, err = run("recommend", "text", "--machine", "steam-deck", "--lang", "es")
        self.assertEqual((code, err), (0, ""))
        first = out.splitlines()[0]
        self.assertTrue(first.startswith("1. qwen3.5-9b:gguf-q4_k_m · licencia apache-2.0 · cabe · "), first)
        self.assertTrue(first.endswith("· ollama · memoria compartida"), first)
        en = run("--lang", "en", "recommend", "text", "--machine", "steam-deck")[1].splitlines()[0]
        self.assertTrue(en.startswith("1. qwen3.5-9b:gguf-q4_k_m · license apache-2.0 · fits · "), en)
        self.assertTrue(en.endswith("· shared memory"), en)

    def test_json_same_in_both_languages_and_in_library_order(self):
        es = run("recommend", "text", "--machine", "steam-deck", "--json", "--lang", "es")
        self.assertEqual(es, run("recommend", "text", "--machine", "steam-deck", "--json", "--lang", "en"))
        docs = json.loads(es[1])
        self.assertEqual(docs[0]["variant"], "qwen3.5-9b:gguf-q4_k_m")
        self.assertEqual(docs[0]["fit"]["reason"]["code"], "fit.ok")

    def test_license_use_filters(self):
        every = run("recommend", "image", "--machine", "steam-deck", "--json")[1]
        filtered = run("recommend", "image", "--machine", "steam-deck", "--license-use", "commercial", "--json")[1]
        self.assertIn("flux3-image-klein", every)  # its license is unconfirmed (invariant 8)
        self.assertNotIn("flux3-image-klein", filtered)

    def test_without_machine_uses_the_detected_hardware(self):
        with mock.patch("gmod.cli.detect_hardware", return_value=HW):
            code, out, _ = run("recommend", "text", "--lang", "en")
        self.assertEqual(code, 0)
        self.assertIn("qwen3.5-9b", out)

    def test_empty_list_exits_1_with_the_reason(self):
        with mock.patch("gmod.cli.detect_hardware", return_value=TINY):
            self.assertEqual(run("recommend", "text", "--lang", "es"), (1, "", "Ninguna variante de text cabe en esta máquina.\n"))
            self.assertEqual(run("recommend", "text", "--json")[:2], (1, "[]\n"))

    def test_unknown_task_and_use_exit_2_unknown_machine_1(self):
        self.assertEqual(run("recommend", "poetry", "--machine", "steam-deck", "--lang", "en"), (2, "", "Unknown task: poetry.\n"))
        self.assertEqual(run("recommend", "text", "--machine", "steam-deck", "--license-use", "x", "--lang", "es"),
                         (2, "", "Uso de licencia desconocido: x.\n"))
        self.assertEqual(run("recommend", "text", "--machine", "nope", "--lang", "en"), (1, "", "Unknown machine: nope.\n"))


class ListShowTest(unittest.TestCase):
    def test_list_kinds_and_task(self):
        code, out, _ = run("list", "--lang", "es")
        self.assertEqual(code, 0)
        self.assertIn("qwen3.5-9b — Qwen3.5 9B [text, vision], variantes: 1", out)
        self.assertIn("variants: 1", run("list", "models", "--lang", "en")[1])
        self.assertEqual(run("list", "machines", "--lang", "en")[1].splitlines()[-1], "steam-deck — Steam Deck")
        self.assertIn("apache-2.0 — ", run("list", "licenses")[1])
        tts = run("list", "--task", "tts", "--lang", "en")[1]
        self.assertIn("qwen3-tts-0.6b-base", tts)
        self.assertNotIn("qwen3.5-9b", tts)
        self.assertEqual(run("list", "--task", "poetry", "--lang", "en"), (2, "", "Unknown task: poetry.\n"))

    def test_list_json(self):
        docs = json.loads(run("list", "--json", "--lang", "es")[1])
        self.assertEqual(docs[0]["id"], "flux2-klein-4b")
        self.assertEqual(docs[0]["variants"], ["flux2-klein-4b:gguf-q8_0"])
        self.assertEqual(run("list", "--json", "--lang", "es"), run("list", "--json", "--lang", "en"))

    def test_show_finds_models_variants_machines_and_licenses(self):
        for ident, kind in (("qwen3.5-9b", "gmod.model/0"), ("steam-deck", "gmod.machine/0"), ("apache-2.0", None)):
            code, out, err = run("show", ident, "--lang", "en")
            self.assertEqual((code, err, json.loads(out)["id"]), (0, "", ident))
            if kind:
                self.assertEqual(json.loads(out)["kind"], kind)
        self.assertEqual(json.loads(run("show", VARIANT)[1])["id"], VARIANT)

    def test_show_missing_exits_1(self):
        self.assertEqual(run("show", "nope", "--lang", "es"),
                         (1, "", "No hay ningún modelo, variante, máquina ni licencia con el id nope.\n"))
        self.assertEqual(run("show", "nope", "--lang", "en")[2], "There is no model, variant, machine or license with the id nope.\n")


class CatalogOptionTest(TempRepo):
    def test_default_catalog_is_the_source_trees(self):
        self.assertEqual(default_catalog(), CATALOG)

    def test_default_catalog_outside_a_source_tree_is_cwd_catalog(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        fake = Path(tmp.name) / "site-packages" / "gmod" / "__init__.py"
        fake.parent.mkdir(parents=True)
        (fake.parent.parent / "catalog").mkdir()  # a catalog next to the package, but no pyproject.toml of the project
        with mock.patch.object(gmod, "__file__", str(fake)), mock.patch("pathlib.Path.cwd", return_value=Path("/work")):
            self.assertEqual(default_catalog(), Path("/work/catalog"))
            (fake.parent.parent / "pyproject.toml").write_text('[project]\nname = "other"\n', encoding="utf-8")
            self.assertEqual(default_catalog(), Path("/work/catalog"))
            (fake.parent.parent / "pyproject.toml").write_text('[project]\nname = "galivelop-models"\n', encoding="utf-8")
            self.assertEqual(default_catalog(), fake.parent.parent / "catalog")

    def test_no_catalog_says_to_use_the_option(self):
        missing = str(self.repo / "nowhere")
        self.assertIn("--catalog", run("list", "--catalog", missing, "--lang", "es")[2])
        self.assertIn("--catalog", run("list", "--catalog", missing, "--lang", "en")[2])

    def test_invalid_catalog_exits_1_with_the_problems(self):
        (self.catalog / "licenses.json").write_text("{", encoding="utf-8")
        code, out, err = run("list", "--catalog", str(self.catalog), "--lang", "es")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("licenses.json: JSON no válido", err)
        self.assertIn("El catálogo no es válido: ", err)
        code, out, err = run("list", "--catalog", str(self.catalog), "--lang", "en", "--json")
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(json.loads(out)[0]["code"], "canon.syntax")
        self.assertEqual(set(json.loads(out)[0]), {"file", "pointer", "code", "params"})

    def test_schema_codes_are_translated(self):
        path = self.catalog / "machines" / "steam-deck.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        del doc["ramMiB"]
        path.write_text(json.dumps(doc), encoding="utf-8")
        err = run("list", "--catalog", str(self.catalog), "--lang", "en")[2]
        self.assertIn("machines/steam-deck.json: The required field ramMiB is missing.", err)
        self.assertIn("machines/steam-deck.json: Falta el campo obligatorio ramMiB.",
                      run("list", "--catalog", str(self.catalog), "--lang", "es")[2])

    def test_missing_catalog_dir(self):
        missing = str(self.repo / "nowhere")
        self.assertEqual(run("list", "--catalog", missing, "--lang", "en"), (1, "", f"There is no catalog at {missing}; use --catalog.\n"))


class ManifestTest(TempRepo):
    def test_check_and_write(self):
        cat = ["--catalog", str(self.catalog)]
        # the copy of the repo's catalog is up to date
        code, out, err = run("manifest", "--check", *cat, "--lang", "es")
        self.assertEqual((code, out, err), (0, "El manifiesto está al día.\n", ""))
        (self.catalog / "licenses.json").write_text((self.catalog / "licenses.json").read_text(encoding="utf-8") + "\n", encoding="utf-8")
        code, out, err = run("manifest", "--check", *cat, "--lang", "en")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("manifest.json: The manifest is out of date: ", err)
        self.assertIn("— added, — removed, licenses.json changed", err)  # an empty list is shown as an em dash
        self.assertIn("licenses.json", err)
        code, out, err = run("manifest", *cat, "--lang", "es")
        self.assertEqual((code, err), (0, ""))
        self.assertRegex(out, r"^Manifiesto escrito: \d+ archivos, versión \d+\.\d+\.\d+, huella sha256:")
        self.assertEqual(run("manifest", "--check", *cat)[0], 0)

    def test_json_problems_have_codes_and_params(self):
        cat = ["--catalog", str(self.catalog), "--json"]
        (self.catalog / "licenses.json").write_text("{\n}\n", encoding="utf-8")
        es, en = run("manifest", "--check", *cat, "--lang", "es"), run("manifest", "--check", *cat, "--lang", "en")
        self.assertEqual(es, en)
        self.assertEqual(es[0], 1)
        problem = json.loads(es[1])[0]
        self.assertEqual((problem["file"], problem["code"]), ("manifest.json", "manifest.stale"))
        self.assertEqual(problem["params"]["changed"], ["licenses.json"])
        shutil.rmtree(self.catalog / "models")
        (self.catalog / "models").mkdir()
        self.assertEqual(run("manifest", *cat)[0], 0)  # writing then checking: no problems, so "[]"
        self.assertEqual(run("manifest", *cat)[1], "[]\n")

    def test_without_pyproject(self):
        (self.repo / "pyproject.toml").unlink()
        code, out, err = run("manifest", "--catalog", str(self.catalog), "--lang", "en")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("There is no pyproject.toml at", err)


class ExportTest(TempRepo):
    def test_wraps_gmod_export(self):
        dest = self.repo.parent / "out"
        code, out, err = run("export", str(dest), "--catalog", str(self.catalog), "--lang", "es")
        self.assertEqual((code, out, err), (0, "", ""))
        self.assertTrue((dest / "VENDOR.json").is_file())
        self.assertFalse((dest / "gmod").exists())
        dest2 = self.repo.parent / "out2"
        self.assertEqual(run("export", str(dest2), "--with-code", "--catalog", str(self.catalog))[0], 0)
        self.assertTrue((dest2 / "catalog" / "manifest.json").is_file())
        self.assertTrue((dest2 / "gmod" / "cli.py").is_file())
        self.assertTrue((dest2 / "gart").is_dir())
        self.assertEqual((dest2 / "gmod" / "locales" / "es.json").read_bytes(), (ROOT / "gmod" / "locales" / "es.json").read_bytes())

    def test_catalog_option_is_the_one_exported(self):
        bad = self.repo / "mycat"
        shutil.copytree(self.catalog, bad)
        (bad / "licenses.json").write_text("{}", encoding="utf-8")
        dest = self.repo.parent / "outbad"
        code, out, err = run("export", str(dest), "--catalog", str(bad), "--lang", "en")
        self.assertEqual(code, 1)
        self.assertIn("The manifest is out of date", err)
        self.assertFalse(dest.exists())

    def full_dest(self):
        dest = self.repo.parent / "full"
        dest.mkdir()
        (dest / "x").write_text("x")
        return dest

    def export(self, dest, *extra):
        return run(*extra, "export", str(dest), "--catalog", str(self.catalog))

    def test_destination_not_empty_exits_2_in_spanish_and_english(self):
        dest = self.full_dest()
        self.assertEqual(self.export(dest, "--lang", "es"),
                         (2, "", f"El destino {dest} existe y no es un directorio vacío.\n"))
        self.assertEqual(self.export(dest, "--lang", "en"),
                         (2, "", f"The destination {dest} exists and is not an empty directory.\n"))

    def test_json_writes_codes_and_params(self):
        dest = self.full_dest()
        code, out, err = self.export(dest, "--json")
        self.assertEqual((code, err), (2, ""))
        self.assertEqual(json.loads(out),
                         [{"file": "", "pointer": "", "code": "export.dest_not_empty", "params": {"dest": str(dest)}}])
        self.assertEqual(self.export(self.repo.parent / "fine", "--json"), (0, "[]\n", ""))

    def test_catalog_problems_are_translated_and_listed_in_json(self):
        (self.catalog / "licenses.json").write_text("{}", encoding="utf-8")
        dest = self.repo.parent / "out"
        code, out, err = self.export(dest, "--lang", "es")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("El manifiesto está desfasado", err)
        self.assertNotIn("manifest.stale", err)
        code, out, err = self.export(dest, "--json")
        self.assertEqual((code, err), (1, ""))
        self.assertIn("manifest.stale", [p["code"] for p in json.loads(out)])

    def test_missing_pyproject_and_version_in_spanish(self):
        path = self.repo / "pyproject.toml"
        dest = self.repo.parent / "out"
        path.unlink()
        self.assertEqual(self.export(dest, "--lang", "es"),
                         (1, "", f"No hay un pyproject.toml legible en {self.repo}: no se puede exportar.\n"))
        path.write_text("[project]\n", encoding="utf-8")
        text = f"No se encontró la versión del proyecto en {path}.\n"
        self.assertEqual(self.export(dest, "--lang", "es"), (1, "", text))
        self.assertEqual(run("manifest", "--catalog", str(self.catalog), "--lang", "es"), (1, "", text))
        self.assertFalse(dest.exists())

    def test_copy_failed_and_vendor_invalid_in_spanish(self):
        dest = self.repo.parent / "out"
        with mock.patch.object(Path, "write_bytes", side_effect=OSError("disk full")):
            self.assertEqual(self.export(dest, "--lang", "es"),
                             (1, "", f"No se pudo copiar a {dest}: disk full.\n"))
        with mock.patch("gmod.export.validate_document", return_value=[("/version", "schema.pattern", {"pattern": "^x$"})]):
            self.assertEqual(self.export(dest, "--lang", "es"),
                             (1, "", "El VENDOR.json generado no cumple su esquema: /version: El texto no cumple el patrón ^x$.\n"))
        self.assertFalse(dest.exists())


NODATA = Hardware(None, None, (Gpu("Mystery GPU", "AMD", True, None, True),), ("cpu",), "linux")


def fit_of(**kw):
    from gmod.fit import Fit
    return Fit(**{"verdict": "unknown", "variant": VARIANT, "runtime": "ollama", "reason": "fit.no_rule",
                  "params": {"missing": "runtime", "runtime": "ollama"}, **kw})


class H11NoDataTest(unittest.TestCase):
    def test_detect_without_ram_or_vram_has_no_unit_or_none(self):
        for lang, ram, gpu_text in (("es", "RAM: desconocida", "VRAM desconocida"), ("en", "RAM: unknown", "VRAM unknown")):
            with mock.patch("gmod.cli.detect_hardware", return_value=NODATA):
                code, out, err = run("detect", "--lang", lang)
            self.assertEqual((code, err), (0, ""))
            self.assertIn(ram, out.splitlines())
            self.assertIn(gpu_text, out)
            self.assertNotIn("— MiB", out)
            self.assertNotIn("None", out)

    def test_unknown_fit_line_has_no_unit_or_none(self):
        with mock.patch("gmod.cli.fit_runtimes", return_value=[fit_of()]):
            code, out, err = run("fit", VARIANT, "--machine", "steam-deck", "--lang", "en")
        self.assertEqual(code, 1)
        self.assertIn("estimate — · available — ·", out)
        self.assertNotIn("— MiB", out)
        self.assertNotIn("None", out)

    def test_no_rule_text_per_missing_in_both_languages(self):
        cases = (({"missing": "runtime", "runtime": "ollama"}, "Sin regla de memoria para el motor ollama.",
                  "No memory rule for the engine ollama."),
                 ({"missing": "format", "value": "gguf", "runtime": "ollama"},
                  "Sin regla de memoria para ollama con el formato gguf.", "No memory rule for ollama with the format gguf."),
                 ({"missing": "quantization", "value": "q9", "runtime": "ollama"},
                  "Sin regla de memoria para ollama con la cuantización q9.",
                  "No memory rule for ollama with the quantization q9."))
        cases += (({"missing": "runtime"}, "Sin regla de memoria: la variante no tiene motor.",
                   "No memory rule: the variant has no engine."),)
        for params, es, en in cases:
            with mock.patch("gmod.cli.fit_runtimes", return_value=[fit_of(params=params, runtime=params.get("runtime"))]):
                self.assertTrue(run("fit", VARIANT, "--machine", "steam-deck", "--lang", "es")[1].strip().endswith(es))
                self.assertTrue(run("fit", VARIANT, "--machine", "steam-deck", "--lang", "en")[1].strip().endswith(en))
                self.assertEqual(json.loads(run("fit", VARIANT, "--machine", "steam-deck", "--json")[1])[0]["reason"]["params"], params)


class H11RecommendErrorsTest(unittest.TestCase):
    def test_a_foreign_value_error_propagates(self):
        with mock.patch("gmod.cli.recommend", side_effect=ValueError("x")):
            with self.assertRaisesRegex(ValueError, "^x$"):
                run("recommend", "text", "--machine", "steam-deck")
        with mock.patch("gmod.cli.recommend", side_effect=ValueError("other.code", {"a": 1})):
            with self.assertRaisesRegex(ValueError, "other.code"):
                run("recommend", "text", "--machine", "steam-deck")

    def test_a_recommend_code_is_still_reported(self):
        self.assertEqual(run("recommend", "poetry", "--machine", "steam-deck", "--lang", "en")[1:], ("", "Unknown task: poetry.\n"))


class H11JsonErrorsTest(TempRepo):
    def assert_json_failure(self, argv, status, code):
        got_status, out, err = run(*argv, "--json", "--lang", "es")
        self.assertEqual((got_status, err), (status, ""), argv)
        problems = json.loads(out)
        self.assertEqual(problems[0]["code"], code, argv)
        self.assertEqual(set(problems[0]), {"file", "pointer", "code", "params"})

    def test_every_error_is_json_on_stdout_and_stderr_is_empty(self):
        cat = ["--catalog", str(self.catalog)]
        self.assert_json_failure(["list", "--catalog", str(self.repo / "nowhere")], 1, "cli.no_catalog")
        self.assert_json_failure(["fit", "nope:x", "--machine", "steam-deck", *cat], 1, "cli.fit.unknown_variant")
        self.assert_json_failure(["fit", VARIANT, "--machine", "nope", *cat], 1, "recommend.unknown_machine")
        self.assert_json_failure(["recommend", "poetry", "--machine", "steam-deck", *cat], 2, "recommend.unknown_task")
        self.assert_json_failure(["recommend", "text", "--machine", "steam-deck", "--license-use", "x", *cat], 2,
                                 "recommend.unknown_use")
        self.assert_json_failure(["list", "--task", "poetry", *cat], 2, "recommend.unknown_task")
        self.assert_json_failure(["show", "nope", *cat], 1, "cli.show.not_found")
        (self.repo / "pyproject.toml").unlink()
        self.assert_json_failure(["manifest", *cat], 1, "cli.no_pyproject")
        self.assert_json_failure(["page", str(self.repo.parent / "p"), *cat], 1, "cli.no_pyproject")

    def test_page_dest_not_empty_and_invalid_page(self):
        dest = self.repo.parent / "full"
        dest.mkdir()
        (dest / "x").write_text("x")
        self.assert_json_failure(["page", str(dest), "--catalog", str(self.catalog)], 2, "cli.dest_not_empty")
        from gmod import page as page_mod
        real = page_mod.build_page

        def bad(*a, **k):
            doc = real(*a, **k)
            doc["models"][0]["variants"][0]["bytes"] = 0
            return doc
        with mock.patch.object(page_mod, "build_page", bad):
            self.assert_json_failure(["page", str(self.repo.parent / "p"), "--catalog", str(self.catalog)], 1, "page.invalid")

    def test_fit_none_and_recommend_empty_write_only_their_document(self):
        with mock.patch("gmod.cli.detect_hardware", return_value=TINY):
            code, out, err = run("fit", VARIANT, "--json")
            self.assertEqual((code, err), (1, ""))
            self.assertEqual(json.loads(out)[0]["verdict"], "no")
            self.assertEqual(run("recommend", "text", "--json"), (1, "[]\n", ""))


class H11PyprojectTest(TempRepo):
    def test_unreadable_pyproject_exits_1_without_a_traceback(self):
        cat = ["--catalog", str(self.catalog)]
        path = self.repo / "pyproject.toml"
        path.write_bytes(b"\xff\xfe[project]\n")  # not UTF-8
        for argv in (["manifest"], ["page", str(self.repo.parent / "p")]):
            code, out, err = run(*argv, *cat, "--lang", "en")
            self.assertEqual((code, out), (1, ""), argv)
            self.assertTrue(err.startswith(f"Could not read {path}: "), err)
            code, out, err = run(*argv, *cat, "--json")
            self.assertEqual((code, err), (1, ""))
            self.assertEqual(json.loads(out)[0]["code"], "cli.pyproject_unreadable")
        path.write_text('[project]\nversion = "1.0.0"\n', encoding="utf-8")
        with mock.patch.object(Path, "read_text", side_effect=OSError("denied")):
            code, out, err = run("manifest", *cat, "--lang", "es")
        self.assertEqual((code, out, err), (1, "", f"No se pudo leer {path}: denied.\n"))


class H11PublishTest(TempRepo):
    def publish(self, *extra):
        return run("manifest", "--publish", "--catalog", str(self.catalog), *extra)

    def published(self):
        return (self.catalog / "published.json").read_text(encoding="utf-8")

    def digest(self):
        return json.loads((self.catalog / "manifest.json").read_text(encoding="utf-8"))["digest"]

    def test_records_the_version_with_its_digest_and_is_idempotent(self):
        from gmod.export import project_version
        version = project_version(self.repo / "pyproject.toml")
        code, out, err = self.publish("--lang", "es")
        self.assertEqual((code, err), (0, ""))
        self.assertRegex(out, rf"^Versión {version} publicada con la huella sha256:")
        self.assertEqual(self.published(), json.dumps({"kind": "gmod.published/0", "versions": {version: self.digest()}},
                                                      indent=2, sort_keys=True) + "\n")
        before = self.published()
        self.assertEqual(self.publish()[0], 0)
        self.assertEqual(self.published(), before)

    def test_creates_the_file_if_missing(self):
        (self.catalog / "published.json").unlink()
        self.assertEqual(self.publish()[0], 0)
        self.assertEqual(json.loads(self.published())["kind"], "gmod.published/0")

    def test_another_digest_fails_and_writes_nothing(self):
        from gmod.export import project_version
        version = project_version(self.repo / "pyproject.toml")
        old = "sha256:" + "1" * 64
        (self.catalog / "published.json").write_text(json.dumps({"kind": "gmod.published/0", "versions": {version: old}}, indent=2) + "\n", encoding="utf-8")
        (self.catalog / "licenses.json").write_text((self.catalog / "licenses.json").read_text(encoding="utf-8") + "\n", encoding="utf-8")
        manifest, published = (self.catalog / "manifest.json").read_text(encoding="utf-8"), self.published()
        code, out, err = self.publish("--lang", "en")
        self.assertEqual((code, out), (1, ""))
        self.assertIn(f"The already published version {version} has changed its digest.", err)
        self.assertEqual((self.catalog / "manifest.json").read_text(encoding="utf-8"), manifest)
        self.assertEqual(self.published(), published)
        self.assertEqual(json.loads(self.publish("--json")[1])[0]["code"], "manifest.published_changed")

    def test_publish_with_check_is_a_usage_error(self):
        code, out, err = run("manifest", "--publish", "--check", "--catalog", str(self.catalog), "--lang", "en")
        self.assertEqual((code, out, err), (2, "", "Incorrect usage: --publish and --check cannot be used together\n"))
        self.assertEqual(self.published(), '{"kind": "gmod.published/0", "versions": {}}\n')

    def test_help_mentions_publish_in_both_languages(self):
        self.assertIn("published.json", run("manifest", "--help", "--lang", "es")[1])
        self.assertIn("--publish", run("manifest", "--help", "--lang", "en")[1])


class H11ReviewFixesTest(TempRepo):
    def test_publish_with_a_symlink_writes_no_published_json(self):
        (self.catalog / "published.json").unlink()
        (self.catalog / "link.json").symlink_to(self.catalog / "licenses.json")
        code, out, err = run("manifest", "--publish", "--catalog", str(self.catalog), "--json")
        self.assertEqual((code, err), (1, ""))
        self.assertIn("manifest.symlink", [p["code"] for p in json.loads(out)])
        self.assertFalse((self.catalog / "published.json").exists())

    def test_page_dest_symlink_is_rejected(self):
        real = self.repo.parent / "real"
        real.mkdir()
        link = self.repo.parent / "link"
        link.symlink_to(real)
        code, out, err = run("page", str(link), "--catalog", str(self.catalog), "--json")
        self.assertEqual((code, err), (2, ""))
        self.assertEqual(json.loads(out)[0]["code"], "cli.dest_not_empty")

    def test_page_oserror_is_a_coded_failure(self):
        from gmod import page as page_mod
        with mock.patch.object(page_mod, "write_page", side_effect=OSError("disk full")):
            code, out, err = run("page", str(self.repo.parent / "p"), "--catalog", str(self.catalog), "--json")
        self.assertEqual((code, err), (1, ""))
        problem = json.loads(out)[0]
        self.assertEqual((problem["code"], problem["params"]["reason"]), ("cli.page.write_failed", "disk full"))

    def test_write_page_into_current_directory_and_keeps_the_mode(self):
        import os
        from gmod import page as page_mod
        doc = self.page_doc()
        empty = self.repo.parent / "cwd"
        empty.mkdir()
        old = os.getcwd()
        os.chdir(empty)
        try:
            page_mod.write_page(Path("."), doc)
        finally:
            os.chdir(old)
        self.assertTrue((empty / "index.html").is_file())
        dest = self.repo.parent / "again"
        dest.mkdir()
        os.chmod(dest, 0o2775)
        page_mod.write_page(dest, doc)
        self.assertEqual(dest.stat().st_mode & 0o7777, 0o2775)

    def test_move_failure_leaves_the_empty_destination(self):
        import os
        from gmod import page as page_mod
        dest = self.repo.parent / "again"
        dest.mkdir()
        real = os.rename
        calls = []

        def flaky(a, b):
            calls.append(b)
            if len(calls) == 2:
                raise OSError("busy")
            return real(a, b)
        with mock.patch("gmod.page.os.rename", flaky):
            with self.assertRaisesRegex(OSError, "busy"):
                page_mod.write_page(dest, self.page_doc())
        self.assertEqual(list(dest.iterdir()), [])

    def test_page_invalid_with_unserializable_param_is_json(self):
        from gmod import page as page_mod
        err = ValueError("page.invalid", {"errors": [("/x", "schema.pattern", {"pattern": object()})]})
        with mock.patch.object(page_mod, "write_page", side_effect=err):
            code, out, e = run("page", str(self.repo.parent / "p"), "--catalog", str(self.catalog), "--json")
        self.assertEqual((code, e), (1, ""))
        self.assertEqual(json.loads(out)[0]["code"], "page.invalid")

    def test_publish_with_an_invalid_catalog_writes_nothing(self):
        (self.catalog / "published.json").unlink()
        (self.catalog / "licenses.json").write_text("{}", encoding="utf-8")
        code, out, err = run("manifest", "--publish", "--catalog", str(self.catalog), "--json")
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(json.loads(out))
        self.assertFalse((self.catalog / "published.json").exists())

    def page_doc(self):
        from gmod import page as page_mod
        from gmod.catalog import load_catalog
        manifest = json.loads((self.catalog / "manifest.json").read_text(encoding="utf-8"))
        return page_mod.build_page(load_catalog(self.catalog), manifest)


class H20UsageJsonTest(unittest.TestCase):
    def assert_usage(self, argv, code, **params):
        status, out, err = run(*argv)
        self.assertEqual((status, err), (2, ""), argv)
        self.assertEqual(json.loads(out), [{"file": "", "pointer": "", "code": code, "params": params}], argv)

    def assert_argparse(self, argv, fragment):
        status, out, err = run(*argv)
        self.assertEqual((status, err), (2, ""), argv)
        [problem] = json.loads(out)
        self.assertEqual((problem["file"], problem["pointer"], problem["code"]), ("", "", "cli.usage_error"), argv)
        self.assertEqual(list(problem["params"]), ["error"], argv)
        self.assertIn(fragment, problem["params"]["error"], argv)

    def test_argparse_errors_are_json(self):
        self.assert_argparse(["--json", "bogus"], "bogus")
        self.assert_argparse(["bogus", "--json"], "bogus")
        self.assert_argparse(["--json", "fit"], "variant")
        self.assert_argparse(["fit", "--json"], "variant")
        self.assert_argparse(["list", "planets", "--json"], "planets")
        self.assert_argparse(["list", "--nope", "--json"], "--nope")
        self.assert_argparse(["list", "--json", "--catalog"], "--catalog")
        self.assert_argparse(["--json", "--lang"], "--lang")
        self.assert_argparse(["--js", "bogus"], "bogus")
        self.assert_argparse(["--json=1", "list"], "--json")
        self.assert_argparse(["--lang", "es", "--json", "bogus"], "bogus")
        self.assertEqual(run("--json", "--lang", "es", "bogus"), run("--json", "--lang", "en", "bogus"))

    def test_our_usage_errors_have_their_own_codes(self):
        self.assert_usage(["--json"], "cli.missing_command")
        self.assert_usage(["manifest", "--publish", "--check", "--json", "--lang", "es"], "cli.manifest.publish_check")

    def test_without_json_stays_text(self):
        for argv in (["bogus"], ["list", "--", "--json"]):
            status, out, err = run("--lang", "en", *argv)
            self.assertEqual((status, out), (2, ""), argv)
            self.assertTrue(err.startswith("Incorrect usage: "), err)


class H20UnknownLangTest(unittest.TestCase):
    def test_answers_in_the_default_language(self):
        with mock.patch.dict("os.environ", {"LANG": "es_ES.UTF-8"}, clear=True):
            self.assertEqual(run("--lang", "fr", "list"), (2, "", "Idioma no admitido: fr (disponibles: en, es).\n"))
            code, out, err = run("--lang", "fr", "list", "--json")
        self.assertEqual((code, err), (2, ""))
        self.assertEqual([(p["code"], p["params"]) for p in json.loads(out)],
                         [("cli.unknown_lang", {"lang": "fr", "available": ["en", "es"]})])


class H20UnreadableTest(TempRepo):
    def assert_unreadable(self, argv, target, code, params):
        with mock.patch(target, side_effect=OSError("denied")):
            status, out, err = run(*argv, "--json")
            self.assertEqual((status, err), (1, ""), target)
            self.assertEqual(json.loads(out), [{"file": "", "pointer": "", "code": code, "params": params}], target)
            for lang, text in (("es", "No se pudo leer el catálogo de "), ("en", "Could not read the catalog at ")):
                status, out, err = run(*argv, "--lang", lang)
                self.assertEqual((status, out), (1, ""), target)
                self.assertEqual(err, f"{text}{params['path']}: denied.\n")

    def test_page_and_the_other_catalog_reads(self):
        dest, cat = str(self.repo.parent / "p"), ["--catalog", str(self.catalog)]
        params = {"path": str(self.catalog), "reason": "denied"}
        for argv, target in ((["page", dest], "gmod.cli.validate_catalog"), (["page", dest], "gmod.cli.check_published"),
                             (["list"], "gmod.cli.load_catalog"), (["manifest", "--check"], "gmod.cli.check_published")):
            self.assert_unreadable([*argv, *cat], target, "cli.catalog_unreadable", params)
        self.assertFalse(Path(dest).exists())

    def test_page_unreadable_destination(self):
        dest = self.repo.parent / "locked"
        dest.mkdir()
        real = Path.iterdir

        def iterdir(path):
            if path == dest:
                raise OSError("denied")
            return real(path)
        argv = ["page", str(dest), "--catalog", str(self.catalog)]
        with mock.patch.object(Path, "iterdir", iterdir):
            status, out, err = run(*argv, "--json")
            self.assertEqual((status, err), (1, ""))
            self.assertEqual(json.loads(out), [{"file": "", "pointer": "", "code": "cli.dest_unreadable",
                                                "params": {"dest": str(dest), "reason": "denied"}}])
            self.assertEqual(run(*argv, "--lang", "es"), (1, "", f"No se pudo leer el destino {dest}: denied.\n"))
            self.assertEqual(run(*argv, "--lang", "en"), (1, "", f"Could not read the destination {dest}: denied.\n"))


def run_strict(*argv):
    """`run` with a stdout that cannot write lone surrogates, as a UTF-8 terminal."""
    raw, err = io.BytesIO(), io.StringIO()
    out = io.TextIOWrapper(raw, encoding="utf-8", errors="strict", newline="\n")
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    out.flush()
    return code, raw.getvalue().decode("utf-8"), err.getvalue()


class H21WriteFailureTest(TempRepo):
    def assert_failure(self, argv, code, params):
        status, out, err = run(*argv, "--catalog", str(self.catalog), "--json")
        self.assertEqual((status, err), (1, ""), argv)
        self.assertEqual(json.loads(out), [{"file": "", "pointer": "", "code": code, "params": params}], argv)

    def test_read_only_or_unreadable_catalog_is_a_write_failure(self):
        params = {"path": str(self.catalog), "reason": "denied"}
        for argv, target in ((["manifest"], "gmod.cli.write_manifest"),
                             (["manifest", "--publish"], "gmod.cli.publish_version"),
                             (["manifest", "--publish"], "gmod.cli.write_manifest")):
            with mock.patch(target, side_effect=PermissionError("denied")):
                self.assert_failure(argv, "cli.manifest.write_failed", params)
                for lang, text in (("es", "No se pudo escribir en el catálogo de "),
                                   ("en", "Could not write to the catalog at ")):
                    got = run(*argv, "--catalog", str(self.catalog), "--lang", lang)
                    self.assertEqual(got, (1, "", f"{text}{self.catalog}: denied.\n"), target)

    def deny(self, method, target):
        real = getattr(Path, method)

        def ask(path, *args, **kwargs):
            if path == target:
                raise PermissionError("denied")
            return real(path, *args, **kwargs)
        return mock.patch.object(Path, method, ask)

    def test_catalog_directory_that_cannot_be_asked(self):
        params = {"path": str(self.catalog), "reason": "denied"}
        with self.deny("is_dir", self.catalog):
            for argv, code in ((["manifest"], "cli.manifest.write_failed"),
                               (["manifest", "--publish"], "cli.manifest.write_failed"),
                               (["manifest", "--check"], "cli.catalog_unreadable"),
                               (["page", str(self.repo.parent / "p")], "cli.catalog_unreadable"),
                               (["list"], "cli.catalog_unreadable")):
                self.assert_failure(argv, code, params)

    def test_pyproject_that_cannot_be_asked(self):
        path = self.repo / "pyproject.toml"
        with self.deny("is_file", path):
            for argv in (["manifest"], ["manifest", "--check"], ["page", str(self.repo.parent / "p")]):
                self.assert_failure(argv, "cli.pyproject_unreadable", {"path": str(path), "reason": "denied"})

    def test_default_catalog_that_cannot_be_asked(self):
        with self.deny("is_dir", CATALOG):
            self.assertEqual(default_catalog(), CATALOG)
            status, out, err = run("list", "--json")
        self.assertEqual((status, err), (1, ""))
        self.assertEqual([(p["code"], p["params"]) for p in json.loads(out)],
                         [("cli.catalog_unreadable", {"path": str(CATALOG), "reason": "denied"})])


@unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "needs POSIX permissions, as a user that is not root")
class H22PermissionTest(TempRepo):
    def lock(self, path, mode=0o000):
        before = path.stat().st_mode
        path.chmod(mode)
        self.addCleanup(path.chmod, before)

    def problems(self, *argv):
        status, out, err = run(*argv, "--catalog", str(self.catalog), "--json")
        self.assertEqual((status, err), (1, ""), argv)
        return json.loads(out)

    def unchanged(self):
        return {name: (self.catalog / name).read_bytes() for name in ("manifest.json", "published.json")}

    def test_unreadable_covered_directory_is_never_fingerprinted_without_its_files(self):
        before = self.unchanged()
        for sub in ("models", "machines"):
            for mode in (0o000, 0o400, 0o100):
                with self.subTest(sub=sub, mode=oct(mode)):
                    path = self.catalog / sub
                    old = path.stat().st_mode
                    path.chmod(mode)
                    try:
                        for argv, code in ((["manifest", "--publish"], "cli.manifest.write_failed"),
                                           (["manifest"], "cli.manifest.write_failed"),
                                           (["manifest", "--check"], "cli.catalog_unreadable"),
                                           (["page", str(self.repo.parent / "p")], "cli.catalog_unreadable")):
                            got = self.problems(*argv)
                            self.assertEqual([(p["code"], p["params"]["path"]) for p in got], [(code, str(self.catalog))], argv)
                            self.assertIn("Permission denied", got[0]["params"]["reason"])
                        self.assertEqual(self.unchanged(), before)
                        for call in (build_manifest, write_manifest, publish_version, check_published):
                            with self.assertRaises(PermissionError, msg=call.__name__):
                                call(self.catalog, "9.9.9")
                    finally:
                        path.chmod(old)

    def test_validate_catalog_reports_the_unreadable_directory_alone(self):
        for sub in ("models", "machines"):
            with self.subTest(sub=sub):
                old = (self.catalog / sub).stat().st_mode
                (self.catalog / sub).chmod(0o000)
                try:
                    found = validate_catalog(self.catalog)
                finally:
                    (self.catalog / sub).chmod(old)
                self.assertEqual([(p.file, p.code, list(p.params)) for p in found], [(sub, "catalog.read", ["reason"])])

    def test_models_that_is_not_a_directory_is_never_an_empty_catalog(self):
        for sub in ("models", "machines"):
            with self.subTest(sub=sub):
                directory = self.catalog / sub
                directory.rename(self.catalog / "aside")
                directory.write_text("")
                try:
                    found = validate_catalog(self.catalog)
                    before = self.unchanged()
                    published = self.problems("manifest", "--publish")
                    after = self.unchanged()
                    with self.assertRaises(NotADirectoryError):
                        build_manifest(self.catalog, "9.9.9")
                finally:
                    directory.unlink()
                    (self.catalog / "aside").rename(directory)
                self.assertIn((sub, "catalog.read"), [(p.file, p.code) for p in found])
                self.assertIn("catalog.read", [p["code"] for p in published])
                self.assertEqual(after, before)

    def test_publish_on_a_read_only_catalog(self):
        before = self.unchanged()
        self.lock(self.catalog, 0o555)
        got = self.problems("manifest", "--publish")
        self.assertEqual([(p["code"], p["params"]["path"]) for p in got], [("cli.manifest.write_failed", str(self.catalog))])
        self.assertIn("Permission denied", got[0]["params"]["reason"])
        self.assertEqual(self.unchanged(), before)

    def assert_unreadable(self):
        got = self.problems("list")
        self.assertEqual([(p["code"], p["params"]["path"]) for p in got], [("cli.catalog_unreadable", str(self.catalog))])
        self.assertIn("Permission denied", got[0]["params"]["reason"])

    def test_list_with_an_unreadable_catalog_root(self):
        self.lock(self.catalog)
        self.assert_unreadable()

    def test_list_with_a_catalog_that_cannot_be_reached(self):
        self.lock(self.repo)
        self.assert_unreadable()


class H21LangTest(unittest.TestCase):
    def test_unsupported_lang_leaves_usage_errors_and_help_in_the_default_language(self):
        with mock.patch.dict("os.environ", {"LANG": "es_ES.UTF-8"}, clear=True):
            for lang in ("fr", "en_US"):
                status, out, err = run("--lang", lang, "bogus")
                self.assertEqual((status, out), (2, ""), lang)
                self.assertTrue(err.startswith("Uso incorrecto: "), err)
                self.assertEqual(run("--lang", lang, "--json"),
                                 run("--lang", "es", "--json"), lang)
                self.assertEqual(run("--lang", lang, "--help"), run("--lang", "es", "--help"), lang)
                self.assertEqual(run("list", "--help", "--lang", lang), run("list", "--help", "--lang", "es"), lang)
            status, out, err = run("--lang", "fr")
        self.assertEqual((status, out, err), (2, "", "Uso incorrecto: falta la orden\n"))


class H21SurrogateTest(TempRepo):
    BAD = "\udcff"  # how Python receives the byte 0xff in an argument

    def test_usage_error_json_with_an_argument_that_is_not_utf8(self):
        status, out, err = run_strict("list", "models", self.BAD, "--json")
        self.assertEqual((status, err), (2, ""))
        [problem] = json.loads(out)
        self.assertEqual(problem["code"], "cli.usage_error")
        self.assertIn(self.BAD, problem["params"]["error"])

    def test_problem_json_and_text_output_with_it(self):
        status, out, err = run_strict("show", self.BAD, "--json", "--catalog", str(self.catalog))
        self.assertEqual((status, err), (1, ""))
        self.assertEqual([(p["code"], p["params"]) for p in json.loads(out)], [("cli.show.not_found", {"id": self.BAD})])
        dest = str(self.repo.parent / self.BAD)
        with mock.patch("gmod.cli.page_mod.write_page"):
            status, out, err = run_strict("page", dest, "--catalog", str(self.catalog), "--lang", "en")
        self.assertEqual((status, err), (0, ""))
        self.assertIn("\\udcff", out)


class UsageTest(unittest.TestCase):
    def test_no_command_and_bad_options_exit_2_with_our_text(self):
        self.assertEqual(run("--lang", "es"), (2, "", "Uso incorrecto: falta la orden\n"))
        code, out, err = run("--lang", "en", "bogus")
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("Incorrect usage: "), err)
        self.assertIn("invalid choice: 'bogus'", err)
        code, _, err = run("fit", "--lang", "es")
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("Uso incorrecto: "), err)
        with mock.patch.dict("os.environ", {"GALIVELOP_LANG": "en"}, clear=True):
            code, _, err = run("--lang", "fr", "list")
        self.assertEqual(code, 2)
        self.assertEqual(err, "Unsupported language: fr (available: en, es).\n")
        self.assertNotIn("invalid choice", err)
        self.assertEqual(run("--lang", "fr", "list", "--json"), (2, json.dumps([{"file": "", "pointer": "", "code": "cli.unknown_lang", "params": {"available": ["en", "es"], "lang": "fr"}}], indent=2, sort_keys=True) + "\n", ""))

    def test_help_is_translated_and_exits_0(self):
        code, out, err = run("--help", "--lang", "es")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Atlas de modelos", out)
        self.assertIn("Lee el hardware de este equipo.", out)
        code, out, _ = run("fit", "--help", "--lang", "en")
        self.assertEqual(code, 0)
        self.assertIn("Id of a catalog machine", out)
        self.assertIn("show this help", out)

    def test_language_from_the_environment(self):
        with mock.patch.dict("os.environ", {"GALIVELOP_LANG": "es"}, clear=True):
            self.assertIn("cabe", run("fit", VARIANT, "--machine", "steam-deck")[1])
        with mock.patch.dict("os.environ", {"GALIVELOP_LANG": "es"}, clear=True):
            self.assertIn("fits", run("fit", VARIANT, "--machine", "steam-deck", "--lang=en")[1])

    def test_python_dash_m_gmod(self):
        res = subprocess.run([sys.executable, "-m", "gmod", "--help", "--lang", "en"], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Model Atlas", res.stdout)
        res = subprocess.run([sys.executable, "-m", "gmod", "show", "nope", "--lang", "en"], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 1)
        self.assertIn("There is no model, variant, machine or license with the id nope.", res.stderr)

    def test_entry_point_is_declared(self):
        self.assertIn('gmod = "gmod.cli:main"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"))


class H23InventoryTest(Tree):
    """Criteria 7 and 8. The catalog is the synthetic one of test_inventory; the environment only names temporary
    folders, so the real home folder is never read."""
    WANT = "flux:gguf-q8_0"

    def setUp(self):
        super().setUp()
        self.store = self.full()
        for patch in (mock.patch("gmod.cli.load_catalog", return_value=_catalog()),
                      mock.patch.dict("os.environ", {"HOME": str(self.home), "USERPROFILE": str(self.home),
                                                     "MODELS": self.store}, clear=True)):
            patch.start()
            self.addCleanup(patch.stop)

    def cli(self, *argv, lang="en"):
        return run("inventory", "--machine", "small", "--catalog", str(CATALOG), "--lang", lang, *argv)

    def doc(self, *argv):
        status, out, err = self.cli(*argv, "--json")
        self.assertEqual(err, "")
        doc = json.loads(out)
        schema = json.loads((SCHEMAS_DIR / "gmod.inventory.0.json").read_text(encoding="utf-8"))
        check_schema(schema)
        self.assertEqual(validate(doc, schema), [], doc)
        return status, doc

    def assert_usage(self, argv, code, params, text):
        status, out, err = self.cli(*argv, "--json")
        self.assertEqual((status, err), (2, ""), argv)
        self.assertEqual(json.loads(out), [{"file": "", "pointer": "", "code": code, "params": params}], argv)
        self.assertEqual(self.cli(*argv), (2, "", text), argv)

    def test_exit_0_without_want_or_with_it_complete(self):
        for argv in ((), ("--want", self.WANT), ("--verify", "--want", self.WANT)):
            status, doc = self.doc(*argv)
            self.assertEqual(status, 0, argv)
            self.assertEqual(doc["schema"], "gmod.inventory/0")
            self.assertEqual(self.cli(*argv)[::2], (0, ""), argv)

    def test_exit_1_because_a_wanted_variant_is_not_complete(self):
        argv = ("--want", self.WANT, "olm:gguf-q4_0", "--want", "z:gguf-q6_k")
        status, doc = self.doc(*argv)
        self.assertEqual(status, 1)
        self.assertEqual([(w["id"], w["state"]) for w in doc["want"]],
                         [(self.WANT, "complete"), ("olm:gguf-q4_0", "missing"), ("z:gguf-q6_k", "partial")])
        for lang, text in (("en", "Wanted variants that are missing or not complete: "),
                           ("es", "Variantes pedidas que faltan o no están completas: ")):
            status, _, err = self.cli(*argv, lang=lang)
            self.assertEqual((status, err), (1, text + "olm:gguf-q4_0, z:gguf-q6_k.\n"))

    def test_exit_2_usage_errors_say_why(self):
        self.assert_usage(["--want", "nope"], "cli.fit.unknown_variant", {"id": "nope"},
                          "The catalog has no variant nope.\n")
        self.assert_usage(["--store", "nope=/x"], "inventory.unknown_store", {"store": "nope"}, "Unknown store: nope.\n")
        self.assert_usage(["--store", "app="], "inventory.empty_store", {"store": "app"},
                          "The folder of the store app is empty.\n")
        self.assert_usage(["--store", "app"], "cli.inventory.bad_store", {"value": "app"},
                          "Incorrect usage: --store takes ID=DIR, not app.\n")
        status, out, _ = self.cli("--machine", "nope", "--json")
        self.assertEqual((status, [(p["code"], p["params"]) for p in json.loads(out)]),
                         (2, [("recommend.unknown_machine", {"machine": "nope"})]))

    def test_exit_2_because_of_the_catalog(self):
        gone = str(self.tmp / "no-catalog")
        status, out, err = run("inventory", "--catalog", gone, "--json")
        self.assertEqual((status, err), (2, ""))
        self.assertEqual([(p["code"], p["params"]) for p in json.loads(out)], [("cli.no_catalog", {"path": gone})])

    def test_a_missing_store_folder_is_a_problem_and_keeps_exit_0(self):
        gone = str(self.tmp / "gone")
        status, doc = self.doc("--store", f"app={gone}")
        self.assertEqual(status, 0)
        self.assertEqual([(p["code"], p["path"]) for p in doc["problems"]], [("inventory.store_missing", gone)])
        status, out, _ = self.cli("--store", f"app={gone}", lang="es")
        self.assertEqual(status, 0)
        self.assertIn(f"La carpeta indicada no existe o no es una carpeta: {gone}.", out)

    def test_tables_in_both_languages_without_a_total_of_unknown_files(self):
        self.write("store/copy/flux.gguf", DIFFUSION)
        self.write("store/a.part", b"x" * (3 * 1024 * 1024))
        self.write("store/b.part", b"x" * (4 * 1024 * 1024))
        for lang, titles in (("en", ("Variants found", "Fit", "Duplicate files", "Unknown (not in the catalog)", "Disks")),
                             ("es", ("Variantes encontradas", "Encaje", "Archivos repetidos",
                                     "Desconocidos (fuera del catálogo)", "Discos"))):
            status, out, err = self.cli(lang=lang)
            self.assertEqual((status, err), (0, ""))
            for title in titles:
                self.assertIn(f"\n{title}\n", out)
            self.assertIn("3 MiB", out)
            self.assertNotIn("7 MiB", out)
            self.assertNotIn("cli.", out)

    def test_read_error_has_no_traceback(self):
        with mock.patch("gmod.cli.inventory", side_effect=PermissionError(13, "denied", "/x")):
            status, out, err = self.cli("--json")
            self.assertEqual((status, err), (1, ""))
            self.assertEqual([(p["code"], p["params"]["path"]) for p in json.loads(out)], [("inventory.unreadable", "/x")])
            self.assertEqual(self.cli()[::2], (1, "Could not read /x: [Errno 13] denied: '/x'.\n"))

    def test_path_that_is_not_utf8(self):
        self.write("store/\udcff.bin", b"x")
        for argv in (("--json",), ()):
            status, out, err = run_strict("inventory", "--machine", "small", "--catalog", str(CATALOG), *argv)
            self.assertEqual((status, err), (0, ""))
            self.assertIn("\\udcff.bin", out)


if __name__ == "__main__":
    unittest.main()
