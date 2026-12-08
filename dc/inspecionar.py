"""Ponte: M03-03-inspecionar satisfeita pela rota M06-10-inspecionar_v2-r2 (dc.inspecionar_v2)."""
import importlib as _importlib

_m = _importlib.import_module("dc.inspecionar_v2")
globals().update({k: v for k, v in vars(_m).items() if not k.startswith('__')})
