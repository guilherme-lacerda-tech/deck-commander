"""Evidência auditável de comandos, sem executar os comandos registrados."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

from ..arquivo_json import gravar, ler


def _seguro(projeto: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in projeto)


def arquivo(paths, projeto: str) -> Path:
    return paths.state / "native" / _seguro(projeto) / "evidencias" / "registro.json"


def registrar(paths, projeto: str, tipo: str, comando: str, saida: str, *, data: float | None = None, metadados: dict | None = None) -> dict:
    """Registra texto e SHA-256; não roda comando nem contém conteúdo proprietário."""
    data = time.time() if data is None else data
    bruto = saida.encode("utf-8")
    evidencia = {"tipo": tipo, "comando": comando, "saida": saida, "sha256": hashlib.sha256(bruto).hexdigest(), "data": data,
                 "metadados": metadados or {}}
    destino = arquivo(paths, projeto)
    dados = ler(destino, [])
    dados.append(evidencia)
    gravar(destino, dados)
    return evidencia


def listar(paths, projeto: str) -> list[dict]:
    return ler(arquivo(paths, projeto), [])
