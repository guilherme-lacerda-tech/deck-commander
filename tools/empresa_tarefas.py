"""Delegar trabalho às IAs locais e gratuitas da Empresa Virtual (Codex, Claude ou o dono), sem depender de sessão.

Uso (na raiz de C:\\dev\\dc-retomada; documentação completa em docs/EMPRESA_VIRTUAL_DELEGAR.md):
  python -m tools.empresa_tarefas pedir --frente dc-ports --etapa DELEG-GTF-PITCH --saida dc/gtf_pitch.py \\
         --spec minha_spec.md --oraculo meu_teste.py [--contexto dc/gtf_dds.py] [--ia ollama|ps4|nuvem] [--prioridade 60]
  python -m tools.empresa_tarefas status [--solicitante codex] [--frente dc-ports]
  python -m tools.empresa_tarefas resultado <id>
  python -m tools.empresa_tarefas cancelar <id>

(tools/delegar.py é a ferramenta antiga, síncrona, que roda o teste fora do sandbox: não use para código de IA.)

O que acontece: spec e oráculo são copiados para o repositório (specs/delegadas/, tests/test_deleg_*.py) e para os
slots das IAs, com commit "Delega ..."; a tarefa entra na fila única (cota dinâmica por projeto). O worker gera o
módulo, roda o oráculo isolado (WSL/bubblewrap, sem HOME nem rede); aprovado vai para <base>/aprovados/<id>/ e o
publicador só integra depois do PORTÃO (nenhuma função existente removida + suíte completa sem falha nova).
O solicitante NÃO pode mudar o oráculo depois de delegado: refazer = nova etapa.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from dc.native import fila, projetos  # noqa: E402

BASE = Path(os.environ.get("DC_EMPRESA_BASE", r"C:\dev\dc-consolida\work\retomada-local"))
MODELOS = {"ollama": "ollama:qwen2.5-coder:7b", "ps4": "ps4-27b", "nuvem": "nuvem:auto"}


def _paths(base: Path) -> SimpleNamespace:
    return SimpleNamespace(state=base / "estado")


def _slots(base: Path) -> dict[str, Path]:
    try:
        return {k: Path(v) for k, v in json.loads((base / "slots.json").read_text("utf-8")).items()}
    except (OSError, ValueError):
        return {}


def pedir(base: Path, repo: Path, *, frente: str, etapa: str, saida: str, spec: str, oraculo: str,
          contexto: list[str] | None = None, ia: str = "nuvem", prioridade: int = 60, solicitante: str = "codex",
          commit: bool = True) -> dict:
    if frente not in projetos.FRENTES:
        raise ValueError(f"frente desconhecida: {frente} (use {', '.join(projetos.FRENTES)})")
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{3,60}", etapa):
        raise ValueError("etapa: MAIÚSCULAS, números e hífen (ex.: DELEG-GTF-PITCH)")
    if ia not in MODELOS:
        raise ValueError(f"ia: {', '.join(MODELOS)}")
    pacote = "tools" if projetos.FRENTES[frente]["empresa"] == "gl-games" else "dc"
    if not re.fullmatch(rf"{pacote}/[a-z0-9_/]+\.py", saida):
        raise ValueError(f"saída deve ser um módulo dentro de {pacote}/")
    if re.search(r"subprocess|socket|urllib|requests|C:\\\\|/home/", oraculo):
        raise ValueError("oráculo não pode usar rede, processos nem caminhos pessoais")
    compile(oraculo, "<oraculo>", "exec")  # sintaxe já na entrada
    slug = re.sub(r"[^a-z0-9]+", "_", etapa.lower()).strip("_")
    teste_rel, spec_rel = f"tests/test_deleg_{slug}.py", f"specs/delegadas/{slug}.md"
    alvos = {Path(repo)}
    if projetos.FRENTES[frente]["empresa"] == "deck-commander":
        alvos |= set(_slots(base).values())
    for destino in alvos:
        for rel, txt in ((teste_rel, oraculo), (spec_rel, spec)):
            p = destino / rel
            if p.exists() and p.read_text("utf-8") != txt:
                raise ValueError(f"{rel} já existe com outro conteúdo: oráculo delegado é congelado; use outra etapa")
    for destino in alvos:
        for rel, txt in ((teste_rel, oraculo), (spec_rel, spec)):
            p = destino / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(txt, "utf-8")
    # oráculo de trabalho ainda não feito: fora do teste de atualização do Deck até a tarefa ser publicada
    # (o publicador tira da lista e ele vira regressão obrigatória do portão)
    pend = Path(repo) / "tests" / "oraculos_pendentes.txt"
    linhas = pend.read_text("utf-8").splitlines() if pend.is_file() else []
    if Path(teste_rel).name not in linhas:
        pend.parent.mkdir(parents=True, exist_ok=True)
        pend.write_text("\n".join(linhas + [Path(teste_rel).name]) + "\n", "utf-8")
    if commit:
        arqs = [teste_rel, spec_rel, "tests/oraculos_pendentes.txt"]
        subprocess.run(["git", "add", "--", *arqs], cwd=repo, capture_output=True, timeout=30)
        subprocess.run(["git", "commit", "-q", "-m", f"Delega {etapa} ({solicitante} -> {ia}, frente {frente})",
                        "--", *arqs], cwd=repo, capture_output=True, timeout=30)
    orc = {"tipo": "ia_codigo", "spec": spec_rel, "oraculo": teste_rel, "saida": saida, "modelo": MODELOS[ia],
           "contexto": list(contexto or []), "timeout_s": 2400, "pacote": pacote}
    if projetos.FRENTES[frente]["empresa"] != "deck-commander":
        orc["repo"] = str(repo)
    return fila.pedir(_paths(base), "gl" if pacote == "tools" else "dc", frente, etapa, prioridade=prioridade,
                      max_tentativas=3, recurso_preferido=ia, frente=frente, orcamento=orc,
                      criterios_aceite=["oráculo delegado passa no sandbox", "portão: nada removido, suíte sem falha nova"],
                      extras={"solicitante": solicitante, "repositorio": str(repo), "testes": [teste_rel]})


def status(base: Path, solicitante: str | None = None, frente: str | None = None) -> list[dict]:
    out = []
    for t in fila.listar(_paths(base)):
        if solicitante and (t.get("extras") or {}).get("solicitante") != solicitante:
            continue
        if frente and projetos.frente(t) != frente:
            continue
        ap = base / "aprovados" / t["id"] / (t.get("orcamento") or {}).get("saida", "-")
        out.append({"id": t["id"], "frente": projetos.frente(t), "etapa": t["etapa"], "estado": t["estado"],
                    "ia": (t.get("orcamento") or {}).get("modelo"), "tentativas": f"{t['tentativas']}/{t['max_tentativas']}",
                    "erro": (t.get("erro") or "")[-300:] or None, "aprovado": str(ap) if ap.is_file() else None,
                    "atualizado": time.strftime("%d/%m %H:%M", time.localtime(t.get("atualizado_em") or 0))})
    return out


def resultado(base: Path, tid: str) -> dict:
    t = next((x for x in fila.listar(_paths(base)) if x["id"].startswith(tid)), None)
    if not t:
        raise ValueError("tarefa não encontrada")
    orc = t.get("orcamento") or {}
    ap = base / "aprovados" / t["id"] / orc.get("saida", "-")
    log = subprocess.run(["git", "log", "-1", "--format=%h %s", "--fixed-strings", "--grep", f"Publica {t['etapa']} ("],
                         cwd=REPO, capture_output=True, text=True, timeout=20).stdout.strip()
    recusa = None
    try:
        for ln in (base / "estado" / "recusas-portao.jsonl").read_text("utf-8").splitlines():
            r = json.loads(ln)
            if r.get("id") == t["id"]:
                recusa = r["motivo"]
    except (OSError, ValueError):
        pass
    return {"id": t["id"], "etapa": t["etapa"], "estado": t["estado"], "erro": t.get("erro"),
            "aprovado": str(ap) if ap.is_file() else None, "codigo": ap.read_text("utf-8") if ap.is_file() else None,
            "publicado": log or None, "recusado_pelo_portao": recusa}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.empresa_tarefas", description=__doc__.split("\n")[0])
    ap.add_argument("--base", type=Path, default=BASE)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pedir")
    p.add_argument("--frente", required=True)
    p.add_argument("--etapa", required=True)
    p.add_argument("--saida", required=True)
    p.add_argument("--spec", required=True, type=Path)
    p.add_argument("--oraculo", required=True, type=Path)
    p.add_argument("--contexto", default="")
    p.add_argument("--ia", default="nuvem")
    p.add_argument("--prioridade", type=int, default=60)
    p.add_argument("--solicitante", default="codex")
    p.add_argument("--repo", type=Path, default=None)
    s = sub.add_parser("status")
    s.add_argument("--solicitante")
    s.add_argument("--frente")
    r = sub.add_parser("resultado")
    r.add_argument("id")
    c = sub.add_parser("cancelar")
    c.add_argument("id")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "pedir":
            repo = a.repo or Path(projetos.FRENTES.get(a.frente, {}).get("repo", REPO))
            t = pedir(a.base, repo, frente=a.frente, etapa=a.etapa, saida=a.saida, spec=a.spec.read_text("utf-8"),
                      oraculo=a.oraculo.read_text("utf-8"), contexto=[x for x in a.contexto.split(",") if x],
                      ia=a.ia, prioridade=a.prioridade, solicitante=a.solicitante)
            print(json.dumps({"id": t["id"], "estado": t["estado"], "frente": t.get("frente")}, ensure_ascii=False))
        elif a.cmd == "status":
            print(json.dumps(status(a.base, a.solicitante, a.frente), ensure_ascii=False, indent=1))
        elif a.cmd == "resultado":
            print(json.dumps(resultado(a.base, a.id), ensure_ascii=False, indent=1))
        elif a.cmd == "cancelar":
            t = next(x for x in fila.listar(_paths(a.base)) if x["id"].startswith(a.id))
            print(json.dumps(fila.cancelar(_paths(a.base), t["id"]), ensure_ascii=False)[:400])
    except (ValueError, StopIteration) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
