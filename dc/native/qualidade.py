"""Gate conservador: certificação só ocorre com todas as evidências exigidas."""
from __future__ import annotations

from . import catalogo, evidencias
from .estado import EstadoProjeto

OBRIGATORIAS = frozenset({"build_reproduzivel", "execucao_nativa", "campanha", "desempenho_deck", "saves_recuperacao", "controles", "audio", "integridade_grafica", "sessao_prolongada", "sem_defeito_critico", "seguranca", "instalacao_rollback"})


def pendencias(paths, projeto: str) -> set[str]:
    presentes = {e["tipo"] for e in evidencias.listar(paths, projeto) if e.get("sha256")}
    return OBRIGATORIAS - presentes


def certificar(paths, projeto: str) -> dict:
    faltam = pendencias(paths, projeto)
    if faltam:
        raise ValueError("Quality Gate recusou certificação; faltam: " + ", ".join(sorted(faltam)))
    atual = catalogo.obter(paths, projeto)
    if atual["estado"] != EstadoProjeto.EM_VALIDACAO:
        raise ValueError("certificação exige estado EM_VALIDACAO")
    return catalogo.mudar_estado(paths, projeto, EstadoProjeto.CERTIFICADO, permitido_certificar=True)
