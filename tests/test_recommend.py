"""H4: `recommend` and `load_catalog` (invariants 5, 6, 8, 9; docs/tasks/H4.md)."""
import json
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

from gmod.catalog import load_schema
from gmod.recommend import LICENSE_USES, TASKS as RECOMMEND_TASKS
from gmod import Catalog, CatalogError, Recommendation, load_catalog, recommend
from tests.test_fit import TASKS, gpu, machine, rule, rules_doc, variant
from tests.test_hardware import GIB, LinuxBox

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"

LICENSES = {
    "open": {"id": "open", "uses": ["commercial", "redistribute", "derivatives"]},
    "closed": {"id": "closed", "uses": ["redistribute"]},
    "unconfirmed": {"id": "unconfirmed", "uses": []},
}


def var(vid, mib=1000, lic="open", **over):
    return variant(mib, id=vid, license=lic, **over)


def model(mid, variants, tasks=("text",), **over):
    doc = {"kind": "gmod.model/0", "id": mid, "tasks": list(tasks), "variants": list(variants)}
    doc.update(over)
    return doc


def catalog(*models, licenses=None, machines=None):
    return Catalog(models=tuple(models), licenses=LICENSES if licenses is None else licenses,
                   machines=machines or {}, rules=rules_doc())


# On gpu(3000): a 1000 MiB variant is estimated at 1100 (fits), 2000 at 2100 (fits), 2900 at 3000 (tight), 3000 at 3100 (no).
M = machine([gpu(3000)], apis=("cuda",))


def ids(recs):
    return [r.variant for r in recs]


class OrderTest(unittest.TestCase):
    def test_fits_big_then_small_then_tight_and_ties_by_variant_id(self):
        cat = catalog(model("a", [var("a:z", 1000), var("a:b", 2000), var("a:tight", 2900)]),
                      model("b", [var("b:y", 1000), var("b:a", 1000)]))
        got = recommend("text", M, cat)
        self.assertEqual([r.fit.verdict for r in got], ["fits"] * 4 + ["tight"])
        self.assertEqual([r.fit.estimate_mib for r in got], [2100, 1100, 1100, 1100, 3000])
        # the three 1100 MiB estimates tie: variant id breaks it
        self.assertEqual(ids(got), ["a:b", "a:z", "b:a", "b:y", "a:tight"])

    def test_all_variants_of_a_model_come_out(self):
        cat = catalog(model("a", [var("a:one", 1000), var("a:two", 2000)]))
        self.assertEqual(ids(recommend("text", M, cat)), ["a:two", "a:one"])

    def test_recommendation_fields_and_to_dict(self):
        cat = catalog(model("a", [var("a:v", 1000, lic="closed")]))
        (rec,) = recommend("text", M, cat)
        self.assertIsInstance(rec, Recommendation)
        self.assertEqual((rec.model, rec.variant, rec.license), ("a", "a:v", "closed"))
        self.assertEqual(rec.fit.verdict, "fits")
        self.assertEqual(rec.to_dict(), {"model": "a", "variant": "a:v", "license": "closed", "fit": rec.fit.to_dict()})
        with self.assertRaises(Exception):
            rec.model = "b"


class FilterTest(unittest.TestCase):
    def test_no_unknown_other_task_and_lora_are_out(self):
        cat = catalog(
            model("a", [var("a:fits", 1000), var("a:no", 3000), var("a:unknown", 1000, runtimes=("other",))]),
            model("img", [var("img:v", 1000)], tasks=("image",)),
            model("lora", [var("lora:v", 1000)], base="a"))
        self.assertEqual(ids(recommend("text", M, cat)), ["a:fits"])
        self.assertEqual(ids(recommend("image", M, cat)), ["img:v"])

    def test_task_with_no_fitting_variant_is_empty(self):
        self.assertEqual(recommend("tts", M, catalog(model("a", [var("a:v")]))), [])


class LicenseTest(unittest.TestCase):
    def setUp(self):
        self.cat = catalog(model("a", [var("a:open", 1000, "open"), var("a:closed", 1000, "closed"),
                                       var("a:unc", 1000, "unconfirmed"), var("a:ghost", 1000, "ghost")]))

    def test_commercial_keeps_only_the_license_that_allows_it(self):
        self.assertEqual(ids(recommend("text", M, self.cat, license_use="commercial")), ["a:open"])
        self.assertEqual(ids(recommend("text", M, self.cat, license_use="redistribute")), ["a:closed", "a:open"])

    def test_without_license_use_nothing_is_filtered(self):
        self.assertEqual(ids(recommend("text", M, self.cat)), ["a:closed", "a:ghost", "a:open", "a:unc"])

    def test_unconfirmed_and_missing_license_never_pass_a_use(self):
        for use in ("commercial", "redistribute", "derivatives"):
            self.assertNotIn("a:unc", ids(recommend("text", M, self.cat, license_use=use)))
            self.assertNotIn("a:ghost", ids(recommend("text", M, self.cat, license_use=use)))

    def test_unconfirmed_listing_a_use_is_still_out(self):
        lic = dict(LICENSES, unconfirmed={"id": "unconfirmed", "uses": ["commercial"]})
        cat = catalog(model("a", [var("a:unc", 1000, "unconfirmed")]), licenses=lic)
        self.assertEqual(recommend("text", M, cat, license_use="commercial"), [])


class MachineTest(unittest.TestCase):
    def test_id_document_and_hardware_agree(self):
        box = LinuxBox()
        self.addCleanup(box.close)
        box.base()
        box.card(0, "1002:163F", "0000:04:00.0", vram_bytes=1 * GIB)
        box.write("usr/share/vulkan/icd.d/radeon_icd.x86_64.json", "{}")
        hw, _ = box.detect()
        deck = json.loads((CATALOG / "machines" / "steam-deck.json").read_text(encoding="utf-8"))
        cat = load_catalog(CATALOG)
        by_id, by_doc, by_hw = (recommend("text", m, cat) for m in ("steam-deck", deck, hw))
        self.assertTrue(by_id)
        key = lambda recs: [(r.model, r.variant, r.license, r.fit.verdict, r.fit.runtime, r.fit.pool, r.fit.estimate_mib) for r in recs]
        self.assertEqual(key(by_id), key(by_doc))
        self.assertEqual(key(by_id), key(by_hw))

    def test_machine_by_id_uses_the_catalog_machines(self):
        m = machine([gpu(3000)], apis=("cuda",))
        cat = catalog(model("a", [var("a:v")]), machines={"t": m})
        self.assertEqual(recommend("text", "t", cat), recommend("text", m, cat))


class ErrorTest(unittest.TestCase):
    def raises(self, code, params, *args, **kw):
        with self.assertRaises(ValueError) as cm:
            recommend(*args, **kw)
        self.assertEqual(cm.exception.args, (code, params))

    def test_unknown_task(self):
        self.raises("recommend.unknown_task", {"task": "video"}, "video", M, catalog())

    def test_unknown_use(self):
        self.raises("recommend.unknown_use", {"use": "resell"}, "text", M, catalog(), license_use="resell")

    def test_unknown_machine(self):
        self.raises("recommend.unknown_machine", {"machine": "nope"}, "text", "nope", catalog())


class DeterminismTest(unittest.TestCase):
    def test_two_calls_same_list(self):
        cat = catalog(model("a", [var("a:z", 1000), var("a:b", 1000), var("a:t", 2900)]))
        self.assertEqual(recommend("text", M, cat), recommend("text", M, cat))
        self.assertEqual([r.to_dict() for r in recommend("text", M, cat)], [r.to_dict() for r in recommend("text", M, cat)])


class LoadCatalogTest(unittest.TestCase):
    def test_real_catalog_loads(self):
        cat = load_catalog(CATALOG)
        self.assertIsInstance(cat, Catalog)
        self.assertEqual([m["id"] for m in cat.models], sorted(m["id"] for m in cat.models))
        self.assertEqual(len(cat.models), len(list((CATALOG / "models").glob("*.json"))))
        self.assertEqual(cat.machines["steam-deck"]["id"], "steam-deck")
        self.assertIn("apache-2.0", cat.licenses)
        self.assertEqual(cat.licenses["apache-2.0"]["id"], "apache-2.0")
        self.assertEqual(cat.rules["kind"], "gmod.memory_rules/0")
        with self.assertRaises(Exception):
            cat.rules = {}

    def test_invalid_catalog_raises_with_the_problems(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        shutil.copytree(CATALOG, tmp / "c")
        (tmp / "c" / "memory-rules.json").unlink()
        with self.assertRaises(CatalogError) as cm:
            load_catalog(tmp / "c")
        self.assertIsInstance(cm.exception, ValueError)
        self.assertEqual([(p.file, p.code) for p in cm.exception.problems], [("memory-rules.json", "catalog.missing")])

    def test_each_catalog_file_is_read_once(self):
        reads = Counter()
        read_text = Path.read_text

        def counting(path, *args, **kw):
            if CATALOG in path.parents:
                reads[path.relative_to(CATALOG).as_posix()] += 1
            return read_text(path, *args, **kw)

        with mock.patch.object(Path, "read_text", counting):
            cat = load_catalog(CATALOG)
        files = [p.relative_to(CATALOG).as_posix() for p in CATALOG.rglob("*.json")]
        self.assertEqual(dict(reads), {rel: 1 for rel in files})
        machines = sorted((CATALOG / "machines").glob("*.json"))
        self.assertEqual(list(cat.machines), [p.stem for p in machines])
        licenses = json.loads((CATALOG / "licenses.json").read_text(encoding="utf-8"))["licenses"]
        self.assertEqual(list(cat.licenses.values()), licenses)
        self.assertEqual(cat.rules, json.loads((CATALOG / "memory-rules.json").read_text(encoding="utf-8")))
        self.assertEqual(list(cat.models), sorted(
            (json.loads(p.read_text(encoding="utf-8")) for p in (CATALOG / "models").glob("*.json")),
            key=lambda m: m["id"]))


class RealCatalogTest(unittest.TestCase):
    def test_invariant_9_every_task_has_a_recommendation_on_the_deck(self):
        cat = load_catalog(CATALOG)
        for task in TASKS:
            with self.subTest(task=task):
                self.assertTrue(recommend(task, "steam-deck", cat))

    def test_unconfirmed_image_model_is_out_for_commercial_use(self):
        cat = load_catalog(CATALOG)
        everything = {r.model for r in recommend("image", "steam-deck", cat)}
        commercial = {r.model for r in recommend("image", "steam-deck", cat, license_use="commercial")}
        self.assertIn("flux3-image-klein", everything)
        self.assertNotIn("flux3-image-klein", commercial)
        self.assertTrue(commercial)


class SchemaEnumTest(unittest.TestCase):
    """The closed lists in gmod/recommend.py follow the schemas, so a new task or use is not refused (H4 review)."""

    def test_tasks_match_model_schema(self):
        schema = load_schema("gmod.model/0")
        self.assertEqual(list(RECOMMEND_TASKS), schema["properties"]["tasks"]["items"]["enum"])

    def test_license_uses_match_licenses_schema(self):
        text = json.dumps(load_schema("gmod.licenses/0"))
        self.assertIn(json.dumps(list(LICENSE_USES)), text)


class ToDictOnceTest(unittest.TestCase):
    def test_hardware_is_converted_once_for_all_variants(self):
        from gmod.hardware import Hardware
        hw = Hardware(None, 8000, (), ("cpu",), "linux")
        cat = catalog(model("a", [var("a:1"), var("a:2"), var("a:3")]))
        with mock.patch.object(Hardware, "to_dict", autospec=True, side_effect=Hardware.to_dict) as spy:
            got = recommend("text", hw, cat)
        self.assertEqual(ids(got), ["a:1", "a:2", "a:3"])
        self.assertEqual(spy.call_count, 1)


if __name__ == "__main__":
    unittest.main()


