"""Commander Remaster: fábrica autônoma de pós-desenvolvimento dos ports entregues pelo Codex.

PORT FUNCIONAL (handoff) -> BENCHMARK -> DIAGNÓSTICO -> PLANEJAMENTO -> VARIANTE -> TESTE -> COMPARAÇÃO
-> APROVAÇÃO -> INSTALAÇÃO (perfil separado; o build original nunca é alterado).

Estado: <base>/remaster/portos/<id>.json. O build original é a variante "original" (referência imutável).
Variantes são AJUSTES REVERSÍVEIS de execução (variáveis de ambiente/parâmetros): os que o Codex declarou no
handoff ("ajustes") e alguns genéricos e seguros do Deck. Mudança de código para otimizar vira necessidade
registrada para as IAs/Codex (mural), nunca é aplicada no build funcional.

Regras de medição (nada de ganho sem comparação equivalente):
  - mesmo build, mesmo comando, mesma duração, Deck sem outro jogo aberto; ≥ RODADAS execuções por variante;
  - aprovar desempenho: FPS médio +3% ou mais, 1% low não pior que -2%, sem travamento, xruns não aumentam;
  - variante "visual" (modernização PS2-) nunca é aprovada sozinha: fica "requer_revisao_visual";
  - PS3/PS4: só ajustes que preservam o visual original (política por geração).
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RODADAS = 2
META_FPS = 60.0
_thread: threading.Thread | None = None

GENERICOS = [  # seguros, reversíveis, não mudam o visual
    {"nome": "limite_60_mangohud", "tipo": "desempenho", "foco": "frametime",
     "env": {"MANGOHUD_CONFIG_EXTRA": "fps_limit=60"},
     "porque": "limitar a 60 estabiliza o ritmo de quadros (1% low/frametime) quando a média passa de 60"},
    {"nome": "cache_shader_4g", "tipo": "desempenho", "foco": "travadas",
     "env": {"MESA_SHADER_CACHE_MAX_SIZE": "4G"},
     "porque": "cache de shaders maior reduz travadas de compilação recorrentes"},
]


def politica(plataforma: str) -> str:
    return "modernizar" if plataforma in ("ps1", "ps2", "psp", "outros") else "preservar"


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def _dir(base: Path) -> Path:
    d = base / "remaster" / "portos"
    d.mkdir(parents=True, exist_ok=True)
    return d


def carregar(base: Path) -> list[dict]:
    out = []
    for p in sorted(_dir(base).glob("*.json")):
        try:
            out.append(json.loads(p.read_text("utf-8")))
        except (OSError, ValueError):
            pass
    return out


def salvar(base: Path, port: dict) -> None:
    p = _dir(base) / f"{port['id']}.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(port, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(p)


def registrar_handoff(base: Path, h: dict, agora: float | None = None) -> dict:
    agora = agora or time.time()
    pid = _slug(f"{h['plataforma']}-{h['jogo']}-{h['versao']}-{str(h['commit'])[:8]}")
    pol = politica(h["plataforma"])
    variantes = [{"id": "original", "env": {}, "tipo": "referencia", "bench": [], "status": "referencia"}]
    for a in list(h.get("ajustes") or []) + GENERICOS:
        if pol == "preservar" and a.get("tipo") == "visual":
            continue
        variantes.append({"id": _slug(a["nome"]), "env": dict(a.get("env") or {}), "tipo": a.get("tipo", "desempenho"),
                          "foco": a.get("foco"), "porque": a.get("porque", ""), "bench": [], "status": "pendente"})
    port = {"id": pid, "handoff": h, "politica": pol, "estado": "aguardando_benchmark", "variantes": variantes,
            "aprovada": None, "instalada": None, "diagnostico": None, "historico": [{"ts": agora, "evento": "recebido"}]}
    salvar(base, port)
    return port


def resumo_bench(runs: list[dict]) -> dict | None:
    ok = [r for r in runs if (r.get("mangohud") or {}).get("valido")]
    if not ok:
        return None

    def m(f):
        v = [f(r) for r in ok if f(r) is not None]
        return sum(v) / len(v) if v else None
    return {"rodadas": len(ok), "fps": m(lambda r: r["mangohud"]["fps_medio"]),
            "low1": m(lambda r: r["mangohud"]["low_1pct"]), "p99_ms": m(lambda r: r["mangohud"]["frametime_p99_ms"]),
            "cpu": m(lambda r: r.get("cpu_medio")), "nucleo": m(lambda r: r.get("nucleo_max_medio")),
            "gpu": m(lambda r: r.get("gpu_medio")), "ram_mb": m(lambda r: r.get("ram_mb_max")),
            "watts": m(lambda r: r.get("watts_medio")), "xruns": m(lambda r: r.get("xruns_audio")),
            "travou": any(r.get("travou") for r in runs)}


def diagnosticar(ref: dict) -> dict:
    """Gargalo provável a partir da referência medida (heurística explícita, registrada com os números)."""
    h = []
    if ref["travou"]:
        h.append("estabilidade: o build saiu antes do fim da janela de medição")
    if ref["fps"] is not None and ref["fps"] < META_FPS * 0.97:
        if (ref.get("gpu") or 0) >= 90:
            h.append(f"GPU no limite ({ref['gpu']:.0f}%): resolução/efeitos/shaders")
        elif (ref.get("nucleo") or 0) >= 90 and (ref.get("gpu") or 0) < 80:
            h.append(f"CPU (núcleo mais ocupado {ref['nucleo']:.0f}%, GPU {ref.get('gpu') or 0:.0f}%): thread principal/recompilação")
        else:
            h.append("abaixo de 60 sem gargalo claro de CPU/GPU: sincronização, E/S ou espera do runtime")
    if ref.get("p99_ms") and ref["p99_ms"] > 1000 / META_FPS * 2:
        h.append(f"travadas: frametime p99 {ref['p99_ms']:.1f} ms")
    if ref.get("xruns"):
        h.append(f"áudio: {ref['xruns']:.0f} xruns do PipeWire")
    return {"meta_atingida": bool(ref["fps"] and ref["fps"] >= META_FPS * 0.97 and (ref.get("low1") or 0) >= 50
                                  and not ref["travou"]), "hipoteses": h, "referencia": ref}


def comparar(ref: dict, var: dict, tipo: str, foco: str | None = None) -> tuple[str, str]:
    if var["travou"]:
        return "rejeitada", "travou durante a medição"
    if foco == "frametime" and tipo != "visual":
        # limitar/estabilizar: vale se mantém a meta possível e melhora o pior caso (1% low ou p99)
        alvo = min(ref["fps"] or 0, META_FPS)
        melhor_low = ref.get("low1") and (var.get("low1") or 0) >= ref["low1"] * 1.05
        melhor_p99 = ref.get("p99_ms") and var.get("p99_ms") and var["p99_ms"] < ref["p99_ms"] * 0.9
        if var["fps"] >= alvo * 0.97 and (melhor_low or melhor_p99) and (var.get("xruns") or 0) <= (ref.get("xruns") or 0):
            return "aprovada", f"ritmo mais estável: 1% low {ref.get('low1') or 0:.1f}→{var.get('low1') or 0:.1f}, p99 {ref.get('p99_ms') or 0:.1f}→{var.get('p99_ms') or 0:.1f} ms"
        return "rejeitada", f"sem melhora de estabilidade medida (FPS {var['fps']:.1f}, 1% low {var.get('low1') or 0:.1f})"
    if tipo == "visual":
        if var["fps"] >= META_FPS * 0.97 and (var.get("low1") or 0) >= 50:
            return "requer_revisao_visual", "desempenho mantido; qualidade visual precisa de revisão humana"
        return "rejeitada", f"visual derrubou o desempenho ({var['fps']:.1f} FPS)"
    ganho = (var["fps"] - ref["fps"]) / ref["fps"] if ref["fps"] else 0
    low = ((var.get("low1") or 0) - (ref.get("low1") or 0)) / ref["low1"] if ref.get("low1") else 0
    if (var.get("xruns") or 0) > (ref.get("xruns") or 0):
        return "rejeitada", "mais falhas de áudio que o original"
    p99_melhor = ref.get("p99_ms") and var.get("p99_ms") and var["p99_ms"] < ref["p99_ms"] * 0.9
    if (ganho >= 0.03 and low >= -0.02) or (p99_melhor and ganho >= -0.01 and low >= 0):
        return "aprovada", f"FPS {ref['fps']:.1f}→{var['fps']:.1f} ({ganho:+.1%}), 1% low {low:+.1%}"
    return "rejeitada", f"sem ganho comprovado: FPS {ganho:+.1%}, 1% low {low:+.1%}"


def validar(ref_runs: list[dict], var_runs: list[dict]) -> dict:
    """Imagem, áudio e controles da variante contra o original medido nas mesmas condições.
    falhas = regressão comprovada (o original tinha e a variante perdeu); revisao = sem dado automático."""
    def junta(runs):
        v = [r.get("validacao") or {} for r in runs]
        caps = [c for x in v for c in (x.get("capturas") or []) if c.get("arquivo")]
        return {"audio": any(x.get("audio_ativo") for x in v) if any(x.get("audio_ativo") is not None for x in v) else None,
                "controle": any(x.get("controle_aberto") for x in v) if v else None,
                "capturas": [c["arquivo"] for c in caps], "preta": bool(caps) and all(c.get("tela_preta_provavel") for c in caps),
                "tem_captura": bool(caps)}
    r, x = junta(ref_runs), junta(var_runs)
    falhas, revisao = [], []
    if r["audio"] and x["audio"] is False:
        falhas.append("áudio: o original tinha som e a variante não abriu stream de áudio")
    if r["controle"] and x["controle"] is False:
        falhas.append("controles: o original abriu o controle e a variante não")
    if r["tem_captura"] and x["tem_captura"] and x["preta"] and not r["preta"]:
        falhas.append("imagem: capturas da variante parecem tela preta/vazia")
    if not x["tem_captura"]:
        revisao.append("imagem: sem captura do gamescope (bench fora do Gaming Mode) — conferir na revisão")
    if r["audio"] is None:
        revisao.append("áudio: não deu para consultar o PipeWire")
    return {"ok": not falhas, "falhas": falhas, "revisao": revisao, "referencia": r, "variante": x}


def proximo_passo(port: dict) -> tuple[str, dict] | None:
    """('bench', variante) enquanto faltar medição; None quando não há o que medir."""
    if port["estado"] in ("concluido", "bloqueado"):
        return None
    ref = port["variantes"][0]
    if len(ref["bench"]) < RODADAS:
        return "bench", ref
    if port.get("diagnostico") is None:
        return "diagnosticar", ref
    for v in port["variantes"][1:]:
        if v["status"] in ("pendente", "testando") and len(v["bench"]) < RODADAS:
            return "bench", v
    return "decidir", ref


def avancar(base: Path, port: dict, medir) -> dict:
    """Um passo da máquina de estados. medir(port, variante) -> dict do bench_port (ou None se o Deck está ocupado)."""
    passo = proximo_passo(port)
    agora = time.time()
    if passo is None:
        return port
    acao, v = passo
    if acao == "bench":
        r = medir(port, v)
        if r is None:
            return port
        v["bench"].append(r)
        v["status"] = "testando" if v["id"] != "original" else "referencia"
        port["estado"] = "medindo"
        port["historico"].append({"ts": agora, "evento": f"bench {v['id']} #{len(v['bench'])}"})
        if v["id"] == "original" and len(v["bench"]) >= RODADAS and resumo_bench(v["bench"]) is None:
            port["estado"] = "bloqueado"
            port["historico"].append({"ts": agora, "evento": "referência sem medição válida do MangoHud: Codex precisa"
                                                              " expor Vulkan/OpenGL com a camada ou outro contador"})
    elif acao == "diagnosticar":
        ref = resumo_bench(v["bench"])
        port["diagnostico"] = diagnosticar(ref)
        port["estado"] = "otimizando"
        port["historico"].append({"ts": agora, "evento": "diagnóstico: " + "; ".join(port["diagnostico"]["hipoteses"] or ["meta atingida"])})
        # meta de 60 já atingida no original: só ajustes de frametime/travadas e visuais continuam relevantes
        if port["diagnostico"]["meta_atingida"]:
            for x in port["variantes"][1:]:
                if x.get("foco") not in ("frametime", "travadas") and x["tipo"] != "visual":
                    x["status"] = "dispensada"
    elif acao == "decidir":
        ref = resumo_bench(port["variantes"][0]["bench"])
        melhores = []
        for x in port["variantes"][1:]:
            if x["status"] != "testando":
                continue
            rb = resumo_bench(x["bench"])
            if rb is None:
                x["status"], x["motivo"] = "rejeitada", "sem medição válida"
                continue
            x["status"], x["motivo"] = comparar(ref, rb, x["tipo"], x.get("foco"))
            x["resumo"] = rb
            x["validacao"] = validar(port["variantes"][0]["bench"], x["bench"])
            if x["status"] == "aprovada" and not x["validacao"]["ok"]:
                x["status"], x["motivo"] = "rejeitada", "desempenho ok, mas " + "; ".join(x["validacao"]["falhas"])
            if x["status"] == "aprovada":
                melhores.append((rb["fps"], x["id"]))
        port["aprovada"] = max(melhores)[1] if melhores else None
        port["estado"] = "concluido"
        port["historico"].append({"ts": agora, "evento": f"decisão: aprovada={port['aprovada']}"})
    salvar(base, port)
    return port


# ---------- execução no Deck ----------

def _medir_no_deck(base: Path):
    from dc.native import ci, coordenacao

    def medir(port: dict, v: dict) -> dict | None:
        h = ci.host()
        if not h:
            return None
        if coordenacao.reservar(base, "claude-remaster", "deck", 20, f"benchmark {port['id']} {v['id']}") is not None:
            return None
        try:
            livre = ci._ssh(h, "pgrep -f '[S]teamLaunch AppId=' >/dev/null && echo JOGO || echo LIVRE", timeout=30)
            if b"LIVRE" not in livre.stdout:
                return None
            b = port["handoff"]["build"]
            env = dict(b.get("env") or {}, **v["env"])
            cfg = {"comando": b["comando"], "cwd": b.get("cwd") or b["caminho_deck"], "segundos": int(b.get("bench_s", 120)),
                   "env": env, "rotulo": f"{port['id']}:{v['id']}"}
            script = (REPO / "tools" / "deck" / "bench_port.py").read_bytes()
            r = ci._ssh(h, "python3 - " + _sh(json.dumps(cfg, ensure_ascii=False)), entrada=script,
                        timeout=cfg["segundos"] + 180)
            linhas = [l for l in r.stdout.decode("utf-8", "replace").splitlines() if l.startswith("{")]
            return json.loads(linhas[-1]) if linhas else None
        finally:
            coordenacao.devolver(base, "claude-remaster", "deck")
    return medir


def _sh(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


def instalar(base: Path, port: dict, ssh=None) -> bool:
    """Grava o perfil aprovado em ~/Games/Commander-Remaster/<id>/ (original intacto; rollback = apagar a pasta)."""
    from dc.native import ci
    if not port.get("aprovada") or port.get("instalada") == port["aprovada"]:
        return False
    h = ci.host()
    if not h:
        return False
    v = next(x for x in port["variantes"] if x["id"] == port["aprovada"])
    perfil = {"port": port["id"], "variante": v["id"], "env": v["env"], "motivo": v.get("motivo"),
              "medicao": v.get("resumo"), "referencia": port["diagnostico"]["referencia"],
              "build_original": port["handoff"]["build"]}
    dest = f"~/Games/Commander-Remaster/{port['id']}"
    cmd = f"mkdir -p {dest} && cat > {dest}/perfil.json"
    r = (ssh or ci._ssh)(h, cmd, entrada=json.dumps(perfil, ensure_ascii=False, indent=1).encode(), timeout=60)
    if r.returncode != 0:
        return False
    port["instalada"] = v["id"]
    port["historico"].append({"ts": time.time(), "evento": f"perfil {v['id']} instalado em {dest} (original intacto)"})
    salvar(base, port)
    return True


def atalho_experimental(base: Path, port: dict, variante: str = "original", ssh=None) -> bool:
    """Atalho na coleção COMMANDER — TESTES EXPERIMENTAIS (dc.experimental no Deck). Original intocado."""
    from dc.native import ci
    h = ci.host()
    if not h:
        return False
    v = next((x for x in port["variantes"] if x["id"] == variante), None)
    if v is None:
        return False
    pedido = {"port": port["id"], "jogo": port["handoff"].get("jogo"), "variante": variante, "build": port["handoff"]["build"],
              "env": v.get("env") or {}, "medicao": v.get("resumo")}
    r = (ssh or ci._ssh)(h, "cd ~/deck-commander && python3 -m dc.experimental instalar",
                         entrada=json.dumps(pedido, ensure_ascii=False).encode(), timeout=60)
    ok = r.returncode == 0
    port.setdefault("atalhos", {})[variante] = "instalado" if ok else "falhou"
    port["historico"].append({"ts": time.time(), "evento": f"atalho experimental {variante}: {'ok' if ok else 'falhou'}"})
    salvar(base, port)
    return ok


def rollback(base: Path, port_id: str, ssh=None) -> bool:
    """Desfaz a otimização instalada: tira o atalho da variante e o perfil; o build original continua como estava."""
    from dc.native import ci
    port = next((p for p in carregar(base) if p["id"] == port_id), None)
    if port is None or not port.get("instalada"):
        return False
    h = ci.host()
    if not h:
        return False
    v = port["instalada"]
    gid = f"dcexp-{_slug(port['id'])}-{_slug(v)}"
    cmd = (f"cd ~/deck-commander && python3 -m dc.experimental remover {_sh(gid)}; "
           f"rm -f ~/Games/Commander-Remaster/{_sh(port['id'])}/perfil.json")
    r = (ssh or ci._ssh)(h, cmd, timeout=60)
    if r.returncode != 0:
        return False
    port["historico"].append({"ts": time.time(), "evento": f"rollback de {v}: atalho e perfil removidos (original intacto)"})
    port["instalada"], port.setdefault("atalhos", {})[v] = None, "removido"
    salvar(base, port)
    return True


def ciclo_sincrono(base: Path, medir=None) -> list[str]:
    from dc.native import coordenacao
    feitos = []
    for h in coordenacao.receber_handoffs(base):
        p = registrar_handoff(base, h)
        atalho_experimental(base, p, "original")
        coordenacao.avisar(base, "claude-remaster", f"build {p['id']} recebido; atalho experimental + benchmark de referência na fila")
        feitos.append(f"recebido {p['id']}")
    medir = medir or _medir_no_deck(base)
    for port in carregar(base):
        antes = (port["estado"], len(port["historico"]))
        port = avancar(base, port, medir)
        if (port["estado"], len(port["historico"])) != antes:
            feitos.append(f"{port['id']}: {port['historico'][-1]['evento']}")
            if port["estado"] == "concluido" and instalar(base, port):
                atalho_experimental(base, port, port["aprovada"])
            break  # um passo de Deck por ciclo: não monopoliza o aparelho
    return feitos


def ciclo(base: Path) -> None:
    global _thread
    if _thread is not None and _thread.is_alive():
        return

    def alvo():
        try:
            for f in ciclo_sincrono(base):
                print(f"[remaster] {f}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[remaster] erro: {e!r}", flush=True)
    _thread = threading.Thread(target=alvo, daemon=True, name="remaster")
    _thread.start()
