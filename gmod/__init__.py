"""Model Atlas: the catalog of local AI models, hardware detection and fit (stdlib only, no network)."""
from gmod.catalog import Catalog, CatalogError, Problem, load_catalog, validate_catalog
from gmod.fit import Fit, fit_runtimes, load_memory_rules
from gmod.hardware import Cpu, Gpu, Hardware, detect_hardware
from gmod.inventory import Inventory, inventory
from gmod.manifest import Manifest, build_manifest, check_published, write_manifest
from gmod.recommend import Recommendation, recommend

__all__ = ["Catalog", "CatalogError", "Cpu", "Fit", "Gpu", "Hardware", "Inventory", "Manifest", "Problem", "Recommendation",
           "build_manifest", "check_published", "detect_hardware", "fit_runtimes", "inventory", "load_catalog", "load_memory_rules", "recommend",
           "validate_catalog", "write_manifest"]
