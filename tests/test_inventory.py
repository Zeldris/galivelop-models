"""H23 steps 2 and 3: `inventory` over `files` and `ollama` stores (criteria 2, library side, 3 and 4).
Every tree is a temporary one."""
import builtins
import hashlib
import json
import os
import shutil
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


def _digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


CONFIG = b"config"
WEIGHTS = b"ollama-weights"
PARAMS = b"params"


def _manifest(layers, config=CONFIG):
    entry = lambda data: {"digest": _digest(data), "size": len(data)}
    return json.dumps({"schemaVersion": 2, "config": entry(config), "layers": [entry(d) for d in layers]}).encode()


MANIFEST = _manifest([WEIGHTS, PARAMS])
SIZE = len(CONFIG + WEIGHTS + PARAMS)


def _ollama_catalog(*variants):
    """(id, name, tag, manifest bytes) per variant; one model each."""
    models = tuple({"id": i, "variants": [{"id": i, "files": [], "source": {
        "type": "ollama", "name": name, "tag": tag, "digest": _digest(manifest)}}]}
                   for i, name, tag, manifest in variants)
    return Catalog(models, {}, {}, {}, ({"id": "ol", "layout": "ollama",
                                         "candidates": [{"os": ["linux"], "env": "MODELS"}]},))


QWEN = ("qwen:2b", "qwen3.5", "2b", MANIFEST)


class OllamaTest(Tree):
    def manifest(self, data=MANIFEST, key="registry.ollama.ai/library/qwen3.5/2b", store="store"):
        return self.write(f"{store}/manifests/{key}", data)

    def blob(self, data, store="store"):
        return self.write(f"{store}/blobs/{_digest(data).replace(':', '-')}", data)

    def blobs(self, *items, store="store"):
        for data in items or (CONFIG, WEIGHTS, PARAMS):
            self.blob(data, store)

    def run_ollama(self, *variants, **kw):
        return self.run_inventory(_ollama_catalog(*(variants or (QWEN,))), **kw)

    def only(self, result, variant="qwen:2b"):
        (loc,) = self.locations(result, variant)
        return loc

    def test_complete(self):
        self.manifest()
        self.blobs()
        result = self.run_ollama()
        self.assertEqual(self.only(result), Location("ol", str(self.tmp / "store"), "complete", SIZE))
        self.assertEqual((result.unknown, result.problems), ((), ()))

    def test_other_digest(self):
        self.manifest(_manifest([WEIGHTS]))
        self.blobs(CONFIG, WEIGHTS)
        loc = self.only(self.run_ollama())
        self.assertEqual((loc.state, loc.bytes, loc.missing), ("other_digest", len(CONFIG + WEIGHTS), ()))

    def test_partial_with_an_absent_and_a_wrong_size_blob(self):
        self.manifest()
        self.blobs(CONFIG)
        self.write(f"store/blobs/{_digest(WEIGHTS).replace(':', '-')}", b"cut")
        result = self.run_ollama()
        loc = self.only(result)
        self.assertEqual((loc.state, loc.bytes), ("partial", len(CONFIG) + 3))
        self.assertEqual(loc.missing, (_digest(WEIGHTS), _digest(PARAMS)))
        self.assertEqual(result.unknown, ())

    def test_namespace_and_host_names(self):
        self.manifest(key="registry.ollama.ai/me/mine/latest")
        self.manifest(key="hf.co/org/repo/Q4")
        self.blobs()
        result = self.run_ollama(("a", "me/mine", "latest", MANIFEST), ("b", "hf.co/org/repo", "Q4", MANIFEST))
        self.assertEqual([(v.id, v.locations[0].state) for v in result.variants], [("a", "complete"), ("b", "complete")])
        self.assertEqual(result.unknown, ())

    def test_tags_outside_the_catalog_and_orphan_blobs_are_unknown(self):
        extra = self.manifest(_manifest([WEIGHTS]), "other.host/x/y/z")
        self.blobs(CONFIG, WEIGHTS)
        orphan = self.blob(b"orphan")
        half = self.write("store/blobs/sha256-abc-partial", b"half")
        result = self.run_ollama()
        self.assertEqual(result.variants, ())
        self.assertEqual({(u.path, u.bytes) for u in result.unknown},
                         {(str(extra), len(CONFIG + WEIGHTS)), (str(orphan), 6), (str(half), 4)})

    def test_a_layer_shared_by_two_tags_is_not_unknown(self):
        self.manifest()
        other = self.manifest(_manifest([WEIGHTS]), "registry.ollama.ai/library/qwen3.5/other")
        self.blobs()
        result = self.run_ollama()
        self.assertEqual(self.only(result).state, "complete")
        self.assertEqual([(u.path, u.bytes) for u in result.unknown], [(str(other), len(CONFIG + WEIGHTS))])

    def test_two_variants_with_the_same_name_and_tag(self):
        self.manifest()
        self.blobs()
        result = self.run_ollama(QWEN, ("qwen:old", "qwen3.5", "2b", b"older manifest"))
        self.assertEqual([(v.id, v.locations[0].state) for v in result.variants],
                         [("qwen:2b", "complete"), ("qwen:old", "other_digest")])
        self.assertEqual(result.unknown, ())

    def test_missing_folders(self):
        (self.tmp / "store").mkdir()
        self.assertEqual(self.run_ollama().to_dict(), {"variants": [], "unknown": [], "problems": []})
        self.manifest()
        result = self.run_ollama()
        self.assertEqual((self.only(result).state, self.only(result).bytes), ("partial", 0))
        self.assertEqual(result.problems, ())

    def test_blobs_without_manifests_are_unknown(self):
        path = self.blob(WEIGHTS)
        result = self.run_ollama()
        self.assertEqual([u.path for u in result.unknown], [str(path)])
        self.assertEqual(result.problems, ())

    def test_a_bad_manifest_is_a_problem_and_hides_the_orphans(self):
        self.manifest()
        self.blobs()
        self.blob(b"maybe cited")
        good = {"digest": _digest(CONFIG), "size": len(CONFIG)}
        cases = [b"not json", b"\xff\xfe\x00", b"[" * 100000, b"[]", b"{}", json.dumps({"config": good}).encode(),
                 json.dumps({"config": good, "layers": [1]}).encode(),
                 json.dumps({"config": good, "layers": [{"digest": "sha256:../x", "size": 1}]}).encode(),
                 json.dumps({"config": good, "layers": [dict(good, size="6")]}).encode()]
        for data in cases:
            path = self.manifest(data, "registry.ollama.ai/library/bad/latest")
            result = self.run_ollama()
            self.assertEqual([(p.store, p.code, p.path) for p in result.problems],
                             [("ol", "inventory.unreadable", str(path))], data[:60])
            self.assertEqual(self.only(result).state, "complete")
            self.assertEqual(result.unknown, (), data[:60])

    def test_an_unreadable_manifests_folder_hides_the_orphans(self):
        self.manifest()
        self.blobs()
        locked = str(self.tmp / "store" / "manifests" / "registry.ollama.ai")
        real = os.scandir

        def scandir(path):
            if str(path) == locked:
                raise PermissionError(13, "denied", locked)
            return real(path)

        with mock.patch("os.scandir", scandir):
            result = self.run_ollama()
        self.assertEqual([p.path for p in result.problems], [locked])
        self.assertEqual(result.unknown, ())

    def move_and_link(self, path):
        real = self.tmp / "moved" / path.name
        real.parent.mkdir(exist_ok=True)
        path.rename(real)
        path.symlink_to(real, target_is_directory=real.is_dir())

    def test_links_are_followed(self):
        store = self.tmp / "store"
        for case in ("manifests", "manifests/registry.ollama.ai/library",
                     "manifests/registry.ollama.ai/library/qwen3.5/2b", "blobs",
                     f"blobs/{_digest(WEIGHTS).replace(':', '-')}"):
            with self.subTest(case=case):
                self.manifest()
                self.blobs()
                self.move_and_link(store / case)
                result = self.run_ollama()
                self.assertEqual(self.only(result), Location("ol", str(store), "complete", SIZE))
                self.assertEqual((result.unknown, result.problems), ((), ()))
                shutil.rmtree(store)
                shutil.rmtree(self.tmp / "moved")

    def test_a_link_cycle_ends_and_an_aliased_folder_is_read_under_both_names(self):
        library = self.manifest().parent.parent
        self.blobs()
        (library / "qwen3.5" / "loop").symlink_to(self.tmp / "store" / "manifests", target_is_directory=True)
        (library / "alias").symlink_to(library / "qwen3.5", target_is_directory=True)
        result = self.run_ollama(QWEN, ("alias", "alias", "2b", MANIFEST))
        self.assertEqual([(v.id, v.locations[0].state) for v in result.variants],
                         [("alias", "complete"), ("qwen:2b", "complete")])
        self.assertEqual((result.unknown, result.problems), ((), ()))

    def test_a_broken_link_under_manifests_is_a_problem_and_hides_the_orphans(self):
        self.blobs()
        for rel in ("manifests", "manifests/registry.ollama.ai", "manifests/registry.ollama.ai/library/q/1"):
            with self.subTest(rel=rel):
                link = self.tmp / "store" / rel
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to(self.tmp / "gone")
                result = self.run_ollama()
                self.assertEqual([(p.code, p.path) for p in result.problems], [("inventory.unreadable", str(link))])
                self.assertEqual(result.unknown, ())
                link.unlink()
                shutil.rmtree(self.tmp / "store" / "manifests", ignore_errors=True)

    def test_a_broken_blob_link_is_a_problem(self):
        self.manifest()
        self.blobs(CONFIG, PARAMS)
        link = self.tmp / "store" / "blobs" / _digest(WEIGHTS).replace(":", "-")
        link.symlink_to(self.tmp / "gone")
        result = self.run_ollama()
        self.assertEqual((self.only(result).state, self.only(result).missing), ("partial", (_digest(WEIGHTS),)))
        self.assertEqual([p.path for p in result.problems], [str(link)])
        self.assertEqual(result.unknown, ())

    def test_override_replaces_the_candidates(self):
        self.manifest(store="other")
        self.blobs(store="other")
        other = str(self.tmp / "other")
        self.assertEqual(self.only(self.run_ollama(stores={"ol": other})).path, other)


if __name__ == "__main__":
    unittest.main()
