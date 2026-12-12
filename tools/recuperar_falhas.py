"""Recupera tarefas ia_codigo que esgotaram tentativas (chamado pelo supervisor a cada ciclo).

Para cada etapa-base cuja rodada mais recente FALHOU e nenhuma outra rodada está viva ou concluída,
cria a próxima refação `<base>-rN` herdando o último erro e o último código (cópia em
<base>/herancas/), trocando de modelo:
    r2: ollama qwen3-coder:30b · r3: ps4 Bonsai 27B · r4: ollama qwen3-coder:30b
Depois de r4 a etapa fica em `<base>/revisao_oraculo.json` para o próximo pedido ao ChatGPT
(spec/oráculo possivelmente ambíguos), sem gerar mais tentativas.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

BASE = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local"))
REPO = Path(__file__).resolve().parents[1]
ROTACAO = {2: ("nuvem", "nuvem:auto"), 3: ("ollama", "ollama:qwen3-coder:30b"), 4: ("ps4", "ps4-27b")}  # nuvem grátis no 1º reparo (11/12)
MAX_RODADA = 4


def _base(etapa: str) -> tuple[str, int]:
    m = re.match(r"^(.*)-r(\d+)$", etapa)
    return (m.group(1), int(m.group(2))) if m else (etapa, 1)


def recuperar(base: Path, slots: dict[str, Path], fila) -> dict:
    paths = SimpleNamespace(state=base / "estado")
    tarefas = fila.listar(paths)
    grupos: dict[str, list] = {}
    for t in tarefas:
        if (t.get("orcamento") or {}).get("tipo") != "ia_codigo":
            continue
        b, n = _base(t["etapa"])
        grupos.setdefault(b, []).append((n, t))
    rel = {"criadas": [], "revisao": []}
    revisao_p = base / "revisao_oraculo.json"
    revisao = json.loads(revisao_p.read_text(encoding="utf-8")) if revisao_p.exists() else {}
    substituidas = {v for t in tarefas if t["estado"] != "FALHOU"
                    for v in ((t.get("orcamento") or {}).get("substitui") or [])}
    for b, lista in grupos.items():
        if any(t["estado"] != "FALHOU" for _, t in lista) or b in substituidas:
            continue  # viva/concluída, ou já há rota substituta em andamento
        n, ult = max(lista, key=lambda x: x[0])
        if n >= MAX_RODADA:
            if b not in revisao:
                revisao[b] = {"rodadas": n, "erro": (ult.get("erro") or "")[-3000:],
                              "oraculo": ult["orcamento"]["oraculo"], "saida": ult["orcamento"]["saida"]}
                rel["revisao"].append(b)
            continue
        prox = n + 1
        recurso, modelo = ROTACAO.get(prox, ROTACAO[MAX_RODADA])
        orc = dict(ult["orcamento"])
        orc["modelo"] = modelo
        orc["herda_erro"] = ult.get("erro") or ""
        orc.pop("herda_codigo", None)
        origem = Path(slots.get(ult.get("recurso_preferido") or "", "")) / orc["saida"]
        if origem.is_file():
            destino = base / "herancas" / f"{b}-r{prox}.py"
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origem, destino)
            orc["herda_codigo"] = str(destino)
        novo = fila.pedir(paths, ult["projeto"], ult["edicao"], f"{b}-r{prox}", prioridade=ult.get("prioridade", 0) + 1,
                          max_tentativas=4, recurso_preferido=recurso, orcamento=orc)
        rel["criadas"].append(novo["etapa"])
    if rel["revisao"]:
        revisao_p.write_text(json.dumps(revisao, ensure_ascii=False, indent=1), encoding="utf-8")
    return rel


def main_silencioso() -> dict:
    sys.path.insert(0, str(REPO))
    from dc.native import fila
    slots = json.loads((BASE / "slots.json").read_text(encoding="utf-8"))
    return recuperar(BASE, {k: Path(v) for k, v in slots.items()}, fila)


if __name__ == "__main__":
    print(json.dumps(main_silencioso(), ensure_ascii=False))
