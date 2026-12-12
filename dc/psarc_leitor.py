"""Ponte: M02-01-psarc_leitor satisfeita pela rota M06-08-psarc_leitor_v2 (dc.psarc_leitor_v2)."""
import importlib as _importlib

_m = _importlib.import_module("dc.psarc_leitor_v2")
globals().update({k: v for k, v in vars(_m).items() if not k.startswith('__')})
