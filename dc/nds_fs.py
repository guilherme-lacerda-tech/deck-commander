"""Ponte: M02-08-nds_fs satisfeita pela rota M07-09-nds_fs_v3 (dc.nds_fs_v3)."""
import importlib as _importlib

_m = _importlib.import_module("dc.nds_fs_v3")
globals().update({k: v for k, v in vars(_m).items() if not k.startswith('__')})
