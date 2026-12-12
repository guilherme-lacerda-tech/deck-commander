"""Ponte: M02-05-stfs_tabela satisfeita pela rota M07-03-stfs_tabela_v3 (dc.stfs_tabela_v3)."""
import importlib as _importlib

_m = _importlib.import_module("dc.stfs_tabela_v3")
globals().update({k: v for k, v in vars(_m).items() if not k.startswith('__')})
