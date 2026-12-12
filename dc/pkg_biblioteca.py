"""Regras puras para identificar conteúdos e construir caminhos da biblioteca.

Este módulo não abre arquivos nem escolhe uma procedência.  Ele somente impede
que metadados inválidos ou nomes perigosos cheguem ao importador PS3/PS4.
"""
from __future__ import annotations

import re


_RESERVADOS = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {
    f"LPT{i}" for i in range(1, 10)
}


def nome_seguro(texto: str) -> str:
    """Devolve um único componente de caminho seguro para Windows e POSIX."""
    texto = str(texto)
    nome = "".join("_" if (caractere in '<>:\"/\\|?*' or ord(caractere) < 32) else caractere
                   for caractere in texto)
    nome = re.sub(r" {2,}", " ", nome).strip(" .")[:80].rstrip(" .")
    if nome in ("", ".", ".."):
        return "_"
    if nome.split(".", 1)[0].upper() in _RESERVADOS:
        return "_" + nome
    return nome


def title_id_valido(title_id: str) -> bool:
    return isinstance(title_id, str) and re.fullmatch(r"[A-Z]{4}\d{5}", title_id) is not None


def tipo_conteudo(plataforma: str, categoria: str | None) -> str | None:
    if plataforma == "ps4":
        return {"gd": "base", "gp": "atualizacao", "ac": "dlc"}.get((categoria or "").lower())
    if plataforma == "ps3":
        return {"dg": "base", "hg": "base", "gd": "atualizacao"}.get((categoria or "").lower())
    raise ValueError("plataforma")


def caminho(plataforma: str, title_id: str, titulo: str, versao: str, tipo: str, extra: str = "") -> str:
    """Monta um caminho relativo de biblioteca, validando toda entrada externa."""
    if plataforma not in ("ps3", "ps4"):
        raise ValueError("plataforma")
    if not title_id_valido(title_id):
        raise ValueError("title_id")
    if not isinstance(versao, str) or re.fullmatch(r"\d{2}\.\d{2}", versao) is None:
        raise ValueError("versao")
    nome = nome_seguro(titulo) if titulo else title_id
    if tipo == "base":
        return f"{title_id}/{nome}/{versao}"
    if tipo == "atualizacao":
        return f"{title_id}/{nome}/{versao}-atualizacao"
    if tipo == "dlc":
        if not extra:
            raise ValueError("extra")
        return f"{title_id}/{nome}/dlc/{nome_seguro(extra)}"
    raise ValueError("tipo")
