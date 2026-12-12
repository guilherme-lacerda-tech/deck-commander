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
    if not p.is_absolute():
        raise ValueError("caminho inválido")
    return c


def atalho(nome: str, exe: str, perfil: str) -> dict:
    if not nome or not nome.strip():
        raise ValueError("nome vazio")
    exe = _validar_caminho(exe)
    perfil = _validar_caminho(perfil)
    
    exe_abs = Path(exe).resolve()
    perfil_abs = Path(perfil).resolve()
    
    exe_dir = exe_abs.parent
    exe_str = str(exe_dir)
    
    appid = shortcut_appid(f'"{exe}"', nome)
    
    launch_options = (
        "MANGOHUD=1\n"
        f"output_folder={perfil}/bench\n"
        "autostart_log=1\n"
        f"DC_LOG={perfil}/runtime.log\n"
        "%command%"
    )
    
    return {
        "Exe": f'"{exe}"',
        "StartDir": f'"{exe_dir}"',
        "appid": appid,
        "AppName": nome,
        "tags": [COLECAO],
        "LaunchOptions": launch_options,
    }
