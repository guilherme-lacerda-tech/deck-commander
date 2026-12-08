import os
import re
from pathlib import Path

def comando(jogo: str, iso: Path, raiz: Path) -> dict:
    if not re.fullmatch(r'[a-z0-9_-]+', jogo):
        raise ValueError("jogo inválido")
    if not iso.exists() or iso.is_symlink():
        raise ValueError("iso inválido")
    if not raiz.exists() or raiz.is_symlink():
        raise ValueError("raiz inválido")
    if not (raiz / 'scripts' / 'port.sh').exists() or (raiz / 'scripts' / 'port.sh').is_symlink():
        raise ValueError("scripts/port.sh inválido")
    cwd = str(raiz.resolve())
    argv = ['bash', 'scripts/port.sh', jogo, str(iso.resolve()), '--native-only']
    return {'cwd': cwd, 'argv': argv}
