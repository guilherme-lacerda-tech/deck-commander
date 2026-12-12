"""Ponte: M03-02-ps3_pkg satisfeita pela rota M07-12-ps3_pkg_v3 (dc.ps3_pkg_v3)."""
import importlib as _importlib

_m = _importlib.import_module("dc.ps3_pkg_v3")
globals().update({k: v for k, v in vars(_m).items() if not k.startswith('__')})
