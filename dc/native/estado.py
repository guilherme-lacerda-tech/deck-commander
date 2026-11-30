"""Estados e transições explícitas da diretriz Native Engine §9."""
from __future__ import annotations

from enum import StrEnum


class EstadoProjeto(StrEnum):
    SOLICITADO = "SOLICITADO"
    EM_ANALISE = "EM_ANALISE"
    VIABILIDADE_EM_ESTUDO = "VIABILIDADE_EM_ESTUDO"
    EM_ENGENHARIA = "EM_ENGENHARIA"
    COMPILANDO = "COMPILANDO"
    EXPERIMENTAL = "EXPERIMENTAL"
    EM_OTIMIZACAO = "EM_OTIMIZACAO"
    EM_VALIDACAO = "EM_VALIDACAO"
    BLOQUEADO = "BLOQUEADO"
    CERTIFICADO = "CERTIFICADO"


_TRANSICOES = {
    EstadoProjeto.SOLICITADO: {EstadoProjeto.EM_ANALISE, EstadoProjeto.BLOQUEADO},
    EstadoProjeto.EM_ANALISE: {EstadoProjeto.VIABILIDADE_EM_ESTUDO, EstadoProjeto.BLOQUEADO},
    EstadoProjeto.VIABILIDADE_EM_ESTUDO: {EstadoProjeto.EM_ENGENHARIA, EstadoProjeto.BLOQUEADO},
    EstadoProjeto.EM_ENGENHARIA: {EstadoProjeto.COMPILANDO, EstadoProjeto.BLOQUEADO},
    EstadoProjeto.COMPILANDO: {EstadoProjeto.EXPERIMENTAL, EstadoProjeto.EM_ENGENHARIA, EstadoProjeto.BLOQUEADO},
    EstadoProjeto.EXPERIMENTAL: {EstadoProjeto.EM_OTIMIZACAO, EstadoProjeto.EM_VALIDACAO, EstadoProjeto.BLOQUEADO},
    EstadoProjeto.EM_OTIMIZACAO: {EstadoProjeto.EM_VALIDACAO, EstadoProjeto.BLOQUEADO},
    EstadoProjeto.EM_VALIDACAO: {EstadoProjeto.EM_OTIMIZACAO, EstadoProjeto.BLOQUEADO, EstadoProjeto.CERTIFICADO},
    EstadoProjeto.BLOQUEADO: {EstadoProjeto.EM_ANALISE, EstadoProjeto.VIABILIDADE_EM_ESTUDO, EstadoProjeto.EM_ENGENHARIA},
    EstadoProjeto.CERTIFICADO: {EstadoProjeto.EM_ENGENHARIA, EstadoProjeto.BLOQUEADO},
}


def pode_transicionar(origem: EstadoProjeto | str, destino: EstadoProjeto | str) -> bool:
    """Informa se a transição ordinária é permitida; certificação é validada no gate."""
    return EstadoProjeto(destino) in _TRANSICOES[EstadoProjeto(origem)]


def exigir_transicao(origem: EstadoProjeto | str, destino: EstadoProjeto | str) -> None:
    if not pode_transicionar(origem, destino):
        raise ValueError(f"transição inválida: {origem} -> {destino}")
