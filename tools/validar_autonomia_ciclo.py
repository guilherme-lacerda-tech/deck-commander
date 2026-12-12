"""Prova de autonomia por EVIDÊNCIA de trabalho (não heartbeat/PID), numa janela sem intervenção.

Uso: python -m tools.validar_autonomia_ciclo [--minutos 60] [--desde <ts>]   (dorme até o fim da janela)
Cada capacidade só conta com registro dentro da janela:
  gerar        plano_enfileirado ou necessidade_objetivo no planejamento.jsonl
  distribuir   tarefas novas da fila em ≥ 2 slots
  inferir      ≥ 3 inferências ia_local em metricas.jsonl
  receber      inferência com tokens_saida > 0 (código recebido)
  validar      inferência com teste (oráculo executado no sandbox)
  corrigir     refação -rN criada OU critério replanejado (plano_recusado seguido de plano novo da mesma etapa)
  integrar     commit "Publica ..." no branch das IAs
  continuar    plano novo DEPOIS do primeiro "Publica" da janela
  recuperar    refação -rN criada ou lease expirado retomado na fila
Resultado: <base>/validacao/autonomia-<inicio>.json com veredito APROVADO só se tudo for verdadeiro.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

BASE = Path(r"C:\dev\dc-consolida\work\retomada-local")
REPO = Path(__file__).resolve().parents[1]


def _jsonl(p: Path) -> list[dict]:
    out = []
    try:
        for l in p.read_text("utf-8").splitlines():
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def avaliar(base: Path, repo: Path, ini: float, fim: float) -> dict:
    import sys
    sys.path.insert(0, str(repo))
    from dc.native import fila
    plan = [e for e in _jsonl(base / "planejamento" / "planejamento.jsonl") if ini <= e.get("ts", 0) <= fim]
    met = [m for m in _jsonl(base / "metricas.jsonl") if m.get("tipo") == "ia_local" and ini <= m.get("ts", 0) <= fim]
    rows = fila.listar(SimpleNamespace(state=base / "estado"))
    novas = [t for t in rows if ini <= float(t.get("criada_em") or t.get("criado_em") or 0) <= fim]
    log = subprocess.run(["git", "log", f"--since=@{int(ini)}", f"--until=@{int(fim)}", "--format=%ct %s"], cwd=repo,
                         capture_output=True, text=True, timeout=60).stdout.splitlines()
    publ = sorted(int(l.split()[0]) for l in log if " Publica " in l)
    gerados = [e for e in plan if e.get("tipo") in ("plano_enfileirado", "necessidade_objetivo")]
    reparos = [t for t in novas if re.search(r"-r\d+$", t.get("etapa", ""))]
    retomadas = [t for t in rows if "lease expirado" in (t.get("erro") or "") and ini <= float(t.get("atualizado_em") or 0) <= fim]
    replan = {e["etapa"] for e in plan if e.get("tipo") == "plano_recusado"} & {e.get("etapa") for e in gerados}
    cap = {
        "gerar": len(gerados) >= 1,
        "distribuir": len({t.get("recurso_preferido") for t in novas if t.get("recurso_preferido")}) >= 2,
        "inferir": len(met) >= 3,
        "receber": any((m.get("tokens_saida") or 0) > 0 for m in met),
        "validar": any(m.get("teste") for m in met),
        "corrigir": bool(reparos or replan),
        "integrar": bool(publ),
        "continuar": bool(publ) and any(e["ts"] > publ[0] for e in gerados),
        "recuperar": bool(reparos or retomadas),
    }
    por_slot = {}
    for s in ("ollama", "ps4", "nuvem"):
        ts = sorted(m["ts"] for m in met if m.get("equipamento") == s)
        marcas = [ini] + ts + [fim]
        por_slot[s] = {"inferencias": len(ts), "aprovadas": sum(1 for m in met if m.get("equipamento") == s and m.get("passou")),
                       "maior_intervalo_min": round(max(b - a for a, b in zip(marcas, marcas[1:])) / 60, 1)}
    return {"schema": "dc.autonomia-ciclo.v1", "inicio": ini, "fim": fim, "capacidades": cap,
            "veredito": "APROVADO" if all(cap.values()) else "REPROVADO",
            "faltou": [k for k, v in cap.items() if not v],
            "numeros": {"planos": len(gerados), "tarefas_novas": len(novas), "inferencias": len(met),
                        "aprovadas": sum(1 for m in met if m.get("passou")), "publicacoes": len(publ),
                        "reparos": len(reparos), "retomadas": len(retomadas), "por_slot": por_slot},
            "aviso": "baseado só em registros do planejador, métricas de inferência, fila e git; heartbeat não conta"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutos", type=float, default=60)
    ap.add_argument("--desde", type=float)
    a = ap.parse_args(argv)
    ini = a.desde or time.time()
    fim = ini + a.minutos * 60
    out = BASE / "validacao" / f"autonomia-{int(ini)}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"estado": "EM_ANDAMENTO", "inicio": ini, "fim": fim}), "utf-8")
    while time.time() < fim:
        time.sleep(min(60, max(1, fim - time.time())))
    r = avaliar(BASE, REPO, ini, fim)
    out.write_text(json.dumps(r, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps({"veredito": r["veredito"], "faltou": r["faltou"], "numeros": r["numeros"]}, ensure_ascii=False))
    return 0 if r["veredito"] == "APROVADO" else 1


if __name__ == "__main__":
    raise SystemExit(main())
