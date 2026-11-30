"""Fluxo deliberado para instalar uma edição experimental já preparada."""
from __future__ import annotations

from pathlib import Path

from . import catalogo, evidencias, instalar
from .estado import EstadoProjeto


def instalar_experimental(paths, projeto_id: str, *, confirmar: bool, instalador=instalar.instalar) -> dict:
    """Instala lateralmente só após confirmação booleana explícita da interface."""
    if confirmar is not True:
        raise ValueError("a instalação experimental exige confirmação explícita")
    projeto = catalogo.obter(paths, projeto_id)
    if projeto["estado"] != EstadoProjeto.EXPERIMENTAL:
        raise ValueError("somente uma edição em EXPERIMENTAL pode ser instalada por este fluxo")
    plano = projeto.get("instalacao_experimental")
    if not plano:
        raise ValueError("não há pacote experimental preparado para esta edição")
    resultado = instalador(paths, Path(plano["pacote"]), plano["port_id"], projeto["titulo"], plano["executavel"])
    evidencias.registrar(paths, projeto_id, "instalacao_experimental", "Commander Play: instalação experimental confirmada",
                         "Instalação experimental lateral solicitada; não altera a opção padrão de jogar.",
                         metadados={"situacao": "comprovado", "game_id": resultado.get("game_id", "")})
    return resultado
