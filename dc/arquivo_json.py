"""Ler/gravar JSON do Deck Commander (antes copiado igual em 6 módulos — revisão de lançamento 12/11/2026)."""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path


def ler(p: Path, padrao):
    """Conteúdo do arquivo, ou `padrao` se ele não existe ou está ilegível."""
    try:
        return json.loads(Path(p).read_text("utf-8"))
    except (OSError, ValueError):
        return padrao


def gravar(p: Path, dados) -> None:
    """Grava de uma vez (arquivo temporário + troca): quem lê nunca vê o arquivo pela metade."""
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".{os.getpid()}.{threading.get_ident()}.tmp")  # único por thread
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), "utf-8")
    # Windows: a troca falha com "Acesso negado" se outro processo está lendo o destino naquele instante
    # (derrubou o worker em 05/12 e o integrador em 13/12). Tenta de novo por até ~30 s antes de desistir;
    # se desistir, apaga o temporário (sobras de 2,3 MB ficavam na pasta da fila).
    limite = time.monotonic() + 30
    pausa = 0.05
    while True:
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            if time.monotonic() >= limite:
                try:
                    tmp.unlink()
                except OSError:
                    pass
                raise
            time.sleep(pausa)
            pausa = min(pausa * 1.5, 0.5)
