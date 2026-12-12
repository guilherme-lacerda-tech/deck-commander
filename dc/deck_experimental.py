from __future__ import annotations

import os
import re
import sys
import zlib
from pathlib import Path

from dc.vdf import shortcut_appid

COLECAO = "COMMANDER — TESTES EXPERIMENTAIS"


def _validar_caminho(c: str) -> str:
    if not c:
        raise ValueError("caminho vazio")
    p = Path(c)
    if ".." in p.parts:
        raise ValueError("caminho contém '..'")
    if not p.is_absolute() and not p.is_relative():
        raise ValueError("caminho inválido")
    return c


def atalho(nome: str, exe: str, perfil: str) -> dict:
    if not nome:
        raise ValueError("nome vazio")
    exe = _validar_caminho(exe)
    perfil = _validar_caminho(perfil)
    
    exe_abs = Path(exe).resolve()
    perfil_abs = Path(perfil).resolve()
    
    exe_dir = exe_abs.parent
    exe_str = str(exe_dir)
    
    appid = shortcut_appid(f'"{exe}"', nome)
    
    return {
        "Exe": f'"{exe}"',
        "StartDir": f'"{exe_dir}"',
        "appid": appid,
        "AppName": nome,
        "tags": [COLECAO],
        "LaunchOptions": "MANGOHUD=1\nDC_LOG=1",
    }
