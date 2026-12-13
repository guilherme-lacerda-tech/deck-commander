"""Supervisor da Empresa Virtual: detecta problemas por EVIDÊNCIA e age (ou avisa) sem Claude/Codex.

Chamado a cada volta do worker. Detecções (cada uma com ação e aviso no máximo a cada REPETIR_S):
  planejador_parado    sem evento do planejador há 30 min com slot livre  -> aviso urgente
  fila_vazia           nenhuma tarefa pendente/em execução e planejador sem necessidade -> registra (não é falha)
  slot_ocioso          slot livre sem inferência há 60 min enquanto há tarefa pendente para ele -> aviso urgente
  tarefa_interrompida  em execução sem progresso além da lease -> a fila devolve (recuperar_leases) e registra
  repeticao_improdutiva  mesma etapa reprovada ≥ 6 vezes em 24 h -> cancela as pendentes dela e registra
  cota_esgotada        nuvem com erro de cota (429/quota) -> aviso (o roteador já tira o slot por 1 h)
  integracao           CI no Deck com falha nova -> aviso (necessidades transforma em reparo)
  build_novo / validacao  handoff recebido, prova de autonomia concluída -> aviso
Estado em <base>/vigia.json; eventos em <base>/vigia.jsonl.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from types import SimpleNamespace

REPETIR_S = 3 * 3600


def _ler(p: Path, padrao):
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return padrao


def _jsonl(p: Path, n: int = 3000) -> list[dict]:
    out = []
    try:
        for l in p.read_text("utf-8").splitlines()[-n:]:
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def verificar(base: Path, agora: float | None = None, slots=("ollama", "ps4", "nuvem")) -> list[dict]:
    from dc.native import fila, worker_ia
    agora = agora or time.time()
    paths = SimpleNamespace(state=base / "estado")
    est = _ler(base / "vigia.json", {})
    achados = []

    def achar(tipo, texto, urgente=False, chave=None, uma_vez=False, **k):
        ch = chave or tipo
        if (uma_vez and ch in est) or agora - est.get(ch, 0) < REPETIR_S:
            return
        est[ch] = agora
        achados.append({"ts": agora, "tipo": tipo, "texto": texto, "urgente": urgente, **k})

    recuperadas = fila.recuperar_leases(paths, agora=agora)
    if recuperadas:
        achar("tarefa_interrompida", f"{len(recuperadas)} tarefa(s) sem progresso voltaram para a fila (retomáveis)",
              chave=f"interrompida-{int(agora // 3600)}")
    rows = fila.listar(paths)
    plan = _jsonl(base / "planejamento" / "planejamento.jsonl", 200)
    met = [m for m in _jsonl(base / "metricas.jsonl") if m.get("tipo") == "ia_local"]
    pausados = worker_ia.pausados(base)
    ativos = [t for t in rows if t["estado"] in (fila.PENDENTE, fila.EM_EXECUCAO)]
    ult_plan = max((e.get("ts", 0) for e in plan), default=0)
    livres = [s for s in slots if s not in pausados and not any(t.get("recurso_preferido") == s and t["estado"] == fila.EM_EXECUCAO for t in rows)]
    if livres and agora - ult_plan > 1800:
        achar("planejador_parado", f"planejador sem nenhum evento há {(agora - ult_plan) / 60:.0f} min com {', '.join(livres)} livre(s)",
              urgente=True)
    if not ativos:
        ult = plan[-1] if plan else {}
        if ult.get("tipo") in ("sem_trabalho_viavel", "necessidade_nenhuma"):
            achar("fila_vazia", "fila vazia: objetivos e necessidades reais esgotados (nenhuma tarefa artificial criada)")
    for s in slots:
        if s in pausados:
            continue
        pend = [t for t in rows if t.get("recurso_preferido") == s and t["estado"] == fila.PENDENTE]
        rodando = any(t.get("recurso_preferido") == s and t["estado"] == fila.EM_EXECUCAO for t in rows)
        ult = max((m["ts"] for m in met if m.get("equipamento") == s), default=0)
        if pend and not rodando and agora - ult > 3600:
            achar("slot_ocioso", f"{s} sem inferência há {(agora - ult) / 60:.0f} min com {len(pend)} tarefa(s) esperando",
                  urgente=True, chave=f"ocioso-{s}")
    reprov: dict[str, int] = {}
    for m in met:
        if m.get("ts", 0) >= agora - 86400 and not m.get("passou"):
            b = re.sub(r"-v\d+(-r\d+)?$", "", m.get("etapa") or "")
            reprov[b] = reprov.get(b, 0) + 1
    from dc.native import planejador_aberto as pa
    bloqueados = {e.get("etapa") for e in plan if e.get("tipo") == "criterio_bloqueado"}
    for b, n in reprov.items():
        if n < 6 or b in bloqueados:
            continue
        cancel = []
        for t in rows:
            if t["estado"] == fila.PENDENTE and (t.get("etapa") or "").startswith(b + "-v"):
                try:
                    fila.cancelar(paths, t["id"], f"cancelada pelo vigia: {n} reprovações em 24 h (repetição improdutiva)")
                    cancel.append(t["etapa"])
                except ValueError:
                    pass
        if n >= 8 and b.startswith("PLAN-"):  # eram 12: a recuperação já encerra antes a abordagem que repete a falha
            pa._registro(base, {"tipo": "criterio_bloqueado", "etapa": b,
                                "motivo": f"vigia: {n} reprovações em 24 h sem aprovação; recursos liberados para outras frentes"})
            achar("repeticao_improdutiva", f"{b} bloqueado após {n} reprovações em 24 h (recursos liberados)", chave=f"rep-{b}", uma_vez=True)
        elif cancel:
            achar("repeticao_improdutiva", f"{b}: {n} reprovações em 24 h; {len(cancel)} tentativa(s) pendente(s) canceladas",
                  chave=f"rep-{b}")
    erros_cota = [t for t in rows if t.get("recurso_preferido") == "nuvem" and t["estado"] == fila.FALHOU
                  and re.search(r"429|quota|RESOURCE_EXHAUSTED|rate", t.get("erro") or "", re.I)
                  and agora - float(t.get("atualizado_em") or 0) < 3600]
    if erros_cota:
        achar("cota_esgotada", "nuvem gratuita no limite de cota (HTTP 429): o roteador usa Ollama/Garlic até liberar")
    ci = _ler(base / "ci" / "ultima_suite.json", {})
    if ci.get("rc") not in (None, 0) and ci.get("falhas"):
        achar("integracao", f"CI no Deck: {len(ci['falhas'])} teste(s) falhando em {str(ci.get('commit'))[:7]}; reparo vai para a fila",
              chave=f"ci-{ci.get('commit')}", uma_vez=True)
    for p in (base / "coordenacao" / "handoff" / "consumidos").glob("*.json"):
        achar("build_novo", f"build do Codex recebido: {p.stem}; benchmark de referência na fila do Remaster",
              urgente=True, chave=f"build-{p.stem}", uma_vez=True)
    for p in (base / "validacao").glob("autonomia-*.json"):
        v = _ler(p, {})
        if v.get("veredito"):
            n = v.get("numeros") or {}
            achar("validacao", f"prova de autonomia {v['veredito']} ({(v['fim'] - v['inicio']) / 3600:.1f} h): "
                  f"{n.get('inferencias')} inferências, {n.get('aprovadas')} aprovadas, {n.get('publicacoes')} publicações"
                  + (f"; faltou: {', '.join(v.get('faltou') or [])}" if v.get("faltou") else ""),
                  urgente=v["veredito"] != "APROVADO", chave=f"val-{p.stem}", uma_vez=True)
    (base / "vigia.json").write_text(json.dumps(est), "utf-8")
    if achados:
        with (base / "vigia.jsonl").open("a", encoding="utf-8") as f:
            for a in achados:
                f.write(json.dumps(a, ensure_ascii=False) + "\n")
        from dc.native import status_deck
        for a in achados:
            if a["tipo"] != "fila_vazia":
                status_deck.avisar(base, a["tipo"], a["texto"], a["urgente"])
    return achados


_ultima = {"ts": 0.0}


def ciclo(base: Path) -> None:
    if time.time() - _ultima["ts"] < 120:
        return
    _ultima["ts"] = time.time()
    verificar(base)
