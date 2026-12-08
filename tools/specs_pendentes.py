"""Aplica specs revisadas adiadas quando a etapa (e suas refações) não está em execução.

Arquivo de controle: <BASE>/specs/_specs_pendentes.json = [{"base": "M02-12-x", "origem": "<caminho .md>"}]
Antes de sobrescrever, guarda a spec anterior em specs/_antes_revisao/.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

BASE = Path(r"C:\dev\dc-consolida\work\retomada-local")
REPO = Path(__file__).resolve().parents[1]


def _base_da_etapa(etapa: str) -> str:
    partes = etapa.rsplit("-r", 1)
    return partes[0] if len(partes) == 2 and partes[1].isdigit() else etapa


def aplicar(base: Path = BASE, tarefas: list | None = None) -> list[str]:
    ctl = base / "specs" / "_specs_pendentes.json"
    if not ctl.exists():
        return []
    pend = json.loads(ctl.read_text(encoding="utf-8"))
    if tarefas is None:
        sys.path.insert(0, str(REPO))
        from dc.native import fila
        tarefas = fila._ler(SimpleNamespace(state=base / "estado"))
    ativos = {_base_da_etapa(t["etapa"]) for t in tarefas if t.get("estado") == "EM_EXECUCAO"}
    feitos, resto = [], []
    for p in pend:
        origem = Path(p["origem"])
        if p["base"] in ativos or not origem.exists():
            resto.append(p)
            continue
        alvo = base / "specs" / f"{p['base']}.md"
        bk = base / "specs" / "_antes_revisao"
        bk.mkdir(exist_ok=True)
        if alvo.exists() and not (bk / alvo.name).exists():
            shutil.copy2(alvo, bk / alvo.name)
        shutil.copy2(origem, alvo)
        feitos.append(p["base"])
    ctl.write_text(json.dumps(resto, ensure_ascii=False, indent=1), encoding="utf-8")
    return feitos


def main_silencioso() -> list[str]:
    return aplicar()
