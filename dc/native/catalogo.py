"""Cadastro persistente dos projetos nativos, sem dados ou executáveis do jogo."""
from __future__ import annotations

import time
from pathlib import Path

from ..arquivo_json import gravar, ler
from .edicoes import ACIMA_DA_NATIVE, Edicao, validar
from .estado import EstadoProjeto, exigir_transicao

ARQUIVO = "native/projetos.json"
PROJETOS_INICIAIS = (
    {"id": "soh-oot", "titulo": "Ship of Harkinian — Zelda: Ocarina of Time", "revisao": "NTSC 1.2", "metodo": "port de fonte", "origem": "comunidade"},
    {"id": "gow-ps2-comunidade", "titulo": "God of War", "revisao": "PS2", "metodo": "recompilação estática", "origem": "comunidade"},
    {"id": "gow-ps2-vnnc1", "titulo": "God of War", "revisao": "NTSC-U SCUS-97399", "metodo": "recompilação estática", "origem": "comunidade"},
    {"id": "gow-ps2-automatico", "titulo": "God of War", "revisao": "PS2", "metodo": "recompilação estática", "origem": "automático"},
    {"id": "dmc-ps2-automatico", "titulo": "Devil May Cry 1 / Devil May Cry 3 Special Edition", "revisao": "PS2", "metodo": "recompilação estática", "origem": "automático"},
)


def _arquivo(paths) -> Path:
    return paths.state / ARQUIVO


def inicializar(paths) -> dict:
    """Cria uma vez o cadastro inicial; nunca sobrescreve decisões posteriores."""
    arquivo = _arquivo(paths)
    dados = ler(arquivo, {})
    mudou = False
    for projeto_id, projeto in dados.items():
        # Migração dos registros da etapa 1: "edicao" antes significava revisão
        # de mídia (PS2/NTSC), não a edição publicada do port.
        if projeto.get("edicao") not in {edicao.value for edicao in Edicao}:
            projeto.setdefault("revisao", projeto.get("edicao", ""))
            projeto["edicao"] = Edicao.NATIVE
            projeto.setdefault("baseline_nativa", projeto_id)
            mudou = True
    for projeto in PROJETOS_INICIAIS:
        if projeto["id"] not in dados:
            agora = time.time()
            dados[projeto["id"]] = {**projeto, "edicao": Edicao.NATIVE, "baseline_nativa": projeto["id"],
                                      "estado": EstadoProjeto.EM_ENGENHARIA, "criado_em": agora, "atualizado_em": agora}
            mudou = True
    if mudou:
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


def criar_edicao(paths, baseline_id: str, edicao: Edicao | str) -> dict:
    """Cria variante separada, mantendo a baseline Native como outro registro."""
    dados = inicializar(paths)
    base = dados.get(baseline_id)
    if base is None or base["edicao"] != Edicao.NATIVE:
        raise ValueError("a baseline informada precisa ser uma Native Edition")
    variante = validar(edicao)
    if variante is Edicao.NATIVE:
        raise ValueError("a baseline Native já é um projeto separado")
    projeto_id = f"{baseline_id}--{variante.value.casefold()}"
    if projeto_id not in dados:
        agora = time.time()
        dados[projeto_id] = {key: value for key, value in base.items() if key not in {"estado", "criado_em", "atualizado_em"}}
        dados[projeto_id].update(id=projeto_id, edicao=variante, baseline_nativa=baseline_id,
                                 estado=EstadoProjeto.SOLICITADO, criado_em=agora, atualizado_em=agora)
        gravar(_arquivo(paths), dados)
    return dados[projeto_id]


def configurar_instalacao_experimental(paths, projeto_id: str, *, pacote: str, port_id: str, executavel: str) -> dict:
    """Registra o pacote já conferido que uma edição experimental poderá instalar.

    Não instala nem aceita dados vindos do Play. O pacote é configurado pela
    engenharia antes de a edição entrar em EXPERIMENTAL.
    """
    if not pacote or not port_id or not executavel:
        raise ValueError("pacote experimental incompleto")
    dados = inicializar(paths)
    try:
        projeto = dados[projeto_id]
    except KeyError as erro:
        raise ValueError(f"projeto nativo desconhecido: {projeto_id}") from erro
    projeto["instalacao_experimental"] = {"pacote": pacote, "port_id": port_id, "executavel": executavel}
    projeto["atualizado_em"] = time.time()
    gravar(_arquivo(paths), dados)
    return projeto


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
    if estado is EstadoProjeto.CERTIFICADO and projeto["edicao"] in ACIMA_DA_NATIVE:
        baseline = dados[projeto["baseline_nativa"]]
        if baseline["estado"] != EstadoProjeto.CERTIFICADO:
            raise ValueError("edição acima de Native exige Native Edition certificada")
    projeto["estado"] = estado
    projeto["atualizado_em"] = time.time()
    gravar(_arquivo(paths), dados)
    return projeto
