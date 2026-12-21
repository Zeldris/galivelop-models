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
from unittest import mock

from gmod import export as export_mod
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
        self.assertIn("catalog/stores.json", vendor["files"])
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

    def test_vendor_version_pattern_ends_in_a_dollar(self):
        run([str(self.dest)])
        vendor = json.loads((self.dest / "VENDOR.json").read_text(encoding="utf-8"))
        vendor["version"] = "1.2.3-rc1"
        self.assertEqual([(p, c) for p, c, _ in validate_document(vendor, "gmod.vendor/0")], [("/version", "pattern")])

    def test_destination_inside_the_catalog_does_not_dirty_it(self):
        repo = self.tmp / "r"
        shutil.copytree(ROOT / "catalog", repo / "catalog")
        shutil.copy(ROOT / "pyproject.toml", repo / "pyproject.toml")
        before = (repo / "catalog" / "manifest.json").read_bytes()
        for dest in (repo / "catalog" / "out", repo / "catalog" / "models" / "out"):
            self.assertEqual(run([str(dest)], repo), (0, ""))
        self.assertEqual(run([str(self.tmp / "again")], repo), (0, ""))
        self.assertEqual((repo / "catalog" / "manifest.json").read_bytes(), before)
        self.assertEqual(export_mod.check_published(repo / "catalog", VERSION), [])

    def test_check_gives_a_stable_message_for_malformed_vendor(self):
        run([str(self.dest)])
        path = self.dest / "VENDOR.json"
        good = json.loads(path.read_text(encoding="utf-8"))
        for doc, expected in (([], "VENDOR.json: not an object"), ("x", "VENDOR.json: not an object"),
                              ({**good, "files": []}, "VENDOR.json: files is not an object of strings"),
                              ({**good, "files": {"a": 1}}, "VENDOR.json: files is not an object of strings")):
            path.write_text(json.dumps(doc), encoding="utf-8")
            self.assertEqual(check_vendor.check(self.dest), [expected])

    def test_check_gives_a_stable_message_for_malformed_manifest_files(self):
        run([str(self.dest)])
        (self.dest / "catalog" / "manifest.json").write_text(json.dumps({"files": []}), encoding="utf-8")
        self.assertEqual(check_vendor.check(self.dest)[-1], "catalog/manifest.json: files is not an object")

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


GIT_ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(cwd, *args):
    cmd = ["git", "-c", "user.name=t", "-c", "user.email=t", "-c", "commit.gpgsign=false", *args]
    return subprocess.run(cmd, cwd=cwd, env=GIT_ENV, capture_output=True, text=True, check=True).stdout.strip()


def make_repo(path):
    """A minimal exportable repo (catalog with a fresh manifest and a pyproject.toml), without git."""
    shutil.copytree(ROOT / "catalog", path / "catalog")
    shutil.copy(ROOT / "pyproject.toml", path / "pyproject.toml")
    write_manifest(path / "catalog", VERSION)
    return path


def failing_after(real, count, exc):
    """`real` for the first `count` calls, then `exc`."""
    calls = []

    def side_effect(*args, **kwargs):
        calls.append(args)
        if len(calls) > count:
            raise exc
        return real(*args, **kwargs)
    return side_effect


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.dest = self.tmp / "out"

    def failure(self, dest, repo=ROOT, **kwargs):
        with self.assertRaises(export_mod.ExportError) as caught:
            export_mod.export_catalog(dest, repo, **kwargs)
        return caught.exception

    def tree(self):
        return sorted(p.relative_to(self.tmp).as_posix() for p in self.tmp.rglob("*"))

    def assert_exports(self, dest):
        self.assertEqual(run([str(dest)]), (0, ""))
        self.assertEqual(check_vendor.check(Path(dest)), [])


class CodesTest(Base):
    def test_success_returns_none_and_prints_nothing(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertIsNone(export_mod.export_catalog(self.dest, ROOT))
        self.assertEqual((out.getvalue(), err.getvalue()), ("", ""))
        self.assertEqual(check_vendor.check(self.dest), [])

    def test_missing_pyproject_is_no_repo(self):
        repo = self.tmp / "bare"
        repo.mkdir()
        error = self.failure(self.dest, repo)
        self.assertEqual((error.code, error.params, error.status), ("export.no_repo", {"path": str(repo)}, 1))
        self.assertEqual(run([str(self.dest)], repo), (1, f'export.no_repo {{"path": "{repo}"}}\n'))
        self.assertFalse(self.dest.exists())

    def test_unreadable_pyproject_is_no_repo(self):
        repo = self.tmp / "bare"
        (repo / "pyproject.toml").mkdir(parents=True)  # reading a directory raises OSError
        self.assertEqual(self.failure(self.dest, repo).code, "export.no_repo")
        (repo / "pyproject.toml").rmdir()
        (repo / "pyproject.toml").write_bytes(b"[project]\n\xff\n")
        error = self.failure(self.dest, repo)
        self.assertEqual((error.code, error.params), ("export.no_repo", {"path": str(repo)}))

    def test_pyproject_without_version_is_no_version(self):
        repo = self.tmp / "bare"
        repo.mkdir()
        path = repo / "pyproject.toml"
        path.write_text('[project]\nname = "a"\n', encoding="utf-8")
        error = self.failure(self.dest, repo)
        self.assertEqual((error.code, error.params, error.status), ("export.no_version", {"path": str(path)}, 1))
        self.assertEqual(run([str(self.dest)], repo), (1, f'export.no_version {{"path": "{path}"}}\n'))

    def test_project_version_accepts_a_trailing_comment(self):
        path = self.tmp / "pyproject.toml"
        path.write_text('[project]\nversion = "1.2.3"  # note "x"\n', encoding="utf-8")
        self.assertEqual(export_mod.project_version(path), "1.2.3")
        path.write_text('[project]\nversion = "1.2.3" junk\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "export.no_version"):
            export_mod.project_version(path)

    def test_full_dest_and_file_dest_are_dest_not_empty(self):
        self.dest.mkdir()
        (self.dest / "keep.txt").write_text("x", encoding="utf-8")
        for dest in (self.dest, self.dest / "keep.txt"):
            error = self.failure(dest)
            self.assertEqual((error.code, error.params, error.status), ("export.dest_not_empty", {"dest": str(dest)}, 2))
        self.assertEqual(self.tree(), ["out", "out/keep.txt"])

    @unittest.skipUnless(hasattr(os, "symlink"), "no symlinks")
    def test_broken_symlink_dest_is_dest_not_empty(self):
        os.symlink(self.tmp / "nowhere", self.dest)
        self.assertEqual(self.failure(self.dest).code, "export.dest_not_empty")
        self.assertEqual(self.tree(), ["out"])

    def test_catalog_problems_are_carried_with_status_1(self):
        repo = make_repo(self.tmp / "repo")
        (repo / "catalog" / "licenses.json").write_text("{}\n", encoding="utf-8")
        error = self.failure(self.dest, repo)
        self.assertIn("manifest.stale", [p.code for p in error.problems])
        self.assertEqual((error.code, error.status), (None, 1))

    def test_vendor_invalid_leaves_nothing(self):
        found = [("/version", "schema.pattern", {"pattern": "x"})]
        with mock.patch("gmod.export.validate_document", return_value=found):
            error = self.failure(self.dest)
            code, err = run([str(self.dest)])
        self.assertEqual((error.code, error.status), ("export.vendor_invalid", 1))
        self.assertEqual(error.params, {"errors": [["/version", "schema.pattern", {"pattern": "x"}]]})
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith('export.vendor_invalid {"errors": [["/version"'), err)
        self.assertEqual(self.tree(), [])
        self.assert_exports(self.dest)


class NoHalfCopyTest(Base):
    def break_copy(self, dest, exc=OSError("disk full")):
        return mock.patch.object(Path, "write_bytes", autospec=True,
                                 side_effect=failing_after(Path.write_bytes, 3, exc))

    def test_oserror_with_missing_dest_leaves_nothing_and_retry_works(self):
        dest = self.tmp / "a" / "b" / "out"
        with self.break_copy(dest):
            error = self.failure(dest)
        self.assertEqual((error.code, error.params, error.status),
                         ("export.copy_failed", {"dest": str(dest), "error": "disk full"}, 1))
        self.assertEqual(self.tree(), [])
        self.assert_exports(dest)
        self.assertEqual(sorted(p.name for p in dest.parent.iterdir()), ["out"])

    def test_oserror_with_empty_dest_leaves_it_empty_and_retry_works(self):
        self.dest.mkdir()
        with self.break_copy(self.dest):
            code, err = run([str(self.dest)])
        self.assertEqual(code, 1)
        self.assertEqual(err, f'export.copy_failed {{"dest": "{self.dest}", "error": "disk full"}}\n')
        self.assertEqual(self.tree(), ["out"])
        self.assert_exports(self.dest)
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["VENDOR.json", "catalog"])

    def test_oserror_reading_a_source_is_catalog_unreadable(self):
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError("denied")):
            error = self.failure(self.dest)
        self.assertEqual((error.code, error.params), ("export.catalog_unreadable", {"catalog": str(ROOT / "catalog"), "error": "denied"}))
        self.assertEqual(self.tree(), [])

    def test_interrupted_copy_leaves_nothing(self):
        for existing in (False, True):
            with self.subTest(existing=existing):
                if existing:
                    self.dest.mkdir()
                with self.break_copy(self.dest, KeyboardInterrupt()), self.assertRaises(KeyboardInterrupt):
                    export_mod.export_catalog(self.dest, ROOT)
                self.assertEqual(self.tree(), ["out"] if existing else [])

    def test_failed_or_interrupted_move_into_an_empty_dest_takes_back_what_moved(self):
        self.dest.mkdir()
        moved = []

        def rename(src, dst):
            moved.append(Path(dst).name)
            if len(moved) == 3:  # VENDOR.json, the last of catalog, gart, gmod and itself, is still to come
                raise KeyboardInterrupt
            os.replace(src, dst)

        with mock.patch("os.rename", side_effect=rename), self.assertRaises(KeyboardInterrupt):
            export_mod.export_catalog(self.dest, ROOT, with_code=True)
        self.assertEqual(self.tree(), ["out"])
        with mock.patch("os.rename", side_effect=failing_after(os.rename, 3, OSError("no move"))):
            error = self.failure(self.dest, with_code=True)
        self.assertEqual((error.code, error.params["error"]), ("export.copy_failed", "no move"))
        self.assertEqual(self.tree(), ["out"])

    def test_vendor_json_is_moved_last(self):
        self.dest.mkdir()
        moved = []

        def rename(src, dst):
            moved.append(Path(dst).name)
            os.replace(src, dst)

        with mock.patch("os.rename", side_effect=rename):
            export_mod.export_catalog(self.dest, ROOT, with_code=True)
        self.assertEqual(moved, ["catalog", "gart", "gmod", "VENDOR.json"])
        self.assertEqual(check_vendor.check(self.dest), [])

    def test_interrupted_rename_of_a_new_dest_leaves_nothing(self):
        def rename(src, dst):
            os.replace(src, dst)
            raise KeyboardInterrupt

        with mock.patch("os.rename", side_effect=rename), self.assertRaises(KeyboardInterrupt):
            export_mod.export_catalog(self.dest, ROOT)
        self.assertEqual(self.tree(), [])

    def check_inside(self, arg, real):
        """`arg` names the empty directory `real`: it is filled, not replaced, and a failure leaves it empty."""
        before = real.stat().st_ino
        with self.break_copy(real):
            self.assertEqual(self.failure(arg).code, "export.copy_failed")
        self.assertEqual(list(real.iterdir()), [])
        export_mod.export_catalog(arg, ROOT)
        self.assertEqual(real.stat().st_ino, before)
        self.assertEqual(sorted(p.name for p in real.iterdir()), ["VENDOR.json", "catalog"])
        self.assertEqual(check_vendor.check(real), [])

    def test_dot_dest(self):
        self.dest.mkdir()
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.dest)
        self.check_inside(".", self.dest)

    @unittest.skipUnless(hasattr(os, "symlink"), "no symlinks")
    def test_symlink_to_an_empty_dir(self):
        self.dest.mkdir()
        link = self.tmp / "link"
        os.symlink(self.dest, link)
        self.check_inside(link, self.dest)
        self.assertTrue(link.is_symlink())

    @unittest.skipUnless(os.name == "posix", "POSIX permissions")
    def test_new_dest_follows_the_umask(self):
        old = os.umask(0o027)
        self.addCleanup(os.umask, old)
        export_mod.export_catalog(self.dest, ROOT)
        self.assertEqual(self.dest.stat().st_mode & 0o777, 0o750)


@unittest.skipUnless(shutil.which("git"), "no git")
class SourceCommitTest(Base):
    def setUp(self):
        super().setUp()
        self.repo = make_repo(self.tmp / "repo")

    def init(self, root):
        git(root, "init", "-q")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "x")
        return git(root, "rev-parse", "--short", "HEAD")

    def commit_of(self, dest, repo=None):
        export_mod.export_catalog(dest, repo or self.repo)
        return json.loads((dest / "VENDOR.json").read_text(encoding="utf-8"))["source"]["commit"]

    def test_clean_tree_and_dest_inside_the_repo(self):
        head = self.init(self.repo)
        self.assertEqual(self.commit_of(self.dest), head)
        self.assertEqual(self.commit_of(self.repo / "vendored"), head)

    def test_untracked_file_marks_dirty(self):
        head = self.init(self.repo)
        git(self.repo, "config", "status.showUntrackedFiles", "no")
        (self.repo / "new.txt").write_text("x", encoding="utf-8")
        self.assertEqual(self.commit_of(self.dest), head + "-dirty")

    def test_modified_file_marks_dirty(self):
        head = self.init(self.repo)
        with open(self.repo / "pyproject.toml", "a", encoding="utf-8") as fh:
            fh.write("# edited\n")
        self.assertEqual(self.commit_of(self.dest), head + "-dirty")

    def test_without_git_is_unknown(self):
        with mock.patch.dict("os.environ", {"GIT_CEILING_DIRECTORIES": str(self.tmp)}):
            self.assertEqual(self.commit_of(self.dest), "unknown")
        with mock.patch("gmod.export.subprocess.run", side_effect=FileNotFoundError("git")):
            self.assertEqual(self.commit_of(self.tmp / "out2"), "unknown")

    def test_repo_inside_another_repo_is_unknown(self):
        self.init(self.tmp)
        self.assertEqual(self.commit_of(self.dest), "unknown")

    def test_failing_status_is_unknown(self):
        self.init(self.repo)
        (self.repo / ".git" / "index").write_bytes(b"broken")
        self.assertEqual(self.commit_of(self.dest), "unknown")

    def test_git_variables_of_a_hook_do_not_pick_another_repo(self):
        head = self.init(self.repo)
        other = make_repo(self.tmp / "other")
        (other / "more.txt").write_text("x", encoding="utf-8")
        self.init(other)
        with mock.patch.dict("os.environ", {"GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other)}):
            self.assertEqual(self.commit_of(self.dest), head)


class StaleTempTest(Base):
    """H15, point 1: a temporary left by a killed export is named, not reported as a plain non-empty destination."""
    NAME = ".gmod-export-0123456789abcdef"

    def test_dest_with_only_a_leftover_temp_names_it(self):
        self.dest.mkdir()
        (self.dest / self.NAME).mkdir()
        (self.dest / self.NAME / "half").write_text("x")
        error = self.failure(self.dest)
        self.assertEqual((error.code, error.status), ("export.stale_temp", 2))
        self.assertEqual(error.params, {"dest": str(self.dest), "temps": [self.NAME]})
        code, err = run([str(self.dest)])
        self.assertEqual(code, 2)
        self.assertEqual(err, f'export.stale_temp {{"dest": "{self.dest}", "temps": ["{self.NAME}"]}}\n')
        self.assertTrue((self.dest / self.NAME / "half").exists())  # named, not deleted

    def test_after_deleting_the_named_temp_the_retry_works(self):
        self.dest.mkdir()
        (self.dest / self.NAME).mkdir()
        shutil.rmtree(self.dest / self.NAME)
        self.assert_exports(self.dest)

    def test_dest_with_a_temp_and_other_files_still_names_the_temp(self):
        self.dest.mkdir()
        (self.dest / self.NAME).mkdir()
        (self.dest / "catalog").mkdir()  # moved out before a SIGKILL
        error = self.failure(self.dest)
        self.assertEqual((error.code, error.params, error.status),
                         ("export.stale_temp", {"dest": str(self.dest), "temps": [self.NAME]}, 2))

    def test_dest_with_other_files_and_no_temp_is_not_empty(self):
        self.dest.mkdir()
        (self.dest / "mine.txt").write_text("x")
        error = self.failure(self.dest)
        self.assertEqual((error.code, error.params, error.status),
                         ("export.dest_not_empty", {"dest": str(self.dest)}, 2))

    def test_a_similar_name_is_not_a_temp(self):
        self.dest.mkdir()
        (self.dest / ".gmod-export-mine").mkdir()
        self.assertEqual(self.failure(self.dest).code, "export.dest_not_empty")

    def test_a_leftover_sibling_does_not_block_a_new_dest(self):
        (self.tmp / self.NAME).mkdir()
        self.assert_exports(self.dest)


class UndoFailureTest(Base):
    """H15, point 2: a failing removal while undoing neither cuts the cleanup nor masks the original error."""

    def move_then_fail(self):
        calls = []

        def rename(src, dst):
            calls.append(dst)
            os.replace(src, dst)
            if len(calls) == 2:  # catalog and VENDOR.json are in dest
                raise OSError("move failed")
        return rename

    def test_failing_unlink_is_reported_and_the_rest_is_cleaned(self):
        self.dest.mkdir()
        with mock.patch("os.rename", side_effect=self.move_then_fail()), \
                mock.patch.object(Path, "unlink", side_effect=OSError("busy")):
            error = self.failure(self.dest)
        self.assertEqual((error.code, error.status), ("export.cleanup_failed", 1))
        self.assertEqual(error.params, {"dest": str(self.dest), "left": [str(self.dest / "VENDOR.json")],
                                        "error": "move failed"})
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["VENDOR.json"])  # catalog and temp are gone
        self.assertIsInstance(error.__cause__, OSError)

    def test_cleanup_failed_is_presented(self):
        self.dest.mkdir()
        with mock.patch("os.rename", side_effect=self.move_then_fail()), \
                mock.patch.object(Path, "unlink", side_effect=OSError("busy")):
            code, err = run([str(self.dest)])
        self.assertEqual(code, 1)
        self.assertEqual(err, 'export.cleanup_failed {"dest": "%s", "error": "move failed", "left": ["%s"]}\n'
                         % (self.dest, self.dest / "VENDOR.json"))

    def test_an_original_export_error_keeps_its_code_and_the_leftovers_go_to_stderr(self):
        found = [["/version", "schema.pattern", {"pattern": "x"}]]
        err = io.StringIO()
        with mock.patch("gmod.export.validate_document", return_value=found), \
                mock.patch("gmod.export._undo", return_value=["/left/over"]), contextlib.redirect_stderr(err):
            error = self.failure(self.dest)
        self.assertEqual((error.code, error.params, error.status), ("export.vendor_invalid", {"errors": found}, 1))
        self.assertEqual(err.getvalue(), 'export.cleanup_failed {"dest": "%s", "left": ["/left/over"]}\n' % self.dest)

    def test_the_stderr_leftovers_name_the_destination_as_given(self):
        shown = f"{self.dest}/"  # `Path` drops the trailing slash: `str(dest)` would differ
        err = io.StringIO()
        with mock.patch("gmod.export.validate_document", return_value=[["/version", "schema.pattern", {}]]), \
                mock.patch("gmod.export._undo", return_value=["/left/over"]), contextlib.redirect_stderr(err):
            self.failure(shown)
        self.assertEqual(err.getvalue(), 'export.cleanup_failed {"dest": "%s", "left": ["/left/over"]}\n' % shown)

    def test_rmtree_that_cannot_delete_is_reported_not_silenced(self):
        def rmtree(path, onerror=None, **_):
            onerror(os.unlink, os.path.join(path, "stuck"), (OSError, OSError("x"), None))

        with mock.patch.object(Path, "write_bytes", autospec=True,
                               side_effect=failing_after(Path.write_bytes, 1, OSError("disk full"))), \
                mock.patch("shutil.rmtree", side_effect=rmtree):
            error = self.failure(self.dest)
        self.assertEqual(error.code, "export.cleanup_failed")
        self.assertEqual(error.params["error"], "disk full")
        self.assertEqual(len(error.params["left"]), 2)  # the stuck entry and the temporary that stayed
        self.assertTrue(error.params["left"][0].startswith(str(self.tmp / ".gmod-export-")))

    def test_interruption_with_a_failing_unlink_is_kept_and_leftovers_go_to_stderr(self):
        self.dest.mkdir()

        def rename(src, dst):
            os.replace(src, dst)
            if Path(dst).name == "VENDOR.json":
                raise KeyboardInterrupt

        err = io.StringIO()
        with mock.patch("os.rename", side_effect=rename), mock.patch.object(Path, "unlink", side_effect=OSError("busy")), \
                contextlib.redirect_stderr(err), self.assertRaises(KeyboardInterrupt):
            export_mod.export_catalog(self.dest, ROOT)
        self.assertEqual(err.getvalue(), 'export.cleanup_failed {"dest": "%s", "left": ["%s"]}\n'
                         % (self.dest, self.dest / "VENDOR.json"))
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["VENDOR.json"])


    def test_cleanup_failed_error_names_the_destination_as_given(self):
        """H19, point 4: the `ExportError` carries `shown`, like stderr."""
        self.dest.mkdir()
        shown = f"{self.dest}/"  # `Path` drops the trailing slash: `str(dest)` would differ
        with mock.patch("os.rename", side_effect=self.move_then_fail()), \
                mock.patch.object(Path, "unlink", side_effect=OSError("busy")):
            error = self.failure(shown)
        self.assertEqual((error.code, error.params), ("export.cleanup_failed", {
            "dest": shown, "left": [str(self.dest / "VENDOR.json")], "error": "move failed"}))

    def interrupted_undo(self, undo_fails):
        """Run an export that fails writing, with `undo_fails` interrupting the undoing; the stderr JSON."""
        err = io.StringIO()
        with mock.patch.object(Path, "write_bytes", autospec=True,
                               side_effect=failing_after(Path.write_bytes, 1, OSError("disk full"))), \
                undo_fails, contextlib.redirect_stderr(err), self.assertRaises(KeyboardInterrupt):
            export_mod.export_catalog(self.dest, ROOT)
        name, _, rest = err.getvalue().partition(" ")
        self.assertEqual(name, "export.cleanup_failed")
        return json.loads(rest)

    def test_an_interruption_while_undoing_still_names_what_is_left(self):
        """H19, point 1: the interruption wins, but what the undoing did not reach is reported."""
        report = self.interrupted_undo(mock.patch("shutil.rmtree", side_effect=KeyboardInterrupt))
        self.assertEqual(report["dest"], str(self.dest))
        self.assertEqual(len(report["left"]), 1)
        self.assertTrue(report["left"][0].startswith(str(self.tmp / ".gmod-export-")))
        self.assertTrue(os.path.lexists(report["left"][0]))

    def test_an_interruption_while_undoing_a_move_into_an_empty_dest_names_the_moved_and_the_temporary(self):
        self.dest.mkdir()

        def rename(src, dst):
            os.replace(src, dst)
            if Path(dst).name == "VENDOR.json":
                raise OSError("move failed")

        err = io.StringIO()
        with mock.patch("os.rename", side_effect=rename), mock.patch.object(Path, "unlink", side_effect=KeyboardInterrupt), \
                contextlib.redirect_stderr(err), self.assertRaises(KeyboardInterrupt):
            export_mod.export_catalog(self.dest, ROOT)
        left = json.loads(err.getvalue().partition(" ")[2])["left"]
        self.assertEqual(len(left), 2)  # `catalog` was removed before the interruption
        self.assertTrue(left[0].startswith(str(self.dest / ".gmod-export-")))
        self.assertEqual(left[1], str(self.dest / "VENDOR.json"))


class UnreadableCatalogTest(Base):
    """H15, point 3: only the copy is `export.copy_failed`; reading the catalog or the destination has its own code."""

    def check_catalog(self, target):
        with mock.patch(target, side_effect=OSError("denied")):
            error = self.failure(self.dest)
        self.assertEqual((error.code, error.status), ("export.catalog_unreadable", 1))
        self.assertEqual(error.params, {"catalog": str(ROOT / "catalog"), "error": "denied"})
        self.assertEqual(self.tree(), [])

    def test_validate_catalog(self):
        self.check_catalog("gmod.export.validate_catalog")

    def test_check_published(self):
        self.check_catalog("gmod.export.check_published")

    def test_sources(self):
        self.check_catalog("gmod.export._sources")

    def test_presented_with_its_own_text(self):
        with mock.patch("gmod.export.validate_catalog", side_effect=OSError("denied")):
            code, err = run([str(self.dest)])
        self.assertEqual(code, 1)
        self.assertEqual(err, 'export.catalog_unreadable {"catalog": "%s", "error": "denied"}\n' % (ROOT / "catalog"))

    def test_unreadable_dest(self):
        self.dest.mkdir()
        real = Path.iterdir

        def iterdir(path):
            if path == self.dest:
                raise PermissionError("no listing")
            return real(path)

        with mock.patch.object(Path, "iterdir", autospec=True, side_effect=iterdir):
            error = self.failure(self.dest)
        self.assertEqual((error.code, error.params, error.status),
                         ("export.dest_unreadable", {"dest": str(self.dest), "error": "no listing"}, 1))

    def test_a_copy_failure_is_still_copy_failed(self):
        with mock.patch.object(Path, "write_bytes", side_effect=PermissionError("denied")):
            error = self.failure(self.dest)
        self.assertEqual((error.code, error.params), ("export.copy_failed", {"dest": str(self.dest), "error": "denied"}))

    def test_an_unreadable_code_file_is_named_not_the_catalog(self):
        """H19, point 5: with `--with-code`, a code file that cannot be read has its own code, naming the file."""
        real = Path.read_bytes
        code_file = Path(export_mod.gmod.__file__).resolve().parent / "cli.py"

        def read_bytes(path):
            if path == code_file:
                raise PermissionError("denied")
            return real(path)

        with mock.patch.object(Path, "read_bytes", autospec=True, side_effect=read_bytes):
            error = self.failure(self.dest, with_code=True)
        self.assertEqual((error.code, error.params, error.status),
                         ("export.code_unreadable", {"file": str(code_file), "error": "denied"}, 1))
        self.assertEqual(self.tree(), [])

    def test_unreadable_manifest_is_catalog_unreadable(self):
        real = Path.read_text

        def read_text(path, *a, **k):
            if path == ROOT / "catalog" / "manifest.json":
                raise PermissionError("denied")
            return real(path, *a, **k)

        with mock.patch("gmod.export.validate_catalog", return_value=[]), mock.patch("gmod.export.check_published", return_value=[]), \
                mock.patch.object(Path, "read_text", autospec=True, side_effect=read_text):
            error = self.failure(self.dest)
        self.assertEqual((error.code, error.params), ("export.catalog_unreadable", {"catalog": str(ROOT / "catalog"), "error": "denied"}))


if __name__ == "__main__":
    unittest.main()
