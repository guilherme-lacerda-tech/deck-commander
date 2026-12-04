"""Métricas auditáveis da execução local sobre a fila persistente."""
from __future__ import annotations

import time
from pathlib import Path

from ..arquivo_json import gravar, ler


def _arquivo(paths) -> Path:
    return paths.state / "native/orquestracao-metricas.json"


def registrar(paths, *, tarefa_id: str, modelo: str, executor: str, duracao_s: float,
              sucesso: bool, testes: list[str], escalonado_codex: bool = False,
              motivo_escalonamento: str | None = None) -> dict:
    if duracao_s < 0:
        raise ValueError("duração inválida")
    if escalonado_codex and not motivo_escalonamento:
        raise ValueError("escalonamento exige motivo")
    itens = ler(_arquivo(paths), [])
    registro = {
        "tarefa_id": tarefa_id, "modelo": modelo, "executor": executor,
        "duracao_s": duracao_s, "sucesso": bool(sucesso), "testes": list(testes),
        "escalonado_codex": bool(escalonado_codex),
        "motivo_escalonamento": motivo_escalonamento, "registrado_em": time.time(),
    }
    itens.append(registro)
    gravar(_arquivo(paths), itens)
    return registro


def resumo(paths) -> dict:
    itens = ler(_arquivo(paths), [])
    locais = [i for i in itens if not i["escalonado_codex"]]
    sucessos = sum(i["sucesso"] for i in locais)
    return {
        "tarefas": len(itens), "locais": len(locais),
        "codex": len(itens) - len(locais), "sucessos_locais": sucessos,
        "taxa_sucesso_local": None if not locais else sucessos / len(locais),
        "duracao_local_s": sum(i["duracao_s"] for i in locais),
    }
