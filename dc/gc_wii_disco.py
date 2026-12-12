"""Ponte: M02-07-gc_wii_disco satisfeita pela rota M07-06-gc_wii_v3 (dc.gc_wii_v3)."""
import importlib as _importlib

_m = _importlib.import_module("dc.gc_wii_v3")
globals().update({k: v for k, v in vars(_m).items() if not k.startswith('__')})
