"""Registro compacto de ações da retomada local (work/retomada-local/acoes.jsonl + RESUMO.md).

Uso:
  python tools/retomada_acao.py registrar --id I02 --status PASSOU --executor "ps4-9b" --maquina notebook \
      --arquivos a.py b.py --teste "pytest ..." --resultado "..." --duracao 12.3 --evidencia caminho --proxima "I03"
  python tools/retomada_acao.py resumo
Status válidos: REUTILIZADO, PASSOU, PARCIAL, FALHOU, BLOQUEADO, PENDENTE. PASSOU exige --evidencia.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
from collections import Counter
from pathlib import Path

STATUS = ("REUTILIZADO", "PASSOU", "PARCIAL", "FALHOU", "BLOQUEADO", "PENDENTE")


def base_dir() -> Path:
    env = os.environ.get("DC_RETOMADA_DIR")
    if env:
        return Path(env)
    return Path(r"C:\dev\dc-consolida\work\retomada-local") if os.name == "nt" else Path("work/retomada-local")


def registrar(d: Path, linha: dict) -> dict:
    if linha.get("status") not in STATUS:
        raise ValueError(f"status inválido: {linha.get('status')}")
    if linha["status"] == "PASSOU" and not linha.get("evidencia"):
        raise ValueError("PASSOU exige evidência")
    linha = {"ts": _dt.datetime.now().isoformat(timespec="seconds"), **linha}
    d.mkdir(parents=True, exist_ok=True)
    with (d / "acoes.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return linha


def ler(d: Path) -> list[dict]:
    p = d / "acoes.jsonl"
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def resumo(d: Path) -> str:
    acoes = ler(d)
    ultimo: dict[str, dict] = {}
    for a in acoes:
        ultimo[a["id"]] = a
    cont = Counter(a["status"] for a in ultimo.values())
    linhas = ["# Retomada local — resumo", "",
              f"Atualizado: {_dt.datetime.now().isoformat(timespec='minutes')} · ações registradas: {len(acoes)} · tarefas: {len(ultimo)}",
              "", "Status por tarefa: " + ", ".join(f"{k} {v}" for k, v in sorted(cont.items())), "", "## Últimos resultados"]
    for a in acoes[-5:]:
        linhas.append(f"- {a['id']} {a['status']}: {a.get('resultado', '')[:160]}")
    bloq = [a for a in ultimo.values() if a["status"] == "BLOQUEADO"]
    linhas += ["", "## Bloqueios reais"] + ([f"- {a['id']}: {a.get('bloqueio') or a.get('resultado', '')[:160]}" for a in bloq] or ["- nenhum"])
    prox = acoes[-1].get("proxima", "") if acoes else ""
    linhas += ["", f"## Próxima tarefa", f"- {prox}", ""]
    texto = "\n".join(linhas)
    (d / "RESUMO.md").write_text(texto, encoding="utf-8")
    return texto


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("registrar")
    r.add_argument("--id", required=True)
    r.add_argument("--status", required=True, choices=STATUS)
    for campo in ("executor", "backend", "maquina", "teste", "resultado", "evidencia", "proxima", "bloqueio", "problemas"):
        r.add_argument(f"--{campo}", default="")
    r.add_argument("--duracao", type=float, default=0.0)
    r.add_argument("--arquivos", nargs="*", default=[])
    sub.add_parser("resumo")
    a = ap.parse_args(argv)
    d = base_dir()
    if a.cmd == "registrar":
        linha = {k: v for k, v in vars(a).items() if k != "cmd" and v not in ("", [], 0.0)}
        registrar(d, linha)
        resumo(d)
    else:
        print(resumo(d))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
