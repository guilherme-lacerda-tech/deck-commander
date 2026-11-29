"""Diário gamer e resumo semanal (2.0 §28, melhoria aprovada 6).

Só dado medido: sessões do launch.log ("sessão <id>: N s", gravado ao fechar o jogo — partidas anteriores a 28/11/2026
só têm o "lançando", então contam como jogo iniciado sem horas), estados que o dono marcou, downloads concluídos
do qBittorrent, último backup e ports atualizados. Nada é estimado.
Resumo semanal: domingo 20h (padrão), /resumo agora, /resumo semanal sim|nao.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from pathlib import Path

from .arquivo_json import gravar, ler

RX_SESSAO = re.compile(r"^(\S+) sessão ([^:\s]+): (\d+) s")
RX_LANCA = re.compile(r"^(\S+) lançando ([^:\s]+):")


def sessoes(log: Path, desde: float, ate: float | None = None) -> dict[str, dict]:
    """{game_id: {"aberturas": n, "segundos": s}} no período."""
    out: dict[str, dict] = {}
    ate = ate or time.time()
    try:
        linhas = log.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for ln in linhas:
        m = RX_SESSAO.match(ln) or RX_LANCA.match(ln)
        if not m:
            continue
        try:
            ts = datetime.fromisoformat(m.group(1)).timestamp()
        except ValueError:
            continue
        if not desde <= ts < ate:
            continue
        e = out.setdefault(m.group(2), {"aberturas": 0, "segundos": 0})
        if m.re is RX_SESSAO:
            e["segundos"] += int(m.group(3))
        else:
            e["aberturas"] += 1
    return out


def _horas(s: int) -> str:
    h, m = divmod(int(s) // 60, 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


def resumo(paths, qbt=None, agora: float | None = None, dias: int = 7) -> str:
    agora = agora or time.time()
    desde = agora - dias * 86400
    lm = ler(paths.data / "launch-map.json", {})
    nome = lambda g: lm.get(g, {}).get("title", g)  # noqa: E731
    ss = sessoes(paths.logs / "launch.log", desde, agora)
    linhas = [f"Resumo da semana ({datetime.fromtimestamp(desde):%d/%m} a {datetime.fromtimestamp(agora):%d/%m})"]
    total = sum(e["segundos"] for e in ss.values())
    if ss:
        linhas.append(f"\nJogou {len(ss)} jogo(s)" + (f", {_horas(total)} medidas" if total else "") + ":")
        for g, e in sorted(ss.items(), key=lambda kv: (-kv[1]["segundos"], -kv[1]["aberturas"]))[:8]:
            linhas.append(f"• {nome(g)}" + (f" — {_horas(e['segundos'])}" if e["segundos"] else
                                             f" — aberto {e['aberturas']}x"))
    else:
        linhas.append("\nNenhum jogo aberto no Deck nesta semana.")
    est = [v for v in ler(paths.data / "estados-jogos.json", {}).values() if v.get("em", 0) >= desde]
    zer = [v["titulo"] for v in est if v.get("estado") == "zerado"]
    if zer:
        linhas.append("Zerados: " + ", ".join(zer))
    if qbt is not None:
        try:
            novos = [t["name"] for t in qbt.torrents() if (t.get("completion_on") or 0) >= desde and t.get("progress", 0) >= 1]
            if novos:
                linhas.append(f"\nBaixados: {len(novos)} — " + ", ".join(n[:40] for n in novos[:6]))
        except Exception:  # noqa: BLE001 - qBittorrent fora do ar: o resumo sai sem essa parte
            pass
    try:
        backups = sorted(p.stat().st_mtime for p in paths.backups.glob("*") if p.is_file() or (p.is_dir() and any(p.iterdir())))
        if backups:
            idade = (agora - backups[-1]) / 86400
            linhas.append(f"\nBackup: último há {idade:.0f} dia(s)" + (" — ATENÇÃO, está velho" if idade > 3 else ""))
        else:
            linhas.append("\nBackup: nenhum encontrado — ATENÇÃO")
    except OSError:
        pass
    ports = ler(paths.state / "ports-atualizacao.json", {})
    for pid, e in ports.items():
        if e.get("at", 0) >= desde and e.get("situacao") in ("ok", "falhou"):
            linhas.append(("Port atualizado: " if e["situacao"] == "ok" else "Port com falha: ") + f"{pid} {e.get('versao') or e.get('para', '')}")
    try:
        from . import universal
        off = [d.get("nome", d["id"]) for d in universal.dispositivos(paths, agora) if not d.get("online")]
        sug = universal.o_que_jogar(paths, n=3)
        if off:
            linhas.append("Desligados: " + ", ".join(off))
        if sug:
            linhas.append("\nPara a próxima semana: " + "; ".join(x["titulo"] for x in sug))
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(linhas)


# ---------------- agendamento do resumo -----------------------------------------------------------------------------

def config(paths) -> dict:
    return {"ligado": True, "dia": 6, "hora": 20, **ler(paths.config / "resumo.json", {})}  # dia: 0=seg … 6=dom


def definir(paths, **kw) -> dict:
    c = {**config(paths), **kw}
    gravar(paths.config / "resumo.json", c)
    return c


def hora_de_mandar(paths, agora: float | None = None) -> bool:
    """Verdadeiro uma vez por semana, no dia/hora configurados (ou na primeira chance depois, se o Deck estava
    desligado na hora), nunca duas vezes na mesma semana."""
    c = config(paths)
    if not c["ligado"]:
        return False
    agora = agora or time.time()
    d = datetime.fromtimestamp(agora)
    alvo = (d - timedelta(days=(d.weekday() - c["dia"]) % 7)).replace(hour=c["hora"], minute=0, second=0, microsecond=0)
    if alvo.timestamp() > agora:
        alvo -= timedelta(days=7)
    ultimo = ler(paths.state / "resumo-enviado.json", {}).get("em", 0)
    return ultimo < alvo.timestamp() and agora - alvo.timestamp() < 3 * 86400


def marcar_enviado(paths, agora: float | None = None) -> None:
    gravar(paths.state / "resumo-enviado.json", {"em": agora or time.time()})
