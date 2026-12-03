"""H8 step 3: `gmod page` (atlas.json and index.html) and `gmod.page`."""
import json
import re
import unittest
from pathlib import Path

from gmod import i18n
from gmod import page as page_mod
from gmod.catalog import load_catalog, validate_document
from tests.test_cli import CATALOG, ROOT, TempRepo, run


def generate(repo: Path, dest: Path, *extra):
    return run("page", str(dest), "--catalog", str(repo / "catalog"), *extra)


class PageTest(TempRepo):
    def setUp(self):
        super().setUp()
        self.dest = self.repo.parent / "site"

    def test_atlas_validates_and_has_no_texts(self):
        code, out, err = generate(self.repo, self.dest, "--lang", "es")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("atlas.json", out)
        doc = json.loads((self.dest / "atlas.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_document(doc, "gmod.page/0"), [])
        manifest = json.loads((self.catalog / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual((doc["catalogVersion"], doc["digest"]), (manifest["catalogVersion"], manifest["digest"]))
        self.assertEqual(len(doc["models"]), len(load_catalog(self.catalog).models))
        self.assertNotIn("name", doc["models"][0])

    def test_schema_rejects_a_bad_document(self):
        doc = page_mod.build_page(load_catalog(CATALOG), json.loads((CATALOG / "manifest.json").read_text()))
        doc["models"][0]["variants"][0]["bytes"] = 0
        self.assertTrue(validate_document(doc, "gmod.page/0"))

    def test_html_has_every_id_and_both_languages(self):
        generate(self.repo, self.dest)
        text = (self.dest / "index.html").read_text(encoding="utf-8")
        cat = load_catalog(self.catalog)
        for m in cat.models:
            self.assertIn(f"<code>{m['id']}</code>", text)
            for v in m["variants"]:
                self.assertIn(f"<code>{v['id']}</code>", text)
        for lang in ("es", "en"):
            self.assertIn(f'<span lang="{lang}">{i18n.t("page.models", lang)}</span>', text)
        self.assertIn('<html lang="es">', text)
        self.assertNotRegex(text, r"(?:src|href)=|https?://|@import|url\(")

    def test_two_runs_give_identical_bytes(self):
        other = self.repo.parent / "site2"
        generate(self.repo, self.dest)
        generate(self.repo, other, "--lang", "en")
        for name in ("atlas.json", "index.html"):
            self.assertEqual((self.dest / name).read_bytes(), (other / name).read_bytes())

    def test_values_are_escaped(self):
        page = page_mod.build_page(load_catalog(CATALOG), json.loads((CATALOG / "manifest.json").read_text()))
        page["models"][0]["id"] = "<b>&x"
        page["models"][0]["variants"][0]["id"] = '"><script>'
        text = page_mod.render_html(page, page_mod.page_texts("es"), page_mod.page_texts("en"))
        self.assertIn("<code>&lt;b&gt;&amp;x</code>", text)
        self.assertIn("&quot;&gt;&lt;script&gt;", text)
        self.assertNotIn("<b>&x", text)
        self.assertEqual(text.count("<script>"), 1)  # only the page's own script

    def test_destination_not_empty_exits_2_with_the_reason(self):
        self.dest.mkdir()
        (self.dest / "x").write_text("x")
        code, out, err = generate(self.repo, self.dest, "--lang", "es")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("no está vacío", err)
        self.assertEqual([p.name for p in self.dest.iterdir()], ["x"])

    def test_empty_destination_is_fine(self):
        self.dest.mkdir()
        self.assertEqual(generate(self.repo, self.dest)[0], 0)

    def test_catalog_with_problems_exits_1_and_writes_nothing(self):
        (self.catalog / "licenses.json").write_text("{}", encoding="utf-8")
        code, out, err = generate(self.repo, self.dest, "--lang", "es")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("licenses.json:/kind:", err)
        self.assertIn("El manifiesto está desfasado", err)
        self.assertFalse(self.dest.exists())

    def test_stale_manifest_exits_1_and_writes_nothing(self):
        (self.catalog / "manifest.json").write_text("{}", encoding="utf-8")
        code, _, err = generate(self.repo, self.dest, "--lang", "es")
        self.assertEqual(code, 1)
        self.assertIn("manifest.json:/files: El manifiesto está desfasado", err)
        self.assertFalse(self.dest.exists())


class NullRamTest(TempRepo):
    def setUp(self):
        super().setUp()
        self.dest = self.repo.parent / "site"
        path = self.catalog / "machines" / "steam-deck.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["ramMiB"] = None
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        self.assertEqual(run("manifest", "--catalog", str(self.catalog))[0], 0)

    def test_machine_without_ram_renders_the_none_text(self):
        code, out, err = generate(self.repo, self.dest)
        self.assertEqual((code, err), (0, ""))
        doc = json.loads((self.dest / "atlas.json").read_text(encoding="utf-8"))
        self.assertIsNone(next(m for m in doc["machines"] if m["id"] == "steam-deck")["ramMiB"])
        text = (self.dest / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("None MiB", text)

    def test_invalid_page_document_exits_1_with_the_translated_reason(self):
        from unittest import mock
        real = page_mod.build_page

        def bad(*a, **k):
            doc = real(*a, **k)
            doc["models"][0]["variants"][0]["bytes"] = 0
            return doc
        with mock.patch.object(page_mod, "build_page", bad):
            code, out, err = generate(self.repo, self.dest, "--lang", "en")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("The page document is not valid", err)
        self.assertNotIn("Traceback", err)


class WritePageAtomicTest(unittest.TestCase):
    def doc(self):
        return page_mod.build_page(load_catalog(CATALOG), json.loads((CATALOG / "manifest.json").read_text(encoding="utf-8")))

    def test_a_failing_render_leaves_no_destination_and_no_temporary(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "site"
            with mock.patch.object(page_mod, "render_html", side_effect=RuntimeError("boom")):
                with self.assertRaisesRegex(RuntimeError, "boom"):
                    page_mod.write_page(dest, self.doc())
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_a_failing_write_removes_the_temporary_and_keeps_an_existing_destination(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "site"
            dest.mkdir()
            with mock.patch.object(Path, "write_text", side_effect=OSError("disk full")):
                with self.assertRaisesRegex(OSError, "disk full"):
                    page_mod.write_page(dest, self.doc())
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["site"])

    def test_writes_both_files_into_an_existing_empty_directory(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "site"
            dest.mkdir()
            page_mod.write_page(dest, self.doc())
            self.assertEqual(sorted(p.name for p in dest.iterdir()), ["atlas.json", "index.html"])
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["site"])


class TextsTest(unittest.TestCase):
    def test_every_page_key_has_text_in_both_languages(self):
        source = (ROOT / "gmod" / "page.py").read_text(encoding="utf-8")
        literal = set(re.findall(r'"(page(?:\.[a-z_]+)+)"', source))
        self.assertEqual(literal - set(page_mod.TEXT_KEYS), {"page.invalid"} & literal)
        for lang in ("es", "en"):
            for key in page_mod.TEXT_KEYS:
                self.assertNotEqual(i18n.t(key, lang), key, (lang, key))


if __name__ == "__main__":
    unittest.main()
