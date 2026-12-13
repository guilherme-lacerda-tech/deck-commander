"""Ponte PC ↔ Deck da Empresa Virtual (o worker chama a cada volta; nada depende de sessão Claude/Codex).

- a cada ~10 min (ou quando muda): envia o resumo real para <state>/fabrica_status.json no Deck
  (Commander Web → aba IA/Remaster e /fabrica no bot);
- a cada ~1 min: busca <state>/fabrica_pedidos.jsonl (ações do dono no Commander Web) e aplica só as
  permitidas: pausar/retomar slot, reiniciar com drenagem segura, prioridade de tarefa;
- avisos (avisos_pendentes.jsonl) vão para <state>/fabrica_avisos.jsonl; o bot do Deck agrupa e manda no Telegram.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

INTERVALO_S = 600
PEDIDOS_S = 60
REPO = Path(__file__).resolve().parents[2]
_ultimo = {"ts": 0.0, "hash": None, "pedidos": 0.0, "qa": 0.0}
QA_S = 1800
_trava = __import__("threading").Lock()
ESTADO_DECK = "~/.local/state/deck-commander"


def _jsonl(p: Path, limite: int = 4000) -> list[dict]:
    out = []
    try:
        for l in p.read_text("utf-8").splitlines()[-limite:]:
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def montar(base: Path, agora: float | None = None) -> dict:
    agora = agora or time.time()
    from dc.native import fila, remaster_fabrica, roteador, worker_ia
    rows = fila.listar(SimpleNamespace(state=base / "estado"))
    met = [m for m in _jsonl(base / "metricas.jsonl") if m.get("tipo") == "ia_local" and m.get("ts", 0) >= agora - 86400]
    pausados = worker_ia.pausados(base)
    ias = []
    for slot in ("ollama", "ps4", "nuvem"):
        lane = sorted((m for m in met if m.get("equipamento") == slot), key=lambda m: m["ts"])
        atual = next((t for t in rows if t.get("recurso_preferido") == slot and t["estado"] == fila.EM_EXECUCAO), None)
        ult = lane[-1] if lane else None
        horas = sum(m.get("inferencia_s") or 0 for m in lane) / 3600
        ok = sum(1 for m in lane if m.get("passou"))
        ias.append({"slot": slot, "n_24h": len(lane), "ok_24h": ok, "reprovadas_24h": len(lane) - ok,
                    "horas_inferencia_24h": round(horas, 2), "aprov_por_hora": round(ok / horas, 2) if horas else None,
                    "atual": atual and atual.get("etapa"), "atual_desde": atual and atual.get("atualizado_em"),
                    "modelo_atual": atual and (atual.get("orcamento") or {}).get("modelo"),
                    "ultimo": ult and {"etapa": ult.get("etapa"), "modelo": ult.get("modelo"), "passou": ult.get("passou"),
                                       "ts": ult.get("ts"), "inferencia_s": ult.get("inferencia_s")},
                    "ocioso_min": None if atual else round((agora - (ult["ts"] if ult else agora - 86400)) / 60),
                    "pausado": slot in pausados})
    erros = [{"etapa": t.get("etapa"), "erro": (t.get("erro") or "")[-200:], "ts": t.get("atualizado_em")}
             for t in sorted(rows, key=lambda t: -float(t.get("atualizado_em") or 0)) if t["estado"] == fila.FALHOU][:8]
    fila_v = [{"id": t["id"], "etapa": t.get("etapa"), "estado": t["estado"], "slot": t.get("recurso_preferido"),
               "prioridade": t.get("prioridade")} for t in rows if t["estado"] in (fila.PENDENTE, fila.EM_EXECUCAO, fila.PAUSADA)][:40]
    try:
        ci = json.loads((base / "ci" / "ultima_suite.json").read_text("utf-8"))
    except (OSError, ValueError):
        ci = None
    plan = _jsonl(base / "planejamento" / "planejamento.jsonl", 400)
    cont: dict[str, int] = {}
    for e in plan:
        if e.get("ts", 0) >= agora - 86400:
            cont[e.get("tipo", "?")] = cont.get(e.get("tipo", "?"), 0) + 1
    ult = plan[-1] if plan else {}
    validacoes = []
    for p in sorted((base / "validacao").glob("autonomia-*.json"))[-3:]:
        try:
            v = json.loads(p.read_text("utf-8"))
            validacoes.append({"inicio": v.get("inicio"), "fim": v.get("fim"), "veredito": v.get("veredito") or v.get("estado"),
                               "faltou": v.get("faltou"), "numeros": v.get("numeros")})
        except (OSError, ValueError):
            pass
    ports = []
    for p in remaster_fabrica.carregar(base):
        ref = remaster_fabrica.resumo_bench(p["variantes"][0]["bench"]) or {}
        ports.append({"id": p["id"], "jogo": p["handoff"].get("jogo"), "plataforma": p["handoff"].get("plataforma"),
                      "estado": p["estado"], "fps": ref.get("fps"), "low1": ref.get("low1"), "p99_ms": ref.get("p99_ms"),
                      "aprovada": p.get("aprovada"), "instalada": p.get("instalada"),
                      "diagnostico": (p.get("diagnostico") or {}).get("hipoteses"),
                      "variantes": [{"id": v["id"], "status": v["status"], "motivo": v.get("motivo"),
                                     "validacao": {k: (v.get("validacao") or {}).get(k) for k in ("ok", "falhas", "revisao")}
                                     if v.get("validacao") else None} for v in p["variantes"]],
                      "atalhos": p.get("atalhos") or {},
                      "historico": p["historico"][-6:]})
    try:
        from dc.native import coordenacao
        coord = coordenacao.estado(base)
    except Exception:  # noqa: BLE001
        coord = None
    return {"ts": agora, "ias": ias, "erros": erros, "fila": fila_v,
            "ci": ci and {"commit": ci.get("commit"), "rc": ci.get("rc"), "falhas": ci.get("falhas", []), "resumo": ci.get("resumo"),
                          "ts": ci.get("ts")},
            "planejador": {"pendentes": sum(1 for t in rows if t["estado"] == fila.PENDENTE), "eventos_24h": cont,
                           "ultimo": f"{ult.get('tipo', '-')} {ult.get('etapa') or ult.get('necessidade') or ''}".strip()},
            "roteador": roteador.resumo(base), "validacoes": validacoes, "ports": ports, "coordenacao": coord,
            "projetos": _projetos(base, agora), "qa": _qa(base), "governanca": _governanca()}


def _projetos(base: Path, agora: float) -> dict | None:
    try:
        from dc.native import projetos
        return projetos.painel(base, agora)
    except Exception:  # noqa: BLE001 — painel nunca derruba o resumo
        return None


def _governanca() -> dict | None:
    """Resumo do monitor global das IAs (C:/dev/IA-GOVERNANCA); só leitura, sem caminhos nem comandos."""
    import os
    try:
        pn = json.loads((Path(os.environ.get("IA_GOVERNANCA_DIR", r"C:\dev\IA-GOVERNANCA")) / "estado" / "painel.json")
                        .read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return {k: pn.get(k) for k in ("ts", "percent", "metas", "integradas_elegiveis", "janela_h", "alertas", "recomendacao")}


def _qa(base: Path) -> dict | None:
    try:
        return json.loads((base / "ci" / "qa_jornadas.json").read_text("utf-8"))
    except (OSError, ValueError):
        return None


def _ssh(h, cmd, entrada=None, timeout=30):
    from dc.native import ci
    return ci._ssh(h, cmd, entrada=entrada, timeout=timeout)


def avisar(base: Path, tipo: str, texto: str, urgente: bool = False) -> None:
    """Fila local de avisos; enviada ao Deck no próximo ciclo (o bot agrupa os não urgentes)."""
    with (base / "avisos_pendentes.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.time(), "tipo": tipo, "texto": texto, "urgente": urgente}, ensure_ascii=False) + "\n")


def _enviar_avisos(base: Path, h: str, ssh) -> None:
    p = base / "avisos_pendentes.jsonl"
    if not p.is_file() or not p.stat().st_size:
        return
    dados = p.read_bytes()
    r = ssh(h, f"mkdir -p {ESTADO_DECK} && cat >> {ESTADO_DECK}/fabrica_avisos.jsonl", entrada=dados)
    if r.returncode == 0:
        p.write_bytes(b"")


def remaster_fabrica_rollback(base: Path, port_id: str) -> bool:
    from dc.native import remaster_fabrica
    return remaster_fabrica.rollback(base, port_id)


def puxar_qa(base: Path, bruto: bytes) -> dict | None:
    """Intermediário controlado: nenhum modelo toca o Deck. O bot do Deck (agente autorizado) roda as jornadas;
    aqui só se grava o resultado sanitizado em <base>/ci/qa_jornadas.json, que o planejador lê (necessidades)."""
    from dc.native.necessidades import _sanear
    try:
        d = json.loads(bruto.decode("utf-8", "replace"))
    except ValueError:
        return None
    limpo = {"em": d.get("em"), "ok": d.get("ok"), "falhas": d.get("falhas"),
             "jornadas": [{"perfil": r.get("perfil"), "jornada": r.get("jornada"), "ok": bool(r.get("ok")),
                           "erro": _sanear(r.get("erro") or ""), "modulos": r.get("modulos") or []}
                          for r in d.get("jornadas", [])]}
    p = base / "ci" / "qa_jornadas.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(limpo, ensure_ascii=False, indent=1), "utf-8")
    return limpo


def aplicar_pedidos(base: Path, pedidos: list[dict]) -> list[str]:
    from dc.native import fila, worker_ia
    feitos = []
    paths = SimpleNamespace(state=base / "estado")
    for p in pedidos:
        a, slot = p.get("acao"), p.get("slot")
        try:
            if a in ("pausar", "retomar"):
                atual = worker_ia.pausados(base)
                alvo = {slot} if slot in ("ollama", "ps4", "nuvem") else {"ollama", "ps4", "nuvem"}
                atual = (atual | alvo) if a == "pausar" else (atual - alvo)
                (base / "pausados.json").write_text(json.dumps(sorted(atual)), "utf-8")
                feitos.append(f"{a} {','.join(sorted(alvo))}")
            elif a == "cotas" and isinstance(p.get("valor"), dict):
                from dc.native import projetos
                c = projetos.salvar_config(base / "estado", cotas=p["valor"])
                feitos.append("cotas " + ", ".join(f"{k}={round(v * 100)}%" for k, v in c["cotas"].items()))
            elif a == "prioridade" and p.get("tarefa"):
                fila.priorizar(paths, str(p["tarefa"]), int(p.get("valor") or 0))
                feitos.append(f"prioridade {p['tarefa']}={p.get('valor')}")
            elif a == "remaster_rollback" and p.get("tarefa"):
                ok = remaster_fabrica_rollback(base, str(p["tarefa"]))
                feitos.append(f"rollback {p['tarefa']}: {'feito' if ok else 'nada instalado ou Deck indisponível'}")
            elif a == "reiniciar_seguro":
                # drenagem segura (espera as tarefas em andamento) num processo separado do worker
                subprocess.Popen([sys.executable, "-m", "tools.drenar_e_reiniciar_worker"], cwd=REPO,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0))
                feitos.append("reinício com drenagem iniciado")
        except (ValueError, KeyError, OSError) as e:
            feitos.append(f"{a} recusado: {e}")
    if feitos:
        with (base / "pedidos_web.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), "pedidos": pedidos, "resultado": feitos}, ensure_ascii=False) + "\n")
        avisar(base, "pedido_web", "Commander Web: " + "; ".join(feitos))
    return feitos


def ciclo(base: Path, ssh=None, agora: float | None = None) -> bool:
    if not _trava.acquire(blocking=False):  # um envio por vez (o worker dispara em thread a cada volta)
        return False
    try:
        return _ciclo(base, ssh, agora)
    finally:
        _trava.release()


def _ciclo(base: Path, ssh=None, agora: float | None = None) -> bool:
    agora = agora or time.time()
    from dc.native import ci
    h = ci.host()
    if not h:
        return False
    ssh = ssh or _ssh
    if agora - _ultimo["pedidos"] >= PEDIDOS_S:
        _ultimo["pedidos"] = agora
        try:
            r = ssh(h, f"f={ESTADO_DECK}/fabrica_pedidos.jsonl; [ -s $f ] && mv $f $f.lendo && cat $f.lendo && rm -f $f.lendo; true")
            ped = [json.loads(l) for l in r.stdout.decode("utf-8", "replace").splitlines() if l.strip().startswith("{")]
            if ped:
                aplicar_pedidos(base, ped)
                _ultimo["ts"] = 0  # mostra o efeito já no próximo envio
            _enviar_avisos(base, h, ssh)
        except Exception:  # noqa: BLE001 - Deck fora da rede: tenta no próximo ciclo
            pass
    if agora - _ultimo["qa"] >= QA_S:  # QA físico: o Deck roda as jornadas (bot); o PC só LÊ o resultado
        _ultimo["qa"] = agora
        try:
            puxar_qa(base, ssh(h, f"cat {ESTADO_DECK}/qa-jornadas.json 2>/dev/null; true").stdout)
        except Exception:  # noqa: BLE001
            pass
    if agora - _ultimo["ts"] < INTERVALO_S:
        return False
    _ultimo["ts"] = agora  # antes de montar: ciclos concorrentes não enviam em dobro
    s = montar(base, agora)
    chave = json.dumps({k: v for k, v in s.items() if k != "ts"}, sort_keys=True, default=str)
    if chave == _ultimo["hash"]:
        return False
    try:
        r = ssh(h, f"mkdir -p {ESTADO_DECK} && cat > {ESTADO_DECK}/fabrica_status.json",
                entrada=json.dumps(s, ensure_ascii=False, default=str).encode())
    except Exception:  # noqa: BLE001
        return False
    if r.returncode == 0:
        _ultimo["hash"] = chave
        return True
    return False
