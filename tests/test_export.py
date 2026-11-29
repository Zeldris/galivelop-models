"""H7: `python3 -m gmod.export` and the consumer's vendor check (docs/tasks/H7.md)."""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from gmod import write_manifest
from gmod.catalog import validate_document
from gmod.export import main, project_version

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("check_vendor", ROOT / "tests" / "fixtures" / "consumer" / "check_vendor.py")
check_vendor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_vendor)
VERSION = project_version(ROOT / "pyproject.toml")


def run(argv, repo=ROOT):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        code = main(argv, repo)
    return code, err.getvalue()


class ExportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.dest = self.tmp / "out"

    def test_catalog_only(self):
        self.assertEqual(run([str(self.dest)]), (0, ""))
        self.assertEqual(check_vendor.check(self.dest), [])
        vendor = json.loads((self.dest / "VENDOR.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_document(vendor, "gmod.vendor/0"), [])
        self.assertEqual(vendor["version"], VERSION)
        self.assertEqual(vendor["source"]["repo"], "galivelop-models")
        self.assertIn("catalog/manifest.json", vendor["files"])
        self.assertIn("catalog/licenses.json", vendor["files"])
        self.assertFalse(any(k.startswith(("gmod/", "gart/")) for k in vendor["files"]))
        self.assertFalse((self.dest / "catalog" / "published.json").exists())

    def test_with_code(self):
        self.assertEqual(run([str(self.dest), "--with-code"])[0], 0)
        self.assertEqual(check_vendor.check(self.dest), [])
        files = json.loads((self.dest / "VENDOR.json").read_text(encoding="utf-8"))["files"]
        for rel in ("gmod/__init__.py", "gmod/manifest.py", "gmod/schemas/gmod.manifest.0.json", "gart/canon.py", "gart/VENDOR.json"):
            self.assertIn(rel, files)
        self.assertFalse(any("__pycache__" in k for k in files))
        for rel in ("gmod/cli.py", "gmod/locales/es.json", "gmod/locales/en.json"):
            self.assertIn(rel, files)
            self.assertTrue((self.dest / rel).is_file())
        self.assertEqual((self.dest / "gmod/locales/es.json").read_bytes(), (ROOT / "gmod/locales/es.json").read_bytes())

    def test_catalog_parameter_is_the_one_exported(self):
        repo = self.tmp / "r"
        shutil.copytree(ROOT / "catalog", repo / "mycat")
        shutil.copy(ROOT / "pyproject.toml", repo / "pyproject.toml")
        write_manifest(repo / "mycat", VERSION)
        (repo / "mycat" / "licenses.json").write_text("{}\n", encoding="utf-8")  # stale: invalid
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = main([str(self.dest)], ROOT, repo / "mycat")
        self.assertEqual(code, 1)
        self.assertIn("manifest.stale", err.getvalue())
        self.assertFalse(self.dest.exists())

    def test_check_names_edited_added_and_deleted_files(self):
        run([str(self.dest)])
        (self.dest / "catalog" / "licenses.json").write_text("{}\n", encoding="utf-8")
        (self.dest / "catalog" / "extra.json").write_text("{}\n", encoding="utf-8")
        (self.dest / "catalog" / "machines" / "gpu-12gb.json").unlink()
        found = check_vendor.check(self.dest)
        self.assertIn("catalog/licenses.json: changed", found)
        self.assertIn("catalog/extra.json: not in VENDOR.json", found)
        self.assertIn("catalog/machines/gpu-12gb.json: missing", found)

    def test_check_detects_a_wrong_digest(self):
        run([str(self.dest)])
        path = self.dest / "VENDOR.json"
        vendor = json.loads(path.read_text(encoding="utf-8"))
        vendor["digest"] = "sha256:" + "0" * 64
        path.write_text(json.dumps(vendor), encoding="utf-8")
        self.assertEqual(check_vendor.check(self.dest), ["VENDOR.json: digest does not match catalog/manifest.json"])

    def test_check_compares_the_files_with_the_manifest(self):
        """An edited file with VENDOR.json rewritten to match still disagrees with catalog/manifest.json."""
        run([str(self.dest)])
        edited = self.dest / "catalog" / "licenses.json"
        edited.write_text("{}\n", encoding="utf-8")
        path = self.dest / "VENDOR.json"
        vendor = json.loads(path.read_text(encoding="utf-8"))
        vendor["files"]["catalog/licenses.json"] = check_vendor.file_hash(edited)
        path.write_text(json.dumps(vendor), encoding="utf-8")
        self.assertEqual(check_vendor.check(self.dest), ["catalog/licenses.json: does not match catalog/manifest.json"])

    def test_check_reports_a_deleted_file_even_if_vendor_is_rewritten(self):
        run([str(self.dest)])
        (self.dest / "catalog" / "licenses.json").unlink()
        path = self.dest / "VENDOR.json"
        vendor = json.loads(path.read_text(encoding="utf-8"))
        del vendor["files"]["catalog/licenses.json"]
        path.write_text(json.dumps(vendor), encoding="utf-8")
        self.assertEqual(check_vendor.check(self.dest), ["catalog/licenses.json: listed in catalog/manifest.json but missing"])

    def test_check_reports_an_added_file_even_if_vendor_is_rewritten(self):
        run([str(self.dest)])
        extra = self.dest / "catalog" / "extra.json"
        extra.write_text("{}\n", encoding="utf-8")
        path = self.dest / "VENDOR.json"
        vendor = json.loads(path.read_text(encoding="utf-8"))
        vendor["files"]["catalog/extra.json"] = check_vendor.file_hash(extra)
        path.write_text(json.dumps(vendor), encoding="utf-8")
        self.assertEqual(check_vendor.check(self.dest), ["catalog/extra.json: not in catalog/manifest.json"])

    def test_dest_not_empty(self):
        self.dest.mkdir()
        (self.dest / "keep.txt").write_text("x", encoding="utf-8")
        code, err = run([str(self.dest)])
        self.assertEqual(code, 2)
        self.assertIn("export.dest_not_empty", err)
        self.assertEqual([p.name for p in self.dest.iterdir()], ["keep.txt"])

    def test_empty_dest_is_fine(self):
        self.dest.mkdir()
        self.assertEqual(run([str(self.dest)])[0], 0)

    def test_stale_manifest_exports_nothing(self):
        repo = self.tmp / "repo"
        shutil.copytree(ROOT / "catalog", repo / "catalog")
        shutil.copy(ROOT / "pyproject.toml", repo / "pyproject.toml")
        write_manifest(repo / "catalog", VERSION)
        (repo / "catalog" / "licenses.json").write_text("{}\n", encoding="utf-8")
        code, err = run([str(self.dest)], repo)
        self.assertEqual(code, 1)
        self.assertIn("manifest.stale", err)
        self.assertIn('"changed": ["licenses.json"]', err)
        self.assertFalse(self.dest.exists())

    @unittest.skipUnless(hasattr(os, "symlink"), "no symlinks")
    def test_symlink_in_the_catalog_exports_nothing(self):
        repo = self.tmp / "repo"
        shutil.copytree(ROOT / "catalog", repo / "catalog")
        shutil.copy(ROOT / "pyproject.toml", repo / "pyproject.toml")
        write_manifest(repo / "catalog", VERSION)
        outside = self.tmp / "outside.json"
        outside.write_text("{}\n", encoding="utf-8")
        try:
            os.symlink(outside, repo / "catalog" / "linked.json")
        except OSError:
            self.skipTest("cannot create symlinks")
        code, err = run([str(self.dest)], repo)
        self.assertEqual(code, 1)
        self.assertIn("manifest.symlink", err)
        self.assertIn('{"path": "linked.json"}', err)
        self.assertFalse(self.dest.exists())

    def test_import_from_the_export_loads_the_exported_catalog(self):
        self.assertEqual(run([str(self.dest), "--with-code"])[0], 0)
        code = ("import gmod, sys; from pathlib import Path\n"
                "assert Path(gmod.__file__).resolve().is_relative_to(Path(sys.argv[1]).resolve()), gmod.__file__\n"
                "print(len(gmod.load_catalog(Path(sys.argv[1]) / 'catalog').models))")
        out = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(self.dest)!r})\n" + code, str(self.dest)],
                             capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), "15")

    def test_project_version_reads_the_project_table(self):
        path = self.tmp / "pyproject.toml"
        path.write_text('[tool.x]\nversion = "9.9.9"\n[project]\nname = "a"\nversion = "1.2.3"\n', encoding="utf-8")
        self.assertEqual(project_version(path), "1.2.3")


if __name__ == "__main__":
    unittest.main()
