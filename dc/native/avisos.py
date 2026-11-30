"""Avisos idempotentes sobre mudanças observáveis do Native Engine."""
from __future__ import annotations

from ..arquivo_json import gravar, ler
from . import catalogo, evidencias

ARQUIVO = "native/avisos.json"


def _arquivo(paths):
    return paths.state / ARQUIVO


def _foto(paths) -> dict:
    """Estado mínimo para aviso; não expõe comandos, caminhos ou saída proprietária."""
    projetos = catalogo.listar(paths)
    return {projeto_id: {
        "estado": projeto["estado"],
        "evidencias": [registro["sha256"] for registro in evidencias.listar(paths, projeto_id)],
    } for projeto_id, projeto in projetos.items()}


def coletar(paths) -> list[str]:
    """Retorna apenas as novidades desde a última observação e avança o marcador.

    A primeira leitura somente estabelece a base. Assim, ligar o bot não republica o
    histórico inteiro, e uma mesma evidência (mesmo SHA-256) nunca é avisada duas vezes.
    """
    atual = _foto(paths)
    anterior = ler(_arquivo(paths), None)
    gravar(_arquivo(paths), atual)
    if anterior is None:
        return []
    avisos = []
    for projeto_id in sorted(atual):
        novo = atual[projeto_id]
        velho = anterior.get(projeto_id, {})
        titulo = catalogo.obter(paths, projeto_id)["titulo"]
        if velho.get("estado") and velho["estado"] != novo["estado"]:
            avisos.append(f"⚙️ Port nativo: {titulo} agora está em {novo['estado']}.")
        conhecidas = set(velho.get("evidencias", []))
        for sha in dict.fromkeys(novo["evidencias"]):
            if sha not in conhecidas:
                avisos.append(f"📎 Port nativo: nova evidência em {titulo} ({sha[:12]}).")
    return avisos
