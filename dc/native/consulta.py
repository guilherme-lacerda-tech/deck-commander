"""Projeção somente-leitura do Native Engine para Commander Play e relatórios."""
from __future__ import annotations

import re
import unicodedata

from . import catalogo, evidencias, pilotos


def _normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto.casefold())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in texto if not unicodedata.combining(c))).strip()


def _projetos_para_titulo(paths, titulo: str) -> list[str]:
    chave = _normalizar(titulo)
    if "ocarina" in chave or "ship of harkinian" in chave:
        bases = ["soh-oot"]
    elif "god of war" in chave:
        bases = ["gow-ps2-comunidade", "gow-ps2-automatico"]
    elif "devil may cry" in chave:
        bases = ["dmc-ps2-automatico"]
    else:
        return []
    projetos = catalogo.listar(paths)
    return [projeto_id for projeto_id, projeto in projetos.items()
            if projeto_id in bases or projeto.get("baseline_nativa") in bases]


def _resumo_evidencia(evidencia: dict) -> dict:
    return {"tipo": evidencia["tipo"], "texto": evidencia["saida"],
            "situacao": evidencia.get("metadados", {}).get("situacao", "comprovado")}


def _projeto(paths, projeto_id: str) -> dict:
    projeto = catalogo.obter(paths, projeto_id)
    registros = [_resumo_evidencia(e) for e in evidencias.listar(paths, projeto_id)]
    return {"id": projeto_id, "titulo": projeto["titulo"], "edicao": projeto["edicao"], "revisao": projeto.get("revisao", ""),
            "origem": projeto["origem"], "estado": projeto["estado"],
            "etapas_comprovadas": [e for e in registros if e["situacao"] == "comprovado"],
            "bloqueios": [e for e in registros if e["situacao"] == "bloqueio"],
            "pendencias": [e for e in registros if e["situacao"] == "pendente"],
            "comparacao": next((e for e in registros if e["tipo"] == "comparacao_estatica"), None),
            "pode_jogar": projeto["estado"] == "CERTIFICADO",
            "pode_instalar_experimental": projeto["estado"] == "EXPERIMENTAL" and bool(projeto.get("instalacao_experimental"))}


def por_titulo(paths, titulo: str) -> dict:
    """Dados seguros para UI: não expõe caminhos locais, comandos ou conteúdo do disco."""
    pilotos.registrar(paths)
    catalogo.listar(paths)
    return {"titulo": titulo, "projetos": [_projeto(paths, projeto_id) for projeto_id in _projetos_para_titulo(paths, titulo)]}


def todos(paths) -> list[dict]:
    pilotos.registrar(paths)
    return [_projeto(paths, projeto_id) for projeto_id in catalogo.listar(paths)]
