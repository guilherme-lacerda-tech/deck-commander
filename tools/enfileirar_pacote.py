"""Importa um pacote de microtarefas (especificação + teste-oráculo) para a fila do worker de IA local.

    python tools/enfileirar_pacote.py <pasta_do_pacote> [--repo C:/dev/dc-retomada]

Pacote: tarefas.json = [{"id", "recurso": "ps4"|"ollama"|"cpu", "modelo", "spec": "specs/x.md",
"oraculo": "tests/test_x.py", "saida": "dc/x.py", "contexto": [...], "prioridade": 0}]. Os oráculos são copiados
para o repositório (nunca sobrescreve um teste existente diferente) e commitados à parte; as specs ficam em
work/retomada-local/specs/<id>.md. Tarefa já enfileirada (mesmo id) não é duplicada.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

BASE = Path(r"C:\dev\dc-consolida\work\retomada-local")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pacote")
    ap.add_argument("--repo", default=r"C:\dev\dc-retomada")
    a = ap.parse_args(argv)
    pac, repo = Path(a.pacote), Path(a.repo)
    sys.path.insert(0, str(repo))
    from dc.native import fila
    paths = SimpleNamespace(state=BASE / "estado")
    tarefas = json.loads((pac / "tarefas.json").read_text(encoding="utf-8"))
    novos_testes = []
    for t in tarefas:
        if t.get("recurso") not in ("ps4", "ollama", "cpu"):
            raise SystemExit(f"{t.get('id')}: recurso inválido")
        destino = repo / t["oraculo"]
        origem = pac / t["oraculo"]
        if destino.exists() and destino.read_bytes() != origem.read_bytes():
            print(f"{t['id']}: oráculo já existe e difere; pulado")
            continue
        if not destino.exists():
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origem, destino)
            novos_testes.append(t["oraculo"])
        spec = BASE / "specs" / f"{t['id']}.md"
        spec.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pac / t["spec"], spec)
        orc = {"tipo": "ia_codigo", "spec": str(spec), "oraculo": t["oraculo"], "saida": t["saida"],
               "modelo": t["modelo"], "contexto": t.get("contexto", []), "timeout_s": t.get("timeout_s", 2400)}
        r = fila.pedir(paths, "dc", "pacote", t["id"], prioridade=t.get("prioridade", 0), max_tentativas=4,
                       recurso_preferido=t["recurso"], orcamento=orc)
        print(f"{t['id']}: {r['estado']} ({t['recurso']})")
    if novos_testes:
        subprocess.run(["git", "add", *novos_testes], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", f"Oráculos importados de {pac.name}"], cwd=repo, check=True)
        print("ATENÇÃO: atualize os workspaces dos slots (git reset --hard <commit>) para os novos oráculos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
