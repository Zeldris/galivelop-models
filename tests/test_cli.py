"""H8 step 2: the `gmod` command in es and en, `fit_runtimes`, and the exit codes with their messages."""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import gmod
from gmod import fit_runtimes
from gmod.cli import DEFAULT_CATALOG, main
from gmod.hardware import Cpu, Gpu, Hardware
from tests.test_fit import gpu, machine, rule, rules_doc, variant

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
        self.assertEqual(json.loads(es[1]), HW.to_dict())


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
    def test_default_catalog_is_next_to_the_package(self):
        self.assertEqual(DEFAULT_CATALOG, CATALOG)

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
        self.assertEqual(run("list", "--catalog", missing, "--lang", "en"), (1, "", f"There is no catalog at {missing}.\n"))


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
        with mock.patch("gmod.export.validate_document", return_value=[("/version", "schema.pattern", {})]):
            self.assertEqual(self.export(dest, "--lang", "es"),
                             (1, "", 'El VENDOR.json generado no cumple su esquema: [["/version", "schema.pattern", {}]].\n'))
        self.assertFalse(dest.exists())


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
        code, _, err = run("--lang", "fr", "list")
        self.assertEqual(code, 2)
        self.assertIn("invalid choice: 'fr'", err)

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


if __name__ == "__main__":
    unittest.main()
