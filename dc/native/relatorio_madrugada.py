"""RESULTADO_MADRUGADA.md: gerado pelo worker a cada ciclo, só com evidência registrada (nada inventado).

Fontes: metricas.jsonl (inferências reais), planejamento.jsonl (planos), git log (publicações das IAs),
publicacao.json (versão no GitHub/Deck, gravado por quem publicou), auditoria/matriz_acervo.json,
pendencias_dono.md (o que só o dono pode fornecer). Cópia extra: relatorio.json {"copia": "<caminho>"} na base.
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path


def _jsonl(p: Path) -> list[dict]:
    out = []
    try:
        for linha in p.read_text("utf-8").splitlines():
            try:
                out.append(json.loads(linha))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def _json(p: Path, padrao):
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return padrao


def _hora(ts):
    return time.strftime("%d/%m %H:%M", time.localtime(ts)) if ts else "-"


def gerar(base: Path, repo: Path, desde: float | None = None, agora: float | None = None) -> str:
    agora = agora or time.time()
    cfg = _json(base / "relatorio.json", {})
    desde = desde or cfg.get("desde") or agora - 12 * 3600
    met = [m for m in _jsonl(base / "metricas.jsonl") if m.get("tipo") == "ia_local" and m.get("ts", 0) >= desde]
    plan = [e for e in _jsonl(base / "planejamento" / "planejamento.jsonl") if e.get("ts", 0) >= desde]
    pub = _json(base / "publicacao.json", {})
    aud = _json(base / "auditoria" / "matriz_acervo.json", {})
    out = [f"# RESULTADO DA MADRUGADA", "", f"Gerado {_hora(agora)} pelo worker (automático; período desde {_hora(desde)}).",
           "Só entra aqui o que tem registro. Objetivo ≠ implementação ≠ teste ≠ execução real.", ""]
    out += ["## Versão", f"- publicada no GitHub: {pub.get('github', '-')}", f"- instalada no Deck: {pub.get('deck', '-')}",
            f"- testes da versão publicada: {pub.get('testes', '-')}", ""]
    out += ["## Trabalho das IAs (inferências reais)"]
    for slot in ("ollama", "ps4", "nuvem"):
        lane = sorted((m for m in met if m.get("equipamento") == slot), key=lambda m: m["ts"])
        seg = sum(m.get("inferencia_s") or 0 for m in lane)
        ok = sum(1 for m in lane if m.get("passou"))
        ocioso = 0.0
        marcas = [desde] + [m["ts"] for m in lane] + [agora]
        for a, b in zip(marcas, marcas[1:]):
            ocioso += max(0.0, (b - a) - 600)  # intervalo sem resultado além de 10 min (estimativa conservadora)
        out.append(f"- {slot}: {len(lane)} inferências, {ok} aprovadas, {seg / 60:.0f} min de inferência, "
                   f"~{ocioso / 3600:.1f} h sem resultado (intervalos > 10 min)")
    out += ["", "## Implementações aprovadas (oráculo passou)"]
    aprov = [m for m in met if m.get("passou")]
    out += [f"- {_hora(m['ts'])} {m.get('etapa')} ({m.get('modelo')})" for m in aprov[-40:]] or ["- nenhuma"]
    out += ["", "## Reprovadas (última de cada etapa)"]
    rep = {}
    for m in met:
        if not m.get("passou"):
            rep[m.get("etapa")] = m
    out += [f"- {_hora(m['ts'])} {e} ({m.get('modelo')})" for e, m in list(rep.items())[-25:]] or ["- nenhuma"]
    try:
        log = subprocess.run(["git", "log", f"--since=@{int(desde)}", "--format=%h %s"], cwd=repo,
                             capture_output=True, text=True, timeout=30).stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        log = []
    publ = [l for l in log if " Publica " in l]
    out += ["", f"## Commits no período: {len(log)} (publicações das IAs: {len(publ)})"]
    out += [f"- {l[:110]}" for l in publ[:30]]
    cont = {}
    for e in plan:
        cont[e.get("tipo")] = cont.get(e.get("tipo"), 0) + 1
    out += ["", "## Planejador", f"- eventos: {cont or '-'}"]
    if aud:
        s = aud.get("resumo", {})
        out += ["", "## Auditoria do acervo (somente leitura)",
                f"- itens: {s.get('total')} · reaproveitáveis: {s.get('reaproveitaveis')} · novo dump: {s.get('novo_dump')}",
                f"- motivos: {s.get('por_motivo')}", "- matriz: auditoria/matriz_acervo.md (com procedência)"]
    out += ["", "## Builds e testes no Deck", f"- {pub.get('builds', 'nenhum build de jogo novo registrado')}", "",
            "## Consultas ao ChatGPT", f"- {cfg.get('chatgpt', 'nenhuma registrada')}", ""]
    try:
        out += ["## Depende do dono", (base / "pendencias_dono.md").read_text("utf-8").strip(), ""]
    except OSError:
        pass
    texto = "\n".join(out) + "\n"
    (base / "RESULTADO_MADRUGADA.md").write_text(texto, "utf-8")
    if cfg.get("copia"):
        try:
            Path(cfg["copia"]).write_text(texto, "utf-8")
        except OSError:
            pass
    return texto
