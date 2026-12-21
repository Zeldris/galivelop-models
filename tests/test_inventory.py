"""H23 step 2: `inventory` over `files` stores (criteria 2, library side, and 3). Every tree is a temporary one."""
import builtins
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import gmod
from gmod.catalog import Catalog, load_catalog
from gmod.inventory import Location

ROOT = Path(__file__).resolve().parent.parent
DIFFUSION = b"diffusion-weights"
TEXT = b"shared-text-encoder"
VAE = b"vae"


def _file(name, data, role="model"):
    return {"role": role, "name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "url": "u"}


def _catalog(candidates=({"os": ["linux"], "env": "MODELS"},), layout="files"):
    image = [_file("flux.gguf", DIFFUSION), _file("qwen.gguf", TEXT), _file("ae.safetensors", VAE)]
    other = [_file("z.gguf", b"z-image"), _file("qwen.gguf", TEXT)]
    models = (
        {"id": "flux", "variants": [{"id": "flux:gguf-q8_0", "files": image}]},
        {"id": "olm", "variants": [{"id": "olm:gguf-q4_0", "files": []}]},
        {"id": "z", "variants": [{"id": "z:gguf-q6_k", "files": other}]},
    )
    stores = ({"id": "app", "layout": layout, "candidates": list(candidates)},
              {"id": "second", "layout": "files", "candidates": [{"os": ["linux"], "env": "SECOND"}]})
    return Catalog(models, {}, {}, {}, stores)


class Tree(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(os.path.realpath(tmp.name))
        self.home = self.tmp / "home"
        self.home.mkdir()

    def write(self, rel, data):
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def full(self, store="store"):
        self.write(f"{store}/diffusion/flux.gguf", DIFFUSION)
        self.write(f"{store}/text/qwen.gguf", TEXT)
        self.write(f"{store}/vae/ae.safetensors", VAE)
        return str(self.tmp / store)

    def run_inventory(self, catalog=None, environ=None, **kw):
        environ = {"MODELS": str(self.tmp / "store")} if environ is None else environ
        kw.setdefault("system", "linux")
        return gmod.inventory(catalog or _catalog(), environ=environ, home=self.home, **kw)

    def locations(self, result, variant="flux:gguf-q8_0"):
        return [loc for v in result.variants if v.id == variant for loc in v.locations]


class CandidateTest(Tree):
    def test_env_empty_relative_or_unset_does_not_count(self):
        self.full()
        catalog = _catalog([{"os": ["linux"], "env": "MODELS"}, {"os": ["linux"], "env": "XDG", "join": ["store"]}])
        old = os.getcwd()
        os.chdir(self.tmp)  # "store" and "./store" exist from here
        self.addCleanup(os.chdir, old)
        for environ in ({}, {"MODELS": "", "XDG": ""}, {"MODELS": "store", "XDG": "."}):
            self.assertEqual(self.run_inventory(catalog, environ).variants, (), environ)
        for environ in ({"MODELS": str(self.tmp / "store")}, {"XDG": str(self.tmp)}):
            self.assertEqual(self.locations(self.run_inventory(catalog, environ))[0].path, str(self.tmp / "store"))

    def test_os_filter_and_home(self):
        self.full("home/models")
        catalog = _catalog([{"os": ["windows"], "home": ["models"]}])
        self.assertEqual(self.run_inventory(catalog, {}).variants, ())
        self.assertEqual(len(self.locations(self.run_inventory(catalog, {}, system="windows"))), 1)

    def test_same_real_folder_is_read_once_and_missing_ones_are_skipped(self):
        self.full()
        self.write("store/leftover.part", b"x")
        (self.tmp / "link").symlink_to(self.tmp / "store", target_is_directory=True)
        catalog = _catalog([{"os": ["linux"], "env": "GONE"}, {"os": ["linux"], "env": "MODELS"},
                            {"os": ["linux"], "env": "LINK"}])
        result = self.run_inventory(catalog, {"GONE": str(self.tmp / "gone"), "MODELS": str(self.tmp / "store"),
                                              "LINK": str(self.tmp / "link")})
        self.assertEqual(len(self.locations(result)), 1)
        self.assertEqual(len(result.unknown), 1)
        self.assertEqual(result.problems, ())

    def test_override_replaces_the_candidates(self):
        self.full()
        other = self.full("other")
        result = self.run_inventory(stores={"app": other})
        self.assertEqual([loc.path for loc in self.locations(result)], [other])

    def test_unknown_store_id(self):
        with self.assertRaises(ValueError) as caught:
            self.run_inventory(stores={"nope": str(self.tmp)})
        self.assertEqual(caught.exception.args, ("inventory.unknown_store", {"store": "nope"}))

    def test_the_repo_catalog_brings_its_stores(self):
        catalog = load_catalog(ROOT / "catalog")
        self.assertIn("gimg", [s["id"] for s in catalog.stores])
        self.write("home/.local/share/gimg/models/x.bin", b"x")
        result = gmod.inventory(catalog, environ={}, home=self.home, system="linux")
        self.assertEqual([(u.store, u.bytes) for u in result.unknown], [("gimg", 1)])

    def test_an_ollama_store_is_skipped(self):
        self.full()
        self.assertEqual(self.run_inventory(_catalog(layout="ollama")).to_dict(),
                         {"variants": [], "unknown": [], "problems": []})


class FilesTest(Tree):
    def test_complete_and_partial_with_a_shared_file(self):
        root = self.full()
        result = self.run_inventory()
        self.assertEqual(self.locations(result), [Location(
            "app", root, "complete", len(DIFFUSION + TEXT + VAE))])
        (shared,) = self.locations(result, "z:gguf-q6_k")
        self.assertEqual((shared.state, shared.bytes, shared.missing), ("partial", len(TEXT), ("z.gguf",)))
        self.assertEqual(result.unknown, ())

    def test_bad_size_is_also_unknown(self):
        self.full()
        path = self.write("store/vae/ae.safetensors", b"v")
        result = self.run_inventory()
        (loc,) = self.locations(result)
        self.assertEqual((loc.state, loc.missing), ("bad_size", ()))
        self.assertEqual(loc.bytes, len(DIFFUSION + TEXT) + 1)
        self.assertEqual([u.to_dict() for u in result.unknown], [{"store": "app", "path": str(path), "bytes": 1}])

    def test_same_name_twice_one_right_one_wrong(self):
        self.full()
        wrong = self.write("store/a/ae.safetensors", b"wrong size")
        result = self.run_inventory()
        self.assertEqual(self.locations(result)[0].state, "complete")
        self.assertEqual([u.path for u in result.unknown], [str(wrong)])

    def test_bad_sha256_only_with_verify(self):
        self.full()
        path = self.write("store/vae/ae.safetensors", b"VAE")
        self.assertEqual(self.locations(self.run_inventory())[0].state, "complete")
        result = self.run_inventory(verify=True)
        self.assertEqual(self.locations(result)[0].state, "bad_sha256")
        self.assertEqual([u.path for u in result.unknown], [str(path)])
        self.assertEqual(self.locations(result, "z:gguf-q6_k")[0].state, "partial")

    def test_verify_complete(self):
        self.full()
        self.assertEqual(self.locations(self.run_inventory(verify=True))[0].state, "complete")

    def test_a_variant_in_two_stores_is_listed_once(self):
        first, second = self.full(), self.full("second")
        result = self.run_inventory(environ={"MODELS": first, "SECOND": second})
        self.assertEqual([v.id for v in result.variants], ["flux:gguf-q8_0", "z:gguf-q6_k"])
        self.assertEqual([(loc.store, loc.path) for loc in self.locations(result)], [("app", first), ("second", second)])

    def test_links_are_not_followed(self):
        self.write("store/diffusion/flux.gguf", DIFFUSION)
        outside = self.full("outside")
        (self.tmp / "store" / "dir").symlink_to(outside, target_is_directory=True)
        (self.tmp / "store" / "ae.safetensors").symlink_to(Path(outside) / "vae" / "ae.safetensors")
        result = self.run_inventory()
        (loc,) = self.locations(result)
        self.assertEqual((loc.state, loc.missing), ("partial", ("qwen.gguf", "ae.safetensors")))
        self.assertEqual(result.unknown, ())

    def test_half_download_is_unknown(self):
        path = self.write("store/diffusion/flux.gguf.part", b"half")
        result = self.run_inventory()
        self.assertEqual(result.variants, ())
        self.assertEqual([(u.path, u.bytes) for u in result.unknown], [(str(path), 4)])

    def test_unreadable_folder_does_not_stop(self):
        self.full()
        locked = str(self.tmp / "store" / "vae")
        real = os.scandir

        def scandir(path):
            if str(path) == locked:
                raise PermissionError(13, "denied", locked)
            return real(path)

        with mock.patch("os.scandir", scandir):
            result = self.run_inventory()
        self.assertEqual([(p.store, p.code, p.path) for p in result.problems], [("app", "inventory.unreadable", locked)])
        self.assertEqual(self.locations(result)[0].missing, ("ae.safetensors",))

    def test_unreadable_file_under_verify_does_not_stop(self):
        self.full()
        locked = str(self.tmp / "store" / "vae" / "ae.safetensors")

        def guarded(path, *args, **kw):
            if str(path) == locked:
                raise PermissionError(13, "denied", locked)
            return builtins.open(path, *args, **kw)

        with mock.patch.dict(gmod.inventory.__globals__, {"open": guarded}):  # `gmod.inventory` is the function
            result = self.run_inventory(verify=True)
        self.assertEqual([(p.code, p.path) for p in result.problems], [("inventory.unreadable", locked)])
        self.assertEqual(self.locations(result)[0].state, "partial")
        self.assertEqual(result.unknown, ())


if __name__ == "__main__":
    unittest.main()
