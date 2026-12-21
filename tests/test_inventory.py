"""H23 steps 2 to 5: `inventory` over `files` and `ollama` stores (criteria 2, library side, and 3 to 6).
Every tree is a temporary one, and the hardware is always given."""
import ast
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
from gmod.hardware import Gpu, Hardware
from gmod.inventory import Location

ROOT = Path(__file__).resolve().parent.parent
DIFFUSION = b"diffusion-weights"
TEXT = b"shared-text-encoder"
VAE = b"vae"
RULES = {"rules": [{"runtime": "r", "formats": ["gguf"], "quantizations": ["q"], "computeApis": ["cpu"],
                    "weightsFactorPermille": 1000, "overheadMiB": 100, "marginMiB": 10}]}
MACHINE = {"ramMiB": 1000, "gpus": [], "computeApis": ["cpu"]}
FITTABLE = {"bytes": 1, "format": "gguf", "quantization": "q", "runtimes": [{"id": "r"}]}


def _file(name, data, role="model"):
    return {"role": role, "name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "url": "u"}


def _catalog(candidates=({"os": ["linux"], "env": "MODELS"},), layout="files"):
    image = [_file("flux.gguf", DIFFUSION), _file("qwen.gguf", TEXT), _file("ae.safetensors", VAE)]
    other = [_file("z.gguf", b"z-image"), _file("qwen.gguf", TEXT)]
    models = (
        {"id": "flux", "variants": [{"id": "flux:gguf-q8_0", "files": image, **FITTABLE}]},
        {"id": "olm", "variants": [{"id": "olm:gguf-q4_0", "files": [], **FITTABLE}]},
        {"id": "z", "variants": [{"id": "z:gguf-q6_k", "files": other, **FITTABLE}]},
    )
    stores = ({"id": "app", "layout": layout, "candidates": list(candidates)},
              {"id": "second", "layout": "files", "candidates": [{"os": ["linux"], "env": "SECOND"}]})
    return Catalog(models, {}, {"small": MACHINE}, RULES, stores)


class Tree(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(os.path.realpath(tmp.name))
        self.home = self.tmp / "home"
        self.home.mkdir()
        patch = mock.patch.dict(gmod.inventory.__globals__, {"detect_hardware": self.fail_detect})
        patch.start()
        self.addCleanup(patch.stop)

    def fail_detect(self):
        self.fail("the test reads the real hardware")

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
        kw.setdefault("machine", MACHINE)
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

    def test_empty_override_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            self.run_inventory(stores={"app": ""})
        self.assertEqual(caught.exception.args, ("inventory.empty_store", {"store": "app"}))

    def test_override_that_is_not_a_folder_is_a_problem(self):
        gone, plain = self.tmp / "gone", self.write("plain", b"x")
        for folder in (gone, plain):
            result = self.run_inventory(stores={"app": folder})
            self.assertEqual([(p.store, p.code, p.path) for p in result.problems],
                             [("app", "inventory.store_missing", str(folder))])
        # a default candidate that is not there stays silent
        self.assertEqual(self.run_inventory(environ={"MODELS": str(gone)}).problems, ())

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
    models = tuple({"id": i, "variants": [{"id": i, "files": [], **FITTABLE, "source": {
        "type": "ollama", "name": name, "tag": tag, "digest": _digest(manifest)}}]}
                   for i, name, tag, manifest in variants)
    return Catalog(models, {}, {}, RULES, ({"id": "ol", "layout": "ollama",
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

    def test_blobs_on_another_filesystem_are_their_own_disk(self):
        self.manifest()
        self.blobs()
        moved = str(self.tmp / "store" / "blobs")
        real = os.stat

        def elsewhere(path, *args, **kw):
            info = real(path, *args, **kw)
            if str(path) != moved:
                return info
            return os.stat_result((info.st_mode, info.st_ino, info.st_dev + 1, *info[3:10]))

        with mock.patch("os.stat", side_effect=elsewhere):
            disks = self.run_ollama().disks
        self.assertEqual([(d.path, d.stores) for d in disks], [(str(self.tmp / "store"), ("ol",)), (moved, ("ol",))])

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
        empty = self.run_ollama().to_dict()
        self.assertEqual([empty[k] for k in ("variants", "unknown", "problems", "duplicates")], [[], [], [], []])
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

def _both(candidates_ol=({"os": ["linux"], "env": "OL"},)):
    """The `app` and `second` files stores plus an `ollama` one, `ol`."""
    base = _catalog()
    extra = {"id": "ol", "layout": "ollama", "candidates": list(candidates_ol)}
    return Catalog(base.models, {}, base.machines, base.rules, (*base.stores, extra))


class DuplicatesTest(Tree):
    def environ(self):
        return {name: str(self.tmp / rel) for name, rel in (("MODELS", "store"), ("SECOND", "second"), ("OL", "ol"))}

    def run_both(self, **kw):
        return self.run_inventory(_both(), self.environ(), **kw)

    def blob(self, data, rel="ol"):
        return self.write(f"{rel}/blobs/{_digest(data).replace(':', '-')}", data)

    def pairs(self, result):
        return [(d.name, d.reclaimable_bytes, [c[0] for c in d.copies]) for d in result.duplicates]

    def test_the_same_file_in_gimg_and_gvig_but_not_a_file_shared_by_two_variants(self):
        first = self.write("home/.local/share/gimg/models/diffusion/flux.gguf", DIFFUSION)
        second = self.write("home/.local/share/gvig/models/diffusion/flux.gguf", DIFFUSION)
        self.write("home/.local/share/gimg/models/text/qwen.gguf", TEXT)  # flux and z use it
        catalog = _catalog([{"os": ["linux"], "home": [".local", "share", name, "models"]}
                            for name in ("gimg", "gvig")])
        result = self.run_inventory(catalog, {})
        self.assertEqual(result.to_dict()["duplicates"], [
            {"name": "flux.gguf", "bytes": len(DIFFUSION), "sha256": None, "reclaimableBytes": len(DIFFUSION),
             "copies": [{"store": "app", "path": str(first)}, {"store": "app", "path": str(second)}]}])

    def test_three_copies_and_empty_files(self):
        for rel in ("store/a", "store/b", "second"):
            self.write(f"{rel}/x.bin", b"1234")
            self.write(f"{rel}/empty", b"")
        self.assertEqual(self.pairs(self.run_both()), [("x.bin", 8, ["app", "app", "second"])])

    def test_one_real_file_is_one_copy(self):
        first = self.write("store/x.bin", b"1234")
        (self.tmp / "second").mkdir()
        os.link(first, self.tmp / "second" / "x.bin")  # hard link
        blob = self.blob(b"linked")
        (self.tmp / "other").mkdir()
        (self.tmp / "other" / "blobs").symlink_to(blob.parent, target_is_directory=True)
        for verify in (False, True):
            catalog = _both([{"os": ["linux"], "env": "OL"}, {"os": ["linux"], "env": "OTHER"}])
            result = self.run_inventory(catalog, dict(self.environ(), OTHER=str(self.tmp / "other")), verify=verify)
            self.assertEqual(result.duplicates, (), verify)

    def test_overlapping_stores(self):
        self.write("store/x.bin", b"1234")
        result = self.run_inventory(_both(), dict(self.environ(), SECOND=str(self.tmp / "store")))
        self.assertEqual(result.duplicates, ())

    def test_the_same_blob_in_two_ollama_stores(self):
        self.blob(WEIGHTS)
        self.blob(WEIGHTS, "other")
        catalog = _both([{"os": ["linux"], "env": "OL"}, {"os": ["linux"], "env": "OTHER"}])
        result = self.run_inventory(catalog, dict(self.environ(), OTHER=str(self.tmp / "other")))
        self.assertEqual([d.reclaimable_bytes for d in result.duplicates], [len(WEIGHTS)])

    def test_verify_crosses_a_loose_file_with_a_blob_without_hashing_it(self):
        loose = self.write("store/weights.gguf", WEIGHTS)
        self.write("store/same-size.gguf", WEIGHTS.upper())
        self.write("store/alone.gguf", b"a size of its own, no other")
        blob = self.blob(WEIGHTS)
        self.assertEqual(self.run_both().duplicates, ())
        opened = []

        def spy(path, *args, **kw):
            opened.append(str(path))
            return builtins.open(path, *args, **kw)

        with mock.patch.dict(gmod.inventory.__globals__, {"open": spy}):
            result = self.run_both(verify=True)
        (dup,) = result.duplicates
        self.assertEqual((dup.sha256, dup.reclaimable_bytes, dup.copies),
                         (_digest(WEIGHTS)[7:], len(WEIGHTS), (("app", str(loose)), ("ol", str(blob)))))
        self.assertNotIn(str(blob), opened)
        self.assertNotIn(str(self.tmp / "store" / "alone.gguf"), opened)

    def test_verify_tells_apart_two_files_with_the_same_name_and_bytes(self):
        self.write("store/x.bin", b"1234")
        self.write("second/x.bin", b"5678")
        self.assertEqual(len(self.run_both().duplicates), 1)
        self.assertEqual(self.run_both(verify=True).duplicates, ())

    def test_unreadable_file_while_hashing(self):
        self.write("store/a.bin", b"1234")
        self.write("second/b.bin", b"1234")
        locked = str(self.write("second/c.bin", b"1234"))

        def guarded(path, *args, **kw):
            if str(path) == locked:
                raise PermissionError(13, "denied", locked)
            return builtins.open(path, *args, **kw)

        with mock.patch.dict(gmod.inventory.__globals__, {"open": guarded}):
            result = self.run_both(verify=True)
        self.assertEqual([(p.store, p.code, p.path) for p in result.problems],
                         [("second", "inventory.unreadable", locked)])
        self.assertEqual(self.pairs(result), [("a.bin", 4, ["app", "second"])])


class DisksTest(Tree):
    def test_one_entry_per_filesystem_with_its_stores(self):
        first, second = self.full(), self.full("second")
        result = self.run_inventory(environ={"MODELS": first, "SECOND": second})
        (disk,) = result.disks
        self.assertEqual((disk.path, disk.stores), (first, ("app", "second")))
        self.assertEqual(disk.total_bytes, shutil.disk_usage(first).total)
        self.assertEqual(sorted(result.to_dict()["disks"][0]), ["freeBytes", "path", "stores", "totalBytes"])

    def test_no_store_folder_no_disk(self):
        self.assertEqual(self.run_inventory(environ={}).disks, ())

    def test_an_error_is_a_problem(self):
        root = self.full()
        with mock.patch("shutil.disk_usage", side_effect=PermissionError(13, "denied")):
            result = self.run_inventory()
        self.assertEqual(result.disks, ())
        self.assertEqual([(p.store, p.code, p.path) for p in result.problems], [("app", "inventory.unreadable", root)])


class FitTest(Tree):
    def test_steam_deck_and_a_missing_wanted_variant(self):
        catalog = load_catalog(ROOT / "catalog")
        ident = "qwen3.5-2b:gguf-q8_0"
        result = gmod.inventory(catalog, want=[ident], machine="steam-deck", environ={}, home=self.home,
                                system="linux")
        (wanted,) = result.want
        variant = next(v for m in catalog.models for v in m["variants"] if v["id"] == ident)
        self.assertEqual((wanted.state, result.variants), ("missing", ()))
        self.assertEqual(wanted.fit, gmod.fit.fit(variant, catalog.machines["steam-deck"], catalog.rules))
        self.assertEqual(wanted.fit.verdict, "fits")

    def test_injected_hardware(self):
        self.full()
        hardware = Hardware(None, 100, (Gpu("g", "AMD", True, None, True),), ("cpu",), "linux")
        result = self.run_inventory(machine=hardware)
        got = result.variants[0].fit
        self.assertEqual((got.verdict, got.estimate_mib, got.available_mib, got.reason),
                         ("no", 101, 100, "fit.too_big"))
        self.assertEqual(result.to_dict()["variants"][0]["fit"], got.to_dict())

    def test_a_machine_id_of_the_catalog(self):
        self.full()
        self.assertEqual(self.run_inventory(machine="small").variants[0].fit.verdict, "fits")

    def test_without_machine_detects_only_if_there_is_something_to_fit(self):
        self.assertEqual(self.run_inventory(machine=None).variants, ())  # `fail_detect` is not called
        self.full()
        detected = Hardware(None, 1000, (), ("cpu",), "linux")
        with mock.patch.dict(gmod.inventory.__globals__, {"detect_hardware": lambda: detected}):
            result = self.run_inventory(machine=None)
        self.assertEqual(result.variants[0].fit.available_mib, 1000)

    def test_want_gives_the_best_state_once(self):
        first = self.full()
        self.write("second/ae.safetensors", b"v")
        result = self.run_inventory(environ={"MODELS": first, "SECOND": str(self.tmp / "second")},
                                    want=["olm:gguf-q4_0", "flux:gguf-q8_0", "olm:gguf-q4_0"])
        self.assertEqual([(w.id, w.state, w.fit.verdict) for w in result.want],
                         [("olm:gguf-q4_0", "missing", "fits"), ("flux:gguf-q8_0", "complete", "fits")])
        self.assertEqual(result.to_dict()["want"][0], {"id": "olm:gguf-q4_0", "state": "missing",
                                                       "fit": result.want[0].fit.to_dict()})

    def test_want_prefers_partial_to_bad_size(self):
        self.write("store/vae/ae.safetensors", b"v")
        self.write("second/vae/ae.safetensors", VAE)
        result = self.run_inventory(environ={"MODELS": str(self.tmp / "store"), "SECOND": str(self.tmp / "second")},
                                    want=["flux:gguf-q8_0"])
        self.assertEqual(result.want[0].state, "partial")

    def test_unknown_ids(self):
        for kw, args in (({"want": ["flux"]}, ("cli.fit.unknown_variant", {"id": "flux"})),
                         ({"machine": "nope"}, ("recommend.unknown_machine", {"machine": "nope"}))):
            with self.assertRaises(ValueError) as caught:
                self.run_inventory(**kw)
            self.assertEqual(caught.exception.args, args)


def _snapshot(root):
    """Every path under `root` with its content (or link target) and mtime."""
    out = {}
    for folder, dirs, files in os.walk(root):
        for name in [".", *dirs, *files]:
            path = os.path.normpath(os.path.join(folder, name))
            if os.path.islink(path):
                content = os.readlink(path)
            elif os.path.isdir(path):
                content = None
            else:
                content = Path(path).read_bytes()
            out[os.path.relpath(path, root)] = (content, os.lstat(path).st_mtime_ns)
    return out


WRITERS = {"remove", "unlink", "rmtree", "rename", "renames", "replace", "rmdir", "removedirs", "write", "write_text",
           "write_bytes", "writelines", "mkdir", "makedirs", "touch", "truncate", "chmod", "utime", "symlink", "link",
           "symlink_to", "hardlink_to", "copy", "copy2", "copyfile", "copytree", "move", "dump"}


def _writes(source):
    """The calls of `source` that open for writing, delete or rename. `text.replace(old, new)` takes two arguments and
    is not one; `os.replace` and `Path.replace` are."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
        if name == "open":
            modes = node.args[1:2] + [k.value for k in node.keywords if k.arg == "mode"]
            read = not modes or (isinstance(modes[0], ast.Constant) and modes[0].value in ("r", "rb"))
            if isinstance(func, ast.Attribute) or not read:  # os.open and Path.open take other arguments
                found.append(name)
        elif name in WRITERS:
            if not (name == "replace" and isinstance(func, ast.Attribute) and len(node.args) == 2
                    and not (isinstance(func.value, ast.Name) and func.value.id == "os")):
                found.append(name)
    return found


class ReadOnlyTest(Tree):
    """Invariant 13."""

    def test_the_tree_is_left_as_it_was(self):
        self.full()
        self.full("second")
        self.write("store/leftover.part", b"half")
        self.write("store/vae2/ae.safetensors", b"wrong size")
        (self.tmp / "store" / "link").symlink_to(self.tmp / "second", target_is_directory=True)
        environ = {"MODELS": str(self.tmp / "store"), "SECOND": str(self.tmp / "second")}
        before = _snapshot(self.tmp)
        for verify in (False, True):
            self.run_inventory(environ=environ, verify=verify, want=["olm:gguf-q4_0"], machine="small")
            self.run_inventory(_catalog(layout="ollama"), environ, verify=verify, machine="small")
        self.assertEqual(_snapshot(self.tmp), before)

    def test_the_code_does_not_write(self):
        self.assertEqual(_writes((ROOT / "gmod" / "inventory.py").read_text(encoding="utf-8")), [])

    def test_the_scan_sees_a_write(self):
        source = ('open(p, "w")\nos.replace(a, b)\np.replace(b)\nshutil.rmtree(p)\np.unlink()\nos.open(p, 0)\n'
                  'open(p, "rb")\ns.replace("a", "b")')
        self.assertEqual(sorted(_writes(source)), ["open", "open", "replace", "replace", "rmtree", "unlink"])


if __name__ == "__main__":
    unittest.main()
