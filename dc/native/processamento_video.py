"""Evidência idempotente do cache de cinemáticas, sem integrar vídeo ao runtime."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import catalogo, evidencias, fila
from .edicoes import Edicao
from .estado import EstadoProjeto

ETAPA = "Remaster: cinemáticas HD em staging"


def ler_cache(arquivo: Path) -> dict:
    """Lê somente o JSON produzido pelo processador; não altera cache nem vídeos."""
    dados = json.loads(Path(arquivo).read_text("utf-8"))
    if not isinstance(dados, dict) or not all(isinstance(nome, str) and isinstance(item, dict) for nome, item in dados.items()):
        raise ValueError("cache de vídeo inválido")
    return dados


def registrar(paths, cache: dict) -> dict:
    """Materializa um snapshot auditável da edição Enhanced ainda não integrada."""
    projeto = catalogo.criar_edicao(paths, "gow-ps2-comunidade", Edicao.ENHANCED)
    if projeto["estado"] == EstadoProjeto.SOLICITADO:
        projeto = catalogo.mudar_estado(paths, projeto["id"], EstadoProjeto.EM_ANALISE)
    tarefa = fila.pedir(paths, projeto["id"], projeto["revisao"], ETAPA)
    bruto = json.dumps(cache, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assinatura = hashlib.sha256(bruto.encode()).hexdigest()
    existentes = evidencias.listar(paths, projeto["id"])
    if not any(e["tipo"] == "cache_cinematicas_hd" and e.get("metadados", {}).get("cache_sha256") == assinatura for e in existentes):
        itens = "; ".join(
            f"{nome}: " + ", ".join(f"{chave}={valor}" for chave, valor in item.items())
            for nome, item in sorted(cache.items())
        )
        evidencias.registrar(
            paths, projeto["id"], "cache_cinematicas_hd", "leitura somente de cache.json",
            f"Snapshot do cache de cinemáticas: {len(cache)} entrada(s). {itens}. Ainda em staging; não integrado ao runtime.",
            metadados={"situacao": "comprovado", "cache_sha256": assinatura, "integrado_ao_runtime": False},
        )
    if not any(e["tipo"] == "integracao_runtime_pendente" for e in existentes):
        evidencias.registrar(
            paths, projeto["id"], "integracao_runtime_pendente", "registro de planejamento",
            "Vídeos HD foram preparados em staging; o runtime ainda lê PSS/PSW do disco e não usa os arquivos externos.",
            metadados={"situacao": "pendente"},
        )
    return {"projeto": projeto, "tarefa": tarefa, "cache_sha256": assinatura, "entradas": len(cache)}


def registrar_arquivo(paths, arquivo: Path) -> dict:
    return registrar(paths, ler_cache(arquivo))
