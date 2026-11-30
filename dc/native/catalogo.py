"""Cadastro persistente dos projetos nativos, sem dados ou executáveis do jogo."""
from __future__ import annotations

import time
from pathlib import Path

from ..arquivo_json import gravar, ler
from .estado import EstadoProjeto, exigir_transicao

ARQUIVO = "native/projetos.json"
PROJETOS_INICIAIS = (
    {"id": "soh-oot", "titulo": "Ship of Harkinian — Zelda: Ocarina of Time", "edicao": "NTSC 1.2", "metodo": "port de fonte", "origem": "comunidade"},
    {"id": "gow-ps2-comunidade", "titulo": "God of War", "edicao": "PS2", "metodo": "recompilação estática", "origem": "comunidade"},
    {"id": "gow-ps2-automatico", "titulo": "God of War", "edicao": "PS2", "metodo": "recompilação estática", "origem": "automático"},
    {"id": "dmc-ps2-automatico", "titulo": "Devil May Cry 1 / Devil May Cry 3 Special Edition", "edicao": "PS2", "metodo": "recompilação estática", "origem": "automático"},
)


def _arquivo(paths) -> Path:
    return paths.state / ARQUIVO


def inicializar(paths) -> dict:
    """Cria uma vez o cadastro inicial; nunca sobrescreve decisões posteriores."""
    arquivo = _arquivo(paths)
    dados = ler(arquivo, {})
    for projeto in PROJETOS_INICIAIS:
        dados.setdefault(projeto["id"], {**projeto, "estado": EstadoProjeto.EM_ENGENHARIA, "criado_em": time.time(), "atualizado_em": time.time()})
    gravar(arquivo, dados)
    return dados


def listar(paths) -> dict:
    return inicializar(paths)


def obter(paths, projeto_id: str) -> dict:
    dados = inicializar(paths)
    try:
        return dados[projeto_id]
    except KeyError as erro:
        raise ValueError(f"projeto nativo desconhecido: {projeto_id}") from erro


def mudar_estado(paths, projeto_id: str, destino: EstadoProjeto | str, *, permitido_certificar: bool = False) -> dict:
    dados = inicializar(paths)
    try:
        projeto = dados[projeto_id]
    except KeyError as erro:
        raise ValueError(f"projeto nativo desconhecido: {projeto_id}") from erro
    estado = EstadoProjeto(destino)
    exigir_transicao(projeto["estado"], estado)
    if estado is EstadoProjeto.CERTIFICADO and not permitido_certificar:
        raise ValueError("CERTIFICADO exige aprovação do Quality Gate")
    projeto["estado"] = estado
    projeto["atualizado_em"] = time.time()
    gravar(_arquivo(paths), dados)
    return projeto
