"""scripts/bump_version.py: one step for pyproject, CHANGELOG and the catalog manifest (retro 0.4.0, P1)."""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import bump_version  # noqa: E402

from gmod.export import project_version  # noqa: E402
from gmod.catalog import validate_catalog  # noqa: E402
from gmod.manifest import check_published  # noqa: E402

CHANGELOG = "# Changelog\n\n## [Unreleased]\n\n## [0.4.0] - 2026-12-20\n\nOld.\n"


class BumpVersionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        shutil.copytree(REPO / "catalog", self.root / "catalog")
        text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.current = project_version(REPO / "pyproject.toml")
        (self.root / "pyproject.toml").write_text(f'[project]\nname = "x"\nversion = "{self.current}"\n', encoding="utf-8")
        (self.root / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")

    def run_bump(self, *args):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = bump_version.main([*args, "--root", str(self.root)])
        return code, err.getvalue()

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def refuses(self, *args, reason):
        before = self.snapshot()
        code, err = self.run_bump(*args)
        self.assertEqual(code, 1)
        self.assertIn(reason, err)
        self.assertEqual(self.snapshot(), before)

    def test_happy_path(self):
        code, err = self.run_bump("9.8.7", "--date", "2030-01-02")
        self.assertEqual((code, err), (0, ""))
        self.assertIn('version = "9.8.7"', (self.root / "pyproject.toml").read_text(encoding="utf-8"))
        log = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("## [Unreleased]\n\n## [9.8.7] - 2030-01-02\n\n## [0.4.0]", log)
        catalog = self.root / "catalog"
        self.assertEqual(validate_catalog(catalog), [])
        self.assertEqual(check_published(catalog, "9.8.7"), [])
        published = json.loads((catalog / "published.json").read_text(encoding="utf-8"))["versions"]["9.8.7"]
        self.assertEqual(published, json.loads((catalog / "manifest.json").read_text(encoding="utf-8"))["digest"])

    def test_not_semver(self):
        self.refuses("1.2", reason="not a semver")

    def test_same_version(self):
        self.refuses(self.current, reason="already the current version")

    def test_older_version(self):
        self.refuses("0.1.0", reason="older than the current")

    def test_already_in_changelog(self):
        (self.root / "CHANGELOG.md").write_text(CHANGELOG + "\n## [9.8.7] - 2020-01-01\n", encoding="utf-8")
        self.refuses("9.8.7", reason="already has a `## [9.8.7]`")

    def test_already_published(self):
        path = self.root / "catalog" / "published.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["versions"]["9.8.7"] = "x"
        path.write_text(json.dumps(data), encoding="utf-8")
        self.refuses("9.8.7", reason="published.json already lists 9.8.7")

    def test_comment_kept(self):
        (self.root / "pyproject.toml").write_text(
            f'[tool.x]\nversion = "1"\n[project]\nversion = "{self.current}"  # x\n', encoding="utf-8")
        self.assertEqual(self.run_bump("9.8.7")[0], 0)
        self.assertEqual((self.root / "pyproject.toml").read_text(encoding="utf-8"),
                         '[tool.x]\nversion = "1"\n[project]\nversion = "9.8.7"  # x\n')

    def test_no_unreleased(self):
        (self.root / "CHANGELOG.md").write_text("# Changelog\n\n## [0.4.0] - 2026-12-20\n", encoding="utf-8")
        self.refuses("9.8.7", reason="no `## [Unreleased]` section")

    def test_invalid_catalog(self):
        (self.root / "catalog" / "licenses.json").write_text("not json", encoding="utf-8")
        self.refuses("9.8.7", reason="manifest publish failed")

    def test_bad_date(self):
        for bad in ("notadate", "2030-13-40", "20300102"):
            with self.subTest(bad=bad):
                self.refuses("9.8.7", "--date", bad, reason=f"'{bad}' is not a date")

    def test_unwritable_catalog(self):
        err_path = str(self.root / "catalog" / "manifest.json")
        with mock.patch("gmod.manifest.write_manifest", side_effect=PermissionError(13, "denied", err_path)):
            code, err = self.run_bump("9.8.7")
        self.assertEqual(code, 1)
        self.assertIn(f"bump_version: cannot write {err_path}", err)
        self.assertNotIn("Traceback", err)

    def test_failed_write_leaves_nothing_half_done(self):
        real = bump_version.os.replace

        def fail_on_changelog(src, dst):
            if Path(dst).name == "CHANGELOG.md":
                raise OSError(13, "Permission denied", str(dst))
            return real(src, dst)

        before = self.snapshot()
        with mock.patch.object(bump_version.os, "replace", side_effect=fail_on_changelog):
            code, err = self.run_bump("9.8.7", "--date", "2030-01-02")
        self.assertEqual(code, 1)
        self.assertIn("cannot write", err)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.run_bump("9.8.7", "--date", "2030-01-02"), (0, ""))

    def test_crlf_kept(self):
        (self.root / "pyproject.toml").write_bytes(f'[project]\r\nversion = "{self.current}"\r\n'.encode())
        (self.root / "CHANGELOG.md").write_bytes(CHANGELOG.replace("\n", "\r\n").encode())
        self.assertEqual(self.run_bump("9.8.7", "--date", "2030-01-02")[0], 0)
        self.assertEqual((self.root / "pyproject.toml").read_bytes(), b'[project]\r\nversion = "9.8.7"\r\n')
        log = (self.root / "CHANGELOG.md").read_bytes()
        self.assertIn(b"## [Unreleased]\r\n\r\n## [9.8.7] - 2030-01-02\r\n\r\n## [0.4.0]", log)
        self.assertNotIn(b"\n", log.replace(b"\r\n", b""))


if __name__ == "__main__":
    unittest.main()
