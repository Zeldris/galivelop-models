"""`fit` (H3): does a variant fit a machine? A verdict from the hand-kept memory rules (D-5), integer MiB (invariant 10).

Pure and without I/O except `load_memory_rules`. Docs: docs/tasks/H3.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union

from gart.canon import loads_strict
from gmod.hardware import Hardware

MIB = 1024 * 1024
VERDICT_ORDER = {"fits": 0, "tight": 1, "no": 2, "unknown": 3}
POOL_ORDER = {"gpu": 0, "shared": 1, "ram": 2}
GPU_APIS = ("cuda", "rocm", "vulkan", "metal")


@dataclass(frozen=True)
class Fit:
    verdict: str  # fits | tight | no | unknown
    variant: str
    runtime: Optional[str] = None
    estimate_mib: Optional[int] = None
    available_mib: Optional[int] = None
    pool: Optional[str] = None  # gpu | shared | ram
    reason: str = ""
    params: dict = field(default_factory=dict, hash=False, compare=True)

    def to_dict(self) -> dict:
        return {"verdict": self.verdict, "variant": self.variant, "runtime": self.runtime,
                "estimateMiB": self.estimate_mib, "availableMiB": self.available_mib, "pool": self.pool,
                "reason": {"code": self.reason, "params": dict(self.params)}}


def load_memory_rules(root: Union[str, Path]) -> dict:
    """Read `root/memory-rules.json` (a `gmod.memory_rules/0` document)."""
    return loads_strict((Path(root) / "memory-rules.json").read_text(encoding="utf-8"))


def estimate_mib(variant_bytes: int, rule: dict) -> int:
    """`ceil(bytes * factor / 1000 / MiB) + overhead`, all integers."""
    scaled = variant_bytes * rule["weightsFactorPermille"]
    return -(-scaled // (1000 * MIB)) + rule["overheadMiB"]


# Compute APIs each GPU maker runs (Q-53 a); `vendor` is compared without case. A null or unknown vendor accepts them all.
VENDOR_APIS = {"nvidia": ("cuda", "vulkan"), "amd": ("rocm", "vulkan"), "intel": ("vulkan",), "apple": ("metal",)}


def _usable(gpu: dict, common: set) -> bool:
    apis = VENDOR_APIS.get(str(gpu.get("vendor") or "").lower())
    return bool(common) if apis is None else bool(common & set(apis))


def _pools(machine: dict, rule: dict) -> tuple[list[tuple[str, int]], Optional[tuple[str, dict]]]:
    """The memory pools of `machine` this rule can use, in order gpu/shared/ram, and the first missing-data reason."""
    apis = set(machine.get("computeApis") or [])
    allowed = set(rule["computeApis"])
    pools: list[tuple[str, int]] = []
    missing: Optional[tuple[str, dict]] = None
    gpus = machine.get("gpus") or []
    common = apis & allowed & set(GPU_APIS)
    if common and not gpus:  # a GPU API the rule accepts, but no GPU listed: the data is missing, not the API
        missing = ("fit.missing", {"field": "gpus"})
    gpus = [g for g in gpus if _usable(g, common)]
    if gpus:
        # Integrated + discrete (a laptop): both pools are tried and the best verdict wins.
        shared = [g for g in gpus if g.get("sharedMemory")]
        dedicated = [g for g in gpus if not g.get("sharedMemory")]
        if shared:
            if machine.get("ramMiB") is None:
                missing = missing or ("fit.missing", {"field": "ramMiB"})
            else:
                pools.append(("shared", machine["ramMiB"]))
        if dedicated:
            best = max(dedicated, key=lambda g: -1 if g.get("vramMiB") is None else g["vramMiB"])
            if best.get("vramMiB") is None:
                missing = missing or ("fit.missing", {"field": "vramMiB"})
            else:
                pools.append(("gpu", best["vramMiB"]))
    if "cpu" in apis and "cpu" in allowed:
        if machine.get("ramMiB") is None:
            missing = missing or ("fit.missing", {"field": "ramMiB"})
        else:
            pools.append(("ram", machine["ramMiB"]))
    pools.sort(key=lambda p: POOL_ORDER[p[0]])
    return pools, missing


def _verdict(estimate: int, available: int, margin: int) -> tuple[str, str]:
    if estimate + margin <= available:
        return "fits", "fit.ok"
    if estimate <= available:
        return "tight", "fit.tight"
    return "no", "fit.too_big"


def _runtime_fits(variant: dict, machine: dict, runtime: str, rule: Optional[dict]) -> tuple[list[tuple[tuple, Fit]], Optional[Fit]]:
    """Every (sort key, Fit) of one engine, or the single `unknown` that says why there is none."""
    base = {"variant": variant["id"], "runtime": runtime}
    if rule is None:
        return [], Fit("unknown", reason="fit.no_rule", params={"missing": "runtime", "runtime": runtime}, **base)
    gap = next(((k, variant[k]) for k, plural in (("format", "formats"), ("quantization", "quantizations"))
                if variant[k] not in rule[plural]), None)
    if gap:
        return [], Fit("unknown", reason="fit.no_rule", params={"missing": gap[0], "value": gap[1], "runtime": runtime}, **base)
    est = estimate_mib(variant["bytes"], rule)
    pools, missing = _pools(machine, rule)
    candidates: list[tuple[tuple, Fit]] = []
    for pool, available in pools:
        verdict, code = _verdict(est, available, rule["marginMiB"])
        params = {"estimateMiB": est, "availableMiB": available, "marginMiB": rule["marginMiB"], "pool": pool}
        candidates.append(((VERDICT_ORDER[verdict], POOL_ORDER[pool], runtime),
                           Fit(verdict, variant["id"], runtime, est, available, pool, code, params)))
    if pools:
        return candidates, None
    if missing:
        return [], Fit("unknown", reason=missing[0], params=missing[1], estimate_mib=est, **base)
    return [], Fit("unknown", reason="fit.no_compute_api",
                   params={"machine": sorted(machine.get("computeApis") or []), "rule": rule["computeApis"]},
                   estimate_mib=est, **base)


def fit_runtimes(variant: dict, machine: Union[dict, Hardware], rules: dict) -> list[Fit]:
    """One `Fit` per engine of `variant` (in engine id order): its best pool, or an `unknown` with the reason."""
    if isinstance(machine, Hardware):
        machine = machine.to_dict()
    by_runtime = {r["runtime"]: r for r in rules["rules"]}
    out: list[Fit] = []
    for runtime in sorted(r["id"] for r in variant["runtimes"]):
        candidates, unknown = _runtime_fits(variant, machine, runtime, by_runtime.get(runtime))
        out.append(min(candidates, key=lambda c: c[0])[1] if candidates else unknown)
    return out


def fit(variant: dict, machine: Union[dict, Hardware], rules: dict) -> Fit:
    """Verdict of `variant` on `machine` (a `gmod.machine/0` document or a detected `Hardware`)."""
    got = fit_runtimes(variant, machine, rules)
    known = [f for f in got if f.verdict != "unknown"]
    if known:
        return min(known, key=lambda f: (VERDICT_ORDER[f.verdict], POOL_ORDER[f.pool], f.runtime))
    if got:
        return got[0]
    ids = sorted(r["id"] for r in variant["runtimes"])
    if ids:
        return Fit("unknown", variant["id"], ids[0], reason="fit.no_rule", params={"missing": "runtime", "runtime": ids[0]})
    return Fit("unknown", variant["id"], reason="fit.no_rule", params={"missing": "runtime"})
