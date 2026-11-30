"""Contrato das edições de um mesmo port nativo."""
from __future__ import annotations

from enum import StrEnum


class Edicao(StrEnum):
    ORIGINAL = "Original"
    NATIVE = "Native"
    ENHANCED = "Enhanced"
    REMASTERED = "Remastered"
    ULTIMATE = "Ultimate"


APROVADAS = frozenset(Edicao)
ACIMA_DA_NATIVE = frozenset({Edicao.ENHANCED, Edicao.REMASTERED, Edicao.ULTIMATE})


def validar(valor: Edicao | str) -> Edicao:
    """Converte uma edição conhecida, recusando rótulos de marketing livres."""
    try:
        return Edicao(valor)
    except ValueError as erro:
        opcoes = ", ".join(edicao.value for edicao in Edicao)
        raise ValueError(f"edição inválida: {valor!r}; use: {opcoes}") from erro
