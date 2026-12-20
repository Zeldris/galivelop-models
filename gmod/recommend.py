"""`recommend` (H4): the variants of a task that fit a machine, best first. Pure and without I/O. Docs: docs/tasks/H4.md."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Union

from gmod.catalog import Catalog
from gmod.fit import Fit, fit
from gmod.hardware import Hardware

TASKS = ("text", "embed", "image", "stt", "tts", "vision")
LICENSE_USES = ("commercial", "redistribute", "derivatives")


@dataclass(frozen=True)
class Recommendation:
    model: str  # model id
    variant: str  # variant id
    license: str  # license id
    fit: Fit

    def to_dict(self) -> dict:
        return {"model": self.model, "variant": self.variant, "license": self.license, "fit": self.fit.to_dict()}


def _allows(catalog: Catalog, license_id: str, use: str) -> bool:
    if license_id == "unconfirmed":
        return False  # invariant 8: never passes a use filter
    lic = catalog.licenses.get(license_id)
    return lic is not None and use in lic["uses"]  # a license missing from the catalog counts as unconfirmed


def recommend(task: str, machine: Union[str, dict, Hardware], catalog: Catalog, *,
              license_use: Optional[str] = None) -> list[Recommendation]:
    """Variants of `task` that give `fits` or `tight` on `machine`: `fits` first, then larger estimate, then variant id."""
    if task not in TASKS:
        raise ValueError("recommend.unknown_task", {"task": task})
    if license_use is not None and license_use not in LICENSE_USES:
        raise ValueError("recommend.unknown_use", {"use": license_use})
    if isinstance(machine, str):
        if machine not in catalog.machines:
            raise ValueError("recommend.unknown_machine", {"machine": machine})
        machine = catalog.machines[machine]
    if isinstance(machine, Hardware):
        machine = machine.to_dict()  # once, not once per variant inside `fit`
    found: list[Recommendation] = []
    for model in catalog.models:
        if task not in model["tasks"] or "base" in model:  # LoRA out in v1 (Q-57)
            continue
        for var in model["variants"]:
            if license_use is not None and not _allows(catalog, var["license"], license_use):
                continue
            got = fit(var, machine, catalog.rules)
            if got.verdict in ("fits", "tight"):
                found.append(Recommendation(model["id"], var["id"], var["license"], got))
    found.sort(key=lambda r: (r.fit.verdict != "fits", -(r.fit.estimate_mib or 0), r.variant))
    return found
