"""H1: the gmod.model/0 and gmod.machine/0 schemas, their examples and the catalog (docs/ddd.md invariants 1, 2, 3, 10)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gart.canon import CanonError
from gart.schema import check_schema
from gmod import i18n
from gmod.catalog import (SCHEMA_FILES, SCHEMAS_DIR, load_schema, validate_catalog, validate_document,
                          validate_file)

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "schemas"

# fixture -> the single expected (pointer, code); the test asserts exactly these problems and no others.
INVALID = {
    # invariant 1: origin, license, size, and per-origin fields
    "model-no-license": [("/variants/0", "required")],
    "model-no-bytes": [("/variants/0", "required")],
    "model-no-source": [("/variants/0", "required")],
    "model-file-no-sha256": [("/variants/0/files/0", "required")],
    "model-file-no-role": [("/variants/0/files/1", "required")],
    "model-hf-file-without-hf": [("/variants/0/files/0", "required")],
    "model-url-file-with-hf": [("/variants/0/files/0/hf", "additionalProperties"), ("/variants/0/files/1/hf", "additionalProperties")],
    "model-hf-no-files": [("/variants/0/files", "minItems")],
    "model-hf-bytes-sum": [("/variants/0/bytes", "catalog.bytes_sum")],
    "model-ollama-no-digest": [("/variants/0/source", "required")],
    "model-ollama-no-tag": [("/variants/0/source", "required")],
    # invariant 2: hf revision is a 40-hex commit
    "model-hf-revision-branch": [("/variants/0/files/0/hf/revision", "pattern")],
    "model-hf-revision-short": [("/variants/0/files/0/hf/revision", "pattern")],
    # invariant 3: tasks from the closed list, runtime with minimum version
    "model-tasks-empty": [("/tasks", "minItems")],
    "model-task-unknown": [("/tasks/0", "enum")],
    "model-no-runtimes": [("/variants/0/runtimes", "minItems")],
    "model-runtime-no-version": [("/variants/0/runtimes/0", "required")],
    # invariant 10: integer bytes and MiB, no GB fields
    "model-bytes-float": [("/variants/0/bytes", "type")],
    "model-extra-gb-field": [("/variants/0/sizeGB", "additionalProperties")],
    "machine-vram-float": [("/gpus/0/vramMiB", "type")],
    "machine-ram-in-gb": [("", "required"), ("/ramGB", "additionalProperties")],
    "machine-api-unknown": [("/computeApis/2", "enum")],
    # H3: memory rules and sharedMemory
    "memory-rules-no-field": [("/rules/0", "required")],
    "memory-rules-factor-low": [("/rules/0/weightsFactorPermille", "minimum")],
    "memory-rules-float": [("/rules/0/overheadMiB", "type")],
    "machine-no-shared-memory": [("/gpus/0", "required")],
    "model-wrong-kind": [("/kind", "catalog.kind")],
}


class SchemaTest(unittest.TestCase):
    def test_schemas_are_valid_for_gart(self):
        for kind, name in SCHEMA_FILES.items():
            with self.subTest(kind=kind):
                schema = json.loads((SCHEMAS_DIR / name).read_text(encoding="utf-8"))
                check_schema(schema)
                self.assertEqual(schema["title"], kind)


class ExamplesTest(unittest.TestCase):
    def test_valid_examples(self):
        paths = sorted((FIXTURES / "valid").glob("*.json"))
        self.assertGreaterEqual(len(paths), 4)
        for path in paths:
            with self.subTest(example=path.name):
                self.assertEqual(validate_file(path), [])

    def test_every_invalid_example_is_listed_and_exists(self):
        on_disk = sorted(p.stem for p in (FIXTURES / "invalid").glob("*.json") if not p.stem.startswith("model-lora-"))
        self.assertEqual(on_disk, sorted(INVALID))

    def test_invalid_examples_fail_with_their_code_and_path(self):
        for name, expected in INVALID.items():
            with self.subTest(example=name):
                got = sorted((p.pointer, p.code) for p in validate_file(FIXTURES / "invalid" / f"{name}.json"))
                self.assertEqual(got, sorted(expected))

    def test_reused_gart_codes_carry_gart_params(self):
        # a consumer with one template per code must get the same params gart gives
        def one(name):
            (problem,) = validate_file(FIXTURES / "invalid" / f"{name}.json")
            return problem.params
        self.assertEqual(one("model-ollama-no-digest"), {"name": "digest"})
        self.assertEqual(one("model-hf-no-files"), {"limit": 1})
        self.assertEqual(one("model-hf-file-without-hf"), {"name": "hf"})

    def test_nullable_vram_is_valid(self):
        # the steam-deck gap of docs/records/pending.md: vramMiB null stays legal
        doc = json.loads((FIXTURES / "valid" / "machine-steam-deck.json").read_text(encoding="utf-8"))
        self.assertIsNone(doc["gpus"][0]["vramMiB"])
        self.assertEqual(validate_file(FIXTURES / "valid" / "machine-steam-deck.json"), [])


class CatalogCase(unittest.TestCase):
    """A small valid catalog in a temporary directory."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for sub in ("models", "machines"):
            (self.tmp / sub).mkdir()
        shutil.copy(ROOT / "catalog" / "licenses.json", self.tmp / "licenses.json")
        shutil.copy(ROOT / "catalog" / "memory-rules.json", self.tmp / "memory-rules.json")
        shutil.copy(ROOT / "catalog" / "stores.json", self.tmp / "stores.json")
        shutil.copy(ROOT / "catalog" / "machines" / "steam-deck.json", self.tmp / "machines")
        shutil.copy(FIXTURES / "valid" / "model-ollama.json", self.tmp / "models" / "llama3.1-8b-instruct.json")
        shutil.copy(FIXTURES / "valid" / "model-lora.json", self.tmp / "models" / "llama3.1-8b-lora.json")

    def edit(self, rel, change):
        path = self.tmp / rel
        doc = json.loads(path.read_text(encoding="utf-8"))
        change(doc)
        path.write_text(json.dumps(doc), encoding="utf-8")
        return doc

    def problems(self):
        return [(p.file, p.pointer, p.code, p.params) for p in validate_catalog(self.tmp)]


class CatalogTest(CatalogCase):
    def test_lora_base_cannot_be_itself(self):
        path = self.tmp / "models" / "llama3.1-8b-lora.json"
        shutil.copy(FIXTURES / "invalid" / "model-lora-base-self.json", path)
        got = [(p.file, p.pointer, p.code) for p in validate_catalog(self.tmp)]
        self.assertEqual(got, [("models/llama3.1-8b-lora.json", "/base", "catalog.base_self")])

    def test_lora_base_cannot_be_a_lora(self):
        shutil.copy(FIXTURES / "invalid" / "model-lora-on-lora.json", self.tmp / "models" / "llama3.1-8b-lora2.json")
        got = [(p.file, p.pointer, p.code) for p in validate_catalog(self.tmp)]
        self.assertEqual(got, [("models/llama3.1-8b-lora2.json", "/base", "catalog.base_chain")])

    def test_lora_cycle_is_rejected(self):
        for n, other in (("a", "b"), ("b", "a")):
            doc = json.loads((FIXTURES / "valid" / "model-lora.json").read_text(encoding="utf-8"))
            doc["id"], doc["base"] = f"lora-{n}", f"lora-{other}"
            doc["variants"][0]["id"] = f"lora-{n}:gguf-q4_k_m"
            (self.tmp / "models" / f"lora-{n}.json").write_text(json.dumps(doc), encoding="utf-8")
        codes = sorted((p.file, p.code) for p in validate_catalog(self.tmp) if p.file.startswith("models/lora-"))
        self.assertEqual(codes, [("models/lora-a.json", "catalog.base_chain"), ("models/lora-b.json", "catalog.base_chain")])

    def test_installed_copy_validates_outside_the_repo(self):
        # gmod and gart copied away from the repo (as an installed package would be): schemas travel with gmod
        site = self.tmp / "site"
        site.mkdir()
        for pkg in ("gmod", "gart"):
            shutil.copytree(ROOT / pkg, site / pkg, ignore=shutil.ignore_patterns("__pycache__"))
        code = "import gmod, sys; print(gmod.validate_catalog(sys.argv[1]))"
        env = {"PYTHONPATH": str(site), "PATH": os.environ.get("PATH", "")}
        res = subprocess.run([sys.executable, "-c", code, str(self.tmp)], cwd=self.tmp / "site" / "..", env=env,
                             capture_output=True, text=True)
        self.assertEqual((res.returncode, res.stdout.strip(), res.stderr), (0, "[]", ""))

    def test_the_real_catalog_validates(self):
        self.assertEqual(validate_catalog(ROOT / "catalog"), [])

    def test_small_valid_catalog(self):
        self.assertEqual(validate_catalog(self.tmp), [])

    def test_lora_base_must_exist(self):
        shutil.copy(FIXTURES / "invalid" / "model-lora-base-missing.json", self.tmp / "models" / "llama3.1-8b-lora.json")
        got = [(p.file, p.pointer, p.code) for p in validate_catalog(self.tmp)]
        self.assertEqual(got, [("models/llama3.1-8b-lora.json", "/base", "catalog.unknown_base")])

    def test_unknown_license(self):
        path = self.tmp / "models" / "llama3.1-8b-instruct.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["variants"][0]["license"] = "no-such-license"
        path.write_text(json.dumps(doc), encoding="utf-8")
        got = [(p.file, p.pointer, p.code) for p in validate_catalog(self.tmp)]
        self.assertIn(("models/llama3.1-8b-instruct.json", "/variants/0/license", "catalog.unknown_license"), got)

    def test_duplicate_variant_id(self):
        shutil.copy(FIXTURES / "valid" / "model-ollama.json", self.tmp / "models" / "llama3.1-8b-lora.json")
        codes = [(p.file, p.code) for p in validate_catalog(self.tmp)]
        self.assertIn(("models/llama3.1-8b-lora.json", "catalog.duplicate"), codes)

    def test_memory_rules_must_exist(self):
        (self.tmp / "memory-rules.json").unlink()
        self.assertEqual([(p.file, p.code) for p in validate_catalog(self.tmp)], [("memory-rules.json", "catalog.missing")])

    def test_duplicate_memory_rule_runtime(self):
        path = self.tmp / "memory-rules.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["rules"].append(doc["rules"][0])
        path.write_text(json.dumps(doc), encoding="utf-8")
        got = [(p.file, p.pointer, p.code, p.params) for p in validate_catalog(self.tmp)]
        self.assertEqual(got, [("memory-rules.json", f"/rules/{len(doc['rules']) - 1}/runtime", "catalog.duplicate", {"id": "ollama"})])

    def test_repeated_item_in_a_rule_list(self):
        path = self.tmp / "memory-rules.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["rules"][0]["formats"] = ["gguf", "gguf"]
        path.write_text(json.dumps(doc), encoding="utf-8")
        got = [(p.pointer, p.code) for p in validate_catalog(self.tmp)]
        self.assertEqual(got, [("/rules/0/formats/1", "catalog.duplicate")])

    def test_steam_deck_must_exist(self):
        (self.tmp / "machines" / "steam-deck.json").unlink()
        self.assertEqual([(p.file, p.code) for p in validate_catalog(self.tmp)], [("machines", "catalog.missing_machine")])

    def test_duplicate_keys_are_rejected(self):
        (self.tmp / "machines" / "steam-deck.json").write_text('{"kind": "a.b/0", "kind": "a.b/0"}', encoding="utf-8")
        got = validate_catalog(self.tmp)
        self.assertEqual(got[0].file, "machines/steam-deck.json")
        self.assertTrue(got[0].code.startswith("canon."), got[0])


class DerivedProblemsTest(CatalogCase):
    """H10: a document that does not validate gives its own problems and none derived elsewhere."""

    def test_invalid_machine_is_present(self):
        self.edit("machines/steam-deck.json", lambda d: d.pop("ramMiB"))
        own = ("", "required", {"name": "ramMiB"})
        self.assertEqual(self.problems(), [("machines/steam-deck.json", *own)])
        (self.tmp / "machines" / "steam-deck.json").rename(self.tmp / "machines" / "other.json")  # present by id
        self.assertEqual(self.problems(), [("machines/other.json", *own)])

    def test_unreadable_machine_is_present_by_file_name(self):
        (self.tmp / "machines" / "steam-deck.json").write_text("{", encoding="utf-8")
        got = self.problems()
        self.assertEqual([g[:3] for g in got], [("machines/steam-deck.json", "", "canon.syntax")])
        self.assertEqual(list(got[0][3]), ["reason"])

    def test_invalid_base_is_present_by_id(self):
        # the invalid base has a `base` of its own: neither unknown_base nor base_chain for it
        self.edit("models/llama3.1-8b-instruct.json", lambda d: (d.pop("name"), d.update(base="x")))
        (self.tmp / "models" / "llama3.1-8b-instruct.json").rename(self.tmp / "models" / "renamed.json")
        self.assertEqual(self.problems(), [("models/renamed.json", "", "required", {"name": "name"})])

    def test_unreadable_base_is_present_by_file_name(self):
        (self.tmp / "models" / "llama3.1-8b-instruct.json").write_text("{", encoding="utf-8")
        self.assertEqual([g[:3] for g in self.problems()], [("models/llama3.1-8b-instruct.json", "", "canon.syntax")])


class VariantIdTest(CatalogCase):
    def test_one_params_shape_for_both_branches(self):
        rel = "models/llama3.1-8b-instruct.json"
        want = "llama3.1-8b-instruct:gguf-q4_k_m"
        for found in ("other:gguf-q4_k_m", "llama3.1-8b-instruct:gguf-q8_0"):
            with self.subTest(found=found):
                self.edit(rel, lambda d: d["variants"][0].update(id=found))
                params = {"expected": want, "found": found}
                self.assertEqual(self.problems(), [(rel, "/variants/0/id", "catalog.variant_id", params)])
                (problem,) = validate_file(self.tmp / rel)
                self.assertEqual(tuple(problem), ("llama3.1-8b-instruct.json", "/variants/0/id", "catalog.variant_id", params))

    def test_texts_use_both_params(self):
        for lang in ("es", "en"):
            text = i18n.t("catalog.variant_id", lang, expected="EXPECTED", found="FOUND")
            self.assertIn("EXPECTED", text, lang)
            self.assertIn("FOUND", text, lang)


class FloatTest(CatalogCase):
    """H10, invariant 10: `gart` takes 1.0 for an integer; gmod does not."""

    def test_floats_are_rejected_with_their_pointer(self):
        rel = "models/llama3.1-8b-instruct.json"

        def change(d):
            v = d["variants"][0]
            v["bytes"] = float(v["bytes"])
            v["layers"]["other"] = float(v["layers"]["other"])

        doc = self.edit(rel, change)
        v = doc["variants"][0]
        want = [("/variants/0/bytes", "catalog.float", {"found": v["bytes"]}),
                ("/variants/0/layers/other", "catalog.float", {"found": 13897.0})]
        self.assertEqual(validate_document(doc, "gmod.model/0"), want)
        self.assertEqual([tuple(p) for p in validate_file(self.tmp / rel)],
                         [("llama3.1-8b-instruct.json", *w) for w in want])
        # the LoRA still finds its base, which does not validate
        self.assertEqual(self.problems(), [(rel, *w) for w in want])

    def test_float_in_a_machine_and_texts(self):
        rel = "machines/steam-deck.json"
        doc = self.edit(rel, lambda d: d.update(ramMiB=1024.0))
        self.assertIsInstance(doc["ramMiB"], float)
        self.assertEqual(self.problems(), [(rel, "/ramMiB", "catalog.float", {"found": 1024.0})])
        for lang in ("es", "en"):
            self.assertIn("1024.0", i18n.t("catalog.float", lang, found=1024.0), lang)


class NoRuleTest(CatalogCase):
    def test_runtime_without_memory_rule(self):
        rel = "models/llama3.1-8b-instruct.json"
        self.edit(rel, lambda d: d["variants"][0]["runtimes"].append({"id": "no-engine", "minVersion": "1.0.0"}))
        want = (rel, "/variants/0/runtimes/1/id", "catalog.no_rule", {"runtime": "no-engine"})
        self.assertEqual(self.problems(), [want])
        self.assertEqual(validate_file(self.tmp / rel), [])  # no cross-file checks
        for lang in ("es", "en"):
            self.assertIn("no-engine", i18n.t("catalog.no_rule", lang, runtime="no-engine"), lang)
        self.edit("memory-rules.json", lambda d: d.pop("rules"))
        self.assertEqual(self.problems(), [("memory-rules.json", "", "required", {"name": "rules"})])
        (self.tmp / "memory-rules.json").unlink()
        self.assertEqual(self.problems(), [("memory-rules.json", "", "catalog.missing", {})])


class StoresTest(CatalogCase):
    """H23: `stores.json` (gmod.stores/0)."""

    def candidate(self, change):
        self.edit("stores.json", lambda d: change(d["stores"][0]["candidates"][0]))
        return [p[:3] for p in self.problems()]

    def test_starting_stores(self):
        self.assertEqual(self.problems(), [])
        doc = json.loads((ROOT / "catalog" / "stores.json").read_text(encoding="utf-8"))
        self.assertEqual([(s["id"], s["layout"]) for s in doc["stores"]],
                         [("gimg", "files"), ("gvoice", "files"), ("ollama", "ollama"), ("tarkor-ollama", "ollama")])

    def test_stores_must_exist(self):
        (self.tmp / "stores.json").unlink()
        self.assertEqual(self.problems(), [("stores.json", "", "catalog.missing", {})])

    def test_unknown_layout(self):
        self.edit("stores.json", lambda d: d["stores"][0].update(layout="zip"))
        self.assertEqual([p[:3] for p in self.problems()], [("stores.json", "/stores/0/layout", "enum")])

    def test_candidate_without_env_nor_home(self):
        self.assertEqual(self.candidate(lambda c: c.pop("env")),
                         [("stores.json", "/stores/0/candidates/0", "required")])
        self.assertEqual(self.problems()[0][3], {"name": "env | home"})

    def test_candidate_with_env_and_home(self):
        self.assertEqual(self.candidate(lambda c: c.update(home=["x"])),
                         [("stores.json", "/stores/0/candidates/0/home", "additionalProperties")])

    def test_join_needs_env(self):
        def change(c):
            del c["env"]
            c.update(home=["x"], join=["y"])
        self.assertEqual(self.candidate(change), [("stores.json", "/stores/0/candidates/0/join", "additionalProperties")])

    def test_unknown_os(self):
        self.assertEqual(self.candidate(lambda c: c.update(os=["darwin"])),
                         [("stores.json", "/stores/0/candidates/0/os/0", "enum")])

    def test_parent_directory_is_not_a_segment(self):
        self.assertEqual(self.candidate(lambda c: c.update(join=[".."])),
                         [("stores.json", "/stores/0/candidates/0/join/0", "pattern")])

    def test_duplicate_store_id(self):
        doc = self.edit("stores.json", lambda d: d["stores"].append(d["stores"][0]))
        self.assertEqual([p[:3] for p in self.problems()],
                         [("stores.json", f"/stores/{len(doc['stores']) - 1}/id", "catalog.duplicate")])


class SchemaLoadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.path = self.tmp / SCHEMA_FILES["gmod.licenses/0"]

    def test_duplicate_key_in_a_schema_fails(self):
        self.path.write_text('{"type": "object", "type": "array"}', encoding="utf-8")
        with self.assertRaises(CanonError) as cm:
            load_schema("gmod.licenses/0", self.tmp)
        self.assertEqual(cm.exception.code, "canon.duplicate_key")

    def test_cached_by_path(self):
        self.path.write_text('{"type": "object", "properties": {}}', encoding="utf-8")
        with mock.patch("gmod.catalog.check_schema", wraps=check_schema) as checked:
            first = load_schema("gmod.licenses/0", self.tmp)
            self.path.unlink()  # a second read would fail
            first["properties"]["added"] = False  # the caller's copy, not the cache
            first["type"] = "array"
            self.assertEqual(load_schema("gmod.licenses/0", str(self.tmp)), {"type": "object", "properties": {}})
        self.assertEqual(checked.call_count, 1)


if __name__ == "__main__":
    unittest.main()
