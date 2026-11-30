"""Relatório Markdown gerado a partir do catálogo e das evidências persistentes."""
from __future__ import annotations

from pathlib import Path

from . import consulta


def destino_padrao() -> Path:
    return Path(__file__).resolve().parents[2] / "docs" / "native-engine" / "STATUS.md"


def gerar(paths, destino: Path | None = None) -> Path:
    destino = destino or destino_padrao()
    linhas = ["# Status — Native Engine", "", "Gerado por `python -m dc.native relatorio` a partir do catálogo e das evidências persistentes.",
              "Nenhum projeto abaixo é certificado sem o Quality Gate completo.", ""]
    for projeto in consulta.todos(paths):
        linhas.extend([f"## {projeto['titulo']} — {projeto['origem']}", "", f"- Estado: `{projeto['estado']}`", f"- Edição: {projeto['edicao']}", f"- Revisão de origem: {projeto['revisao']}"])
        for titulo, chave in (("Etapas comprovadas", "etapas_comprovadas"), ("Bloqueios", "bloqueios"), ("Pendências", "pendencias")):
            if projeto[chave]:
                linhas.extend([f"- {titulo}:"] + [f"  - {item['texto']}" for item in projeto[chave]])
        if projeto["comparacao"]:
            linhas.append(f"- Comparação: {projeto['comparacao']['texto']}")
        linhas.append("")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(linhas).rstrip() + "\n", "utf-8")
    return destino
