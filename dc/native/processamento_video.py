"""Evidência idempotente do cache de cinemáticas, sem integrar vídeo ao runtime."""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

from . import catalogo, evidencias, fila
from .edicoes import Edicao
from .estado import EstadoProjeto

ETAPA = "Remaster: cinemáticas HD em staging"
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_RESOLUCAO = re.compile(r"[1-9]\d{1,4}x[1-9]\d{1,4}\Z")


def ler_cache(arquivo: Path) -> dict:
    """Lê somente o JSON produzido pelo processador; não altera cache nem vídeos."""
    dados = json.loads(Path(arquivo).read_text("utf-8"))
    if not isinstance(dados, dict) or not all(isinstance(nome, str) and isinstance(item, dict) for nome, item in dados.items()):
        raise ValueError("cache de vídeo inválido")
    return dados


def _sha256(arquivo: Path) -> str:
    digest = hashlib.sha256()
    with arquivo.open("rb") as origem:
        for bloco in iter(lambda: origem.read(1024 * 1024), b""):
            digest.update(bloco)
    return digest.hexdigest()


def validar_artefatos(raiz: Path, cache: dict) -> None:
    """Confere o cache que será promovido a evidência, sem integrar o vídeo.

    O processador pode manter um snapshot histórico sem seus MP4s ao lado, mas
    uma leitura nova de ``cache.json`` só é evidência se os artefatos locais
    existem, não escapam da pasta de staging e ainda têm o hash declarado.
    """
    base = Path(raiz).resolve()
    for nome, item in cache.items():
        if not isinstance(nome, str) or not nome or not isinstance(item, dict):
            raise ValueError("entrada de cache inválida")
        arquivo = item.get("arquivo")
        esperado = item.get("sha256_saida")
        if not isinstance(arquivo, str) or Path(arquivo).name != arquivo or not arquivo.endswith(".mp4"):
            raise ValueError(f"arquivo de saída inseguro: {nome}")
        if not isinstance(esperado, str) or not _SHA256.fullmatch(esperado):
            raise ValueError(f"hash de saída inválido: {nome}")
        if not isinstance(item.get("quadros"), int) or isinstance(item["quadros"], bool) or item["quadros"] <= 0:
            raise ValueError(f"contagem de quadros inválida: {nome}")
        for campo in ("segundos", "fps_processamento"):
            valor = item.get(campo)
            if not isinstance(valor, (int, float)) or isinstance(valor, bool) or not math.isfinite(valor) or valor <= 0:
                raise ValueError(f"{campo} inválido: {nome}")
        if not all(isinstance(item.get(campo), str) and _RESOLUCAO.fullmatch(item[campo])
                   for campo in ("entrada", "saida")):
            raise ValueError(f"resolução inválida: {nome}")
        destino = (base / arquivo).resolve()
        if base not in destino.parents or not destino.is_file():
            raise ValueError(f"artefato ausente ou fora do staging: {nome}")
        if _sha256(destino) != esperado:
            raise ValueError(f"hash divergente do artefato: {nome}")
    for nome, item in cache.items():
        origem = item.get("reaproveitado_de")
        if origem is None:
            continue
        if not isinstance(origem, str) or origem not in cache:
            raise ValueError(f"origem de reaproveitamento inválida: {nome}")
        base_item = cache[origem]
        if any(item[campo] != base_item[campo] for campo in ("chave", "arquivo", "sha256_saida")):
            raise ValueError(f"reaproveitamento divergente: {nome}")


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
    cache = ler_cache(arquivo)
    validar_artefatos(Path(arquivo).parent, cache)
    return registrar(paths, cache)
