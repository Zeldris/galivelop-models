"""H7: manifest, published versions and invariant 4 (docs/tasks/H7.md)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from gart.canon import content_hash, file_hash
from gmod import build_manifest, check_published, validate_catalog, write_manifest
from gmod.catalog import validate_document
from gmod.export import project_version
from gmod.manifest import check_additions_only, publish_version

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
VERSION = project_version(ROOT / "pyproject.toml")


def dump(path, doc):
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")


class TempCatalog(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "catalog"
        shutil.copytree(CATALOG, self.root)
        # no published versions in the copy: the tests that touch files see manifest.stale alone, not also
        # manifest.published_changed for the version this repo has already published
        dump(self.root / "published.json", {"kind": "gmod.published/0", "versions": {}})
        write_manifest(self.root, VERSION)

    def codes(self, version=VERSION):
        return [(p.code, p.params) for p in check_published(self.root, version)]


class BuildTest(TempCatalog):
    def test_manifest_hashes_and_keeps_its_dict(self):
        m = build_manifest(self.root, "1.2.3")
        self.assertIsInstance(hash(m), int)
        self.assertEqual(hash(m), hash(build_manifest(self.root, "1.2.3")))
        self.assertEqual(m.to_dict()["files"], dict(m.files))

    def test_deterministic_and_covers_the_json_files(self):
        first = build_manifest(self.root, "1.2.3")
        self.assertEqual(first, build_manifest(self.root, "1.2.3"))
        expected = sorted(["licenses.json", "memory-rules.json", "stores.json"] + [p.relative_to(self.root).as_posix()
                          for sub in ("models", "machines") for p in (self.root / sub).glob("*.json")])
        self.assertEqual(list(first.files), expected)
        self.assertIn("licenses.json", first.files)
        self.assertIn("machines/steam-deck.json", first.files)
        self.assertNotIn("README.md", first.files)
        self.assertEqual(first.files["licenses.json"], file_hash(self.root / "licenses.json"))
        self.assertEqual(first.catalog_version, "1.2.3")

    def test_json_the_catalog_does_not_read_is_not_covered(self):
        (self.root / "notes.json").write_text("{}\n", encoding="utf-8")
        (self.root / "models" / "sub").mkdir()
        (self.root / "models" / "sub" / "x.json").write_text("{}\n", encoding="utf-8")
        files = build_manifest(self.root, VERSION).files
        self.assertNotIn("notes.json", files)
        self.assertNotIn("models/sub/x.json", files)
        self.assertEqual(self.codes(), [])

    def test_digest_ignores_order(self):
        m = build_manifest(self.root, VERSION)
        self.assertEqual(m.digest, content_hash(dict(reversed(list(m.files.items())))))
        self.assertEqual(m.digest, content_hash(m.files))

    def test_digest_changes_with_a_file(self):
        before = build_manifest(self.root, VERSION).digest
        (self.root / "licenses.json").write_text("{}\n", encoding="utf-8")
        self.assertNotEqual(before, build_manifest(self.root, VERSION).digest)

    def test_write_manifest_roundtrip(self):
        m = write_manifest(self.root, "0.9.0")
        text = (self.root / "manifest.json").read_text(encoding="utf-8")
        self.assertEqual(json.loads(text), m.to_dict())
        self.assertEqual(text, json.dumps(m.to_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n")


class RepoTest(unittest.TestCase):
    def test_repo_manifest_is_current(self):
        self.assertEqual(check_published(CATALOG, VERSION), [])
        doc = json.loads((CATALOG / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(doc, build_manifest(CATALOG, VERSION).to_dict())
        self.assertEqual(doc["catalogVersion"], VERSION)

    def test_repo_catalog_is_valid_with_the_new_files(self):
        self.assertEqual(validate_catalog(CATALOG), [])


class AdditionsOnlyTest(TempCatalog):
    OLD, NEW = "sha256:" + "1" * 64, "sha256:" + "2" * 64

    def found(self, versions, base):
        dump(self.root / "published.json", {"kind": "gmod.published/0", "versions": versions})
        return [(p.code, p.pointer, p.params) for p in check_additions_only(self.root, {"kind": "gmod.published/0", "versions": base})]

    def test_additions_are_fine(self):
        self.assertEqual(self.found({"1.0.0": self.OLD, "1.1.0": self.NEW}, {"1.0.0": self.OLD}), [])

    def test_removed_and_changed_are_named(self):
        self.assertEqual(self.found({"1.1.0": self.NEW, "1.2.0": self.NEW}, {"1.0.0": self.OLD, "1.1.0": self.OLD}), [
            ("manifest.published_removed", "/versions/1.0.0", {"version": "1.0.0"}),
            ("manifest.published_changed", "/versions/1.1.0", {"version": "1.1.0", "published": self.OLD, "digest": self.NEW})])

    def test_missing_file_removes_everything(self):
        (self.root / "published.json").unlink()
        base = {"kind": "gmod.published/0", "versions": {"1.0.0": self.OLD}}
        self.assertEqual([(p.code, p.params) for p in check_additions_only(self.root, base)],
                         [("manifest.published_removed", {"version": "1.0.0"})])

    def test_malformed_base_fails_closed(self):
        ours = "gmod.published/0"
        for base, code, pointer, params in (
                ([], "manifest.base_object", "", {}), (None, "manifest.base_object", "", {}),
                ({"versions": {}}, "manifest.base_kind", "/kind", {"found": "None"}),
                ({"kind": "other/0", "versions": {}}, "manifest.base_kind", "/kind", {"found": "'other/0'"}),
                ({"kind": ours, "versions": []}, "manifest.base_versions", "/versions", {}),
                ({"kind": ours}, "manifest.base_versions", "/versions", {})):
            with self.subTest(base=base):
                self.assertEqual([(p.file, p.pointer, p.code, p.params) for p in check_additions_only(self.root, base)],
                                 [("origin/main:catalog/published.json", pointer, code, params)])

    def test_repo_only_adds_to_the_protected_branch(self):
        out = subprocess.run(["git", "show", "origin/main:catalog/published.json"], cwd=ROOT, capture_output=True, timeout=30)
        if out.returncode != 0:
            self.skipTest("origin/main is not available (no remote or a shallow clone)")
        base = json.loads(out.stdout.decode("utf-8"))
        self.assertEqual(check_additions_only(CATALOG, base), [])


class CheckPublishedTest(TempCatalog):
    def test_good_case_is_empty(self):
        self.assertEqual(self.codes(), [])

    def test_missing(self):
        (self.root / "manifest.json").unlink()
        self.assertEqual(self.codes(), [("manifest.missing", {})])

    @unittest.skipUnless(hasattr(os, "symlink"), "no symlinks")
    def test_linked_directory_is_reported(self):
        outside = self.root.parent / "outside"
        shutil.copytree(self.root / "machines", outside)
        shutil.rmtree(self.root / "machines")
        try:
            os.symlink(outside, self.root / "machines", target_is_directory=True)
        except OSError:
            self.skipTest("cannot create symlinks")
        self.assertIn(("manifest.symlink", {"path": "machines"}), self.codes())
        self.assertFalse(any(f.startswith("machines/") for f in build_manifest(self.root, VERSION).files))

    @unittest.skipUnless(hasattr(os, "symlink"), "no symlinks")
    def test_linked_file_is_reported_and_not_fingerprinted(self):
        outside = self.root.parent / "outside.json"
        outside.write_text("{}\n", encoding="utf-8")
        try:
            os.symlink(outside, self.root / "linked.json")
        except OSError:
            self.skipTest("cannot create symlinks")
        self.assertEqual(self.codes(), [("manifest.symlink", {"path": "linked.json"})])
        self.assertNotIn("linked.json", build_manifest(self.root, VERSION).files)

    def test_stale_names_added_removed_changed(self):
        (self.root / "machines" / "extra.json").write_text("{}\n", encoding="utf-8")
        (self.root / "machines" / "gpu-12gb.json").unlink()
        (self.root / "licenses.json").write_text("{}\n", encoding="utf-8")
        self.assertEqual(self.codes(), [("manifest.stale", {"added": ["machines/extra.json"], "removed": ["machines/gpu-12gb.json"],
                                                            "changed": ["licenses.json"]})])

    def test_stale_when_only_the_digest_is_wrong(self):
        doc = json.loads((self.root / "manifest.json").read_text(encoding="utf-8"))
        doc["digest"] = "sha256:" + "0" * 64
        dump(self.root / "manifest.json", doc)
        self.assertEqual(self.codes(), [("manifest.stale", {"added": [], "removed": [], "changed": []})])

    def test_version(self):
        self.assertEqual(self.codes("9.9.9"), [("manifest.version", {"manifest": VERSION, "project": "9.9.9"})])

    def test_malformed_files_still_reports_version_and_published_changed(self):
        built = build_manifest(self.root, VERSION)
        old = "sha256:" + "1" * 64
        dump(self.root / "published.json", {"kind": "gmod.published/0", "versions": {"9.9.9": old}})
        for files in ([], {"licenses.json": 5}):
            dump(self.root / "manifest.json", {"kind": "gmod.manifest/0", "catalogVersion": VERSION, "files": files, "digest": built.digest})
            self.assertEqual(self.codes("9.9.9"), [
                ("manifest.stale", {"added": sorted(built.files), "removed": [], "changed": []}),
                ("manifest.version", {"manifest": VERSION, "project": "9.9.9"}),
                ("manifest.published_changed", {"version": "9.9.9", "published": old, "digest": build_manifest(self.root, "9.9.9").digest})])

    def test_published_changed(self):
        digest = build_manifest(self.root, VERSION).digest
        old = "sha256:" + "1" * 64
        dump(self.root / "published.json", {"kind": "gmod.published/0", "versions": {VERSION: old}})
        self.assertEqual(self.codes(), [("manifest.published_changed", {"version": VERSION, "published": old, "digest": digest})])

    def test_published_with_the_same_digest_or_other_version_is_fine(self):
        digest = build_manifest(self.root, VERSION).digest
        dump(self.root / "published.json", {"kind": "gmod.published/0", "versions": {VERSION: digest, "0.0.1": "sha256:" + "2" * 64}})
        self.assertEqual(self.codes(), [])

    def test_published_file_is_not_in_the_manifest(self):
        dump(self.root / "published.json", {"kind": "gmod.published/0", "versions": {}})
        self.assertNotIn("published.json", build_manifest(self.root, VERSION).files)
        self.assertEqual(self.codes(), [])


class SchemaTest(TempCatalog):
    def test_valid_documents(self):
        manifest = json.loads((self.root / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_document(manifest, "gmod.manifest/0"), [])
        published = json.loads((CATALOG / "published.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_document(published, "gmod.published/0"), [])
        # the version in pyproject.toml is registered with the digest of the repo's manifest (invariant 4)
        repo_manifest = json.loads((CATALOG / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(published["versions"].get(VERSION), repo_manifest["digest"])

    def test_invalid_hash_is_rejected(self):
        doc = {"kind": "gmod.published/0", "versions": {"0.1.0": "sha256:xyz"}}
        errors = validate_document(doc, "gmod.published/0")
        self.assertEqual([(p, c) for p, c, _ in errors], [("/versions/0.1.0", "pattern")])

    def test_validate_catalog_checks_both_files(self):
        dump(self.root / "published.json", {"kind": "gmod.published/0", "versions": {"0.1.0": "nope"}})
        doc = json.loads((self.root / "manifest.json").read_text(encoding="utf-8"))
        del doc["digest"]
        dump(self.root / "manifest.json", doc)
        found = [(p.file, p.pointer, p.code) for p in validate_catalog(self.root)]
        self.assertEqual(sorted(found), [("manifest.json", "", "required"), ("published.json", "/versions/0.1.0", "pattern")])


class PublishVersionTest(TempCatalog):
    def reasons(self, doc):
        dump(self.root / "published.json", doc)
        before = (self.root / "published.json").read_bytes()
        # validate_catalog already rejects these documents by schema; the guard in publish_version is the second line
        with mock.patch("gmod.catalog.validate_catalog", return_value=[]):
            found = [(p.code, p.pointer, p.params) for p in publish_version(self.root, "9.9.9")]
        self.assertEqual((self.root / "published.json").read_bytes(), before)  # not rewritten
        return found

    def test_foreign_or_missing_kind_is_refused(self):
        for doc, shown in (({"kind": "other/0", "versions": {}}, "'other/0'"), ({"versions": {}}, "None")):
            with self.subTest(doc=doc):
                self.assertEqual(self.reasons(doc), [("manifest.published_kind", "/kind", {"found": shown})])
        for doc in ([], None):
            with self.subTest(doc=doc):
                self.assertEqual(self.reasons(doc), [("manifest.published_object", "", {})])

    def test_versions_not_an_object_says_so(self):
        self.assertEqual(self.reasons({"kind": "gmod.published/0", "versions": []}),
                         [("manifest.published_versions", "/versions", {})])

    def test_valid_document_gets_the_version(self):
        dump(self.root / "published.json", {"kind": "gmod.published/0", "versions": {}})
        self.assertEqual(publish_version(self.root, "9.9.9"), [])
        self.assertIn("9.9.9", json.loads((self.root / "published.json").read_text())["versions"])


class ForeignPublishedKindTest(TempCatalog):
    """H18, point 5: `check_published` and `check_additions_only` refuse a `published.json` of another `kind`, as `publish_version` does."""
    DOCS = (({"kind": "other/0", "versions": {}}, "/kind", "manifest.published_kind", {"found": "'other/0'"}),
            ({"versions": {}}, "/kind", "manifest.published_kind", {"found": "None"}),
            ([], "", "manifest.published_object", {}), (None, "", "manifest.published_object", {}))

    def test_check_published(self):
        for doc, _, code, params in self.DOCS:
            with self.subTest(doc=doc):
                dump(self.root / "published.json", doc)
                self.assertEqual(self.codes(), [(code, params)])

    def test_check_additions_only(self):
        for doc, pointer, code, params in self.DOCS:
            with self.subTest(doc=doc):
                dump(self.root / "published.json", doc)
                found = check_additions_only(self.root, {"kind": "gmod.published/0", "versions": {}})
                self.assertEqual([(p.file, p.pointer, p.code, p.params) for p in found], [("published.json", pointer, code, params)])


if __name__ == "__main__":
    unittest.main()
