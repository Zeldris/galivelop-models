"""H8 step 1: es/en texts (invariant 11), code coverage, language selection and fallbacks."""
import json
import re
import unittest
from pathlib import Path
from unittest import mock

from gart.schema import CODES as SCHEMA_CODES
from gmod import i18n
from gmod.inventory import _BEST_STATE

ROOT = Path(__file__).resolve().parent.parent
LOCALES = ROOT / "gmod" / "locales"
CODE = re.compile(r'"((?:fit|recommend|catalog|manifest|export|inventory)\.[a-z_]+)"')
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

    def test_inventory_states_and_columns(self):
        keys = {"cli.inventory.state." + s for s in (*_BEST_STATE, "missing")}
        source = (ROOT / "gmod" / "cli.py").read_text(encoding="utf-8")
        for group in re.findall(r'_table\(out, "[a-z_.]+", \(([^)]*)\)', source):
            keys |= {"cli.inventory.col." + c for c in re.findall(r'"([a-z_]+)"', group)}
        self.assertGreater(len(keys), 20)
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


class NoFixedPhraseTest(unittest.TestCase):
    """H18, point 2: a `reason=`/`error=` of a user-facing problem is a code or a variable, never a fixed phrase (REVIEW.md)."""
    # (file, text): fixed words that are not prose for the person; none today
    ALLOWED: set[tuple[str, str]] = set()

    @staticmethod
    def phrases(tree):
        """`(line, text)` of every `reason`/`error` keyword or dict key whose value is a literal (or f-string) with letters."""
        import ast
        found = []

        def literal(node):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                return node.value
            if isinstance(node, ast.JoinedStr):
                return "".join(v.value for v in node.values if isinstance(v, ast.Constant))
            return None

        for node in ast.walk(tree):
            pairs = []
            if isinstance(node, ast.Call):
                pairs = [(k.arg, k.value) for k in node.keywords if k.arg in ("reason", "error")]
            elif isinstance(node, ast.Dict):
                pairs = [(k.value, v) for k, v in zip(node.keys, node.values) if isinstance(k, ast.Constant) and k.value in ("reason", "error")]
            for _, value in pairs:
                text = literal(value)
                if text is not None and re.search(r"[A-Za-z]", text) and not re.fullmatch(r"[a-z_]+(\.[a-z_]+)+", text):  # a code is fine
                    found.append((value.lineno, text))
        return found

    def test_no_fixed_phrase_in_gmod(self):
        import ast
        found = []
        for path in sorted((ROOT / "gmod").glob("*.py")):
            for line, text in self.phrases(ast.parse(path.read_text(encoding="utf-8"))):
                if (path.name, text) not in self.ALLOWED:
                    found.append(f"{path.name}:{line}: {text!r}")
        self.assertEqual(found, [])

    def test_the_scan_sees_a_phrase(self):
        import ast
        tree = ast.parse('f(reason="versions must be an object")\nx = {"reason": f"kind {k}"}\ny = {"reason": str(exc)}\nz(error="")\nw(reason="fit.no_rule")')
        self.assertEqual([t for _, t in self.phrases(tree)], ["versions must be an object", "kind "])


if __name__ == "__main__":
    unittest.main()
