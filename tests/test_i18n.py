"""H8 step 1: es/en texts (invariant 11), code coverage, language selection and fallbacks."""
import json
import re
import unittest
from pathlib import Path
from unittest import mock

from gart.schema import CODES as SCHEMA_CODES
from gmod import i18n

ROOT = Path(__file__).resolve().parent.parent
LOCALES = ROOT / "gmod" / "locales"
CODE = re.compile(r'"((?:fit|recommend|catalog|manifest|export)\.[a-z_]+)"')
FILE_NAMES = (".json",)  # "manifest.json" and the like are file names, not codes
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _load(lang):
    return json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))


class TextsTest(unittest.TestCase):
    def test_same_keys_and_placeholders(self):
        es, en = _load("es"), _load("en")
        self.assertEqual(sorted(es), sorted(en))
        for key in es:
            self.assertEqual(set(PLACEHOLDER.findall(es[key])), set(PLACEHOLDER.findall(en[key])), key)

    def test_every_emitted_code_has_text(self):
        codes = set()
        for path in (ROOT / "gmod").glob("*.py"):
            codes |= set(CODE.findall(path.read_text(encoding="utf-8")))
        codes = {c for c in codes if not c.endswith(FILE_NAMES)}
        self.assertGreater(len(codes), 20)
        for lang in ("es", "en"):
            self.assertEqual(sorted(codes - set(_load(lang))), [], lang)

    def test_gart_codes_have_text(self):
        """`gart` schema codes have no scope (translated as `schema.<code>`); its `canon.*` and `kind_id.*` keep theirs."""
        found = set()
        for path in (ROOT / "gart").glob("*.py"):
            found |= set(re.findall(r'"((?:canon|kind_id)\.[a-z_]+)"', path.read_text(encoding="utf-8")))
        self.assertGreaterEqual(len(found), 9)
        wanted = found | {f"schema.{c}" for c in SCHEMA_CODES}
        for lang in ("es", "en"):
            self.assertEqual(sorted(wanted - set(_load(lang))), [], lang)

    def test_every_cli_key_has_text(self):
        keys = set(re.findall(r'"(cli(?:\.[a-z_]+)+)"', (ROOT / "gmod" / "cli.py").read_text(encoding="utf-8")))
        keys |= {"cli.detect.gpu_integrated", "cli.detect.gpu_discrete"}
        self.assertGreater(len(keys), 40)
        for lang in ("es", "en"):
            self.assertEqual(sorted(keys - set(_load(lang))), [], lang)

    def test_verdicts_and_pools(self):
        for lang in ("es", "en"):
            texts = _load(lang)
            for key in ("verdict.fits", "verdict.tight", "verdict.no", "verdict.unknown",
                        "pool.gpu", "pool.shared", "pool.ram"):
                self.assertIn(key, texts, lang)


class LookupTest(unittest.TestCase):
    def test_available(self):
        self.assertEqual(i18n.available(), frozenset({"es", "en"}))

    def test_normalise(self):
        self.assertEqual(i18n.normalise("es_ES.UTF-8"), "es")
        self.assertEqual(i18n.normalise(" EN-us "), "en")
        self.assertEqual(i18n.normalise("fr_FR"), "en")

    def test_default_lang_order(self):
        with mock.patch.dict("os.environ", {"GALIVELOP_LANG": "es", "LC_ALL": "en_US", "LANG": "en"}, clear=True):
            self.assertEqual(i18n.default_lang(), "es")
        with mock.patch.dict("os.environ", {"LC_ALL": "es_ES.UTF-8", "LANG": "en"}, clear=True):
            self.assertEqual(i18n.default_lang(), "es")
        with mock.patch.dict("os.environ", {"LC_MESSAGES": "es_ES", "LANG": "en"}, clear=True):
            self.assertEqual(i18n.default_lang(), "es")
        with mock.patch.dict("os.environ", {"LANG": "es_ES"}, clear=True):
            self.assertEqual(i18n.default_lang(), "es")
        with mock.patch.dict("os.environ", {}, clear=True):
            self.assertEqual(i18n.default_lang(), "en")

    def test_old_alias_is_ignored(self):
        with mock.patch.dict("os.environ", {"GVOICE_LANG": "es"}, clear=True):
            self.assertEqual(i18n.default_lang(), "en")

    def test_t_fills_params_per_language(self):
        self.assertEqual(i18n.t("recommend.unknown_task", "es", task="x"), "Tarea desconocida: x.")
        self.assertEqual(i18n.t("recommend.unknown_task", "en", task="x"), "Unknown task: x.")

    def test_fallback_to_en_and_to_key(self):
        self.assertEqual(i18n.t("recommend.unknown_task", "fr", task="x"), "Unknown task: x.")
        self.assertEqual(i18n.t("no.such.key", "es"), "no.such.key")

    def test_missing_param_keeps_placeholder(self):
        self.assertEqual(i18n.t("recommend.unknown_task", "en"), "Unknown task: {task}.")


if __name__ == "__main__":
    unittest.main()
