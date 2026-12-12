"""Estado do Commander Port (PS4/PS3) no Deck para os comandos /ps4 e /ps3 do bot.

Só lê marcadores e pastas; a única escrita é o nível de qualidade pedido, aplicado pelo
rodar_port_ps4.sh na próxima vez que o jogo abrir. A formatação das respostas é do dc.bot_consoles (IAs).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

try:
    from dc import bot_consoles
except ImportError:  # pragma: no cover
    bot_consoles = None  # type: ignore[assignment]

EXP = Path.home() / "native" / "commander-exp"


def _roms_ps4(roms_root: Path) -> list[dict]:
    raiz = Path(roms_root).expanduser() / "ps4"
    jogos = []
    for d in sorted(raiz.iterdir()) if raiz.is_dir() else []:
        if (d / "eboot.bin").exists() and (d / "sce_sys" / "param.sfo").exists():
            m = re.search(r"CUSA\d{5}", d.name, re.IGNORECASE)
            jogos.append({"titulo": re.sub(r"\s*\[?CUSA\d{5}\]?\s*", " ", d.name).strip() or d.name,
                          "id": m.group(0).upper() if m else "?"})
    return jogos


def estado(roms_root: Path = Path.home() / "native" / "roms", exp: Path = EXP) -> dict:
    marcas = {p.name for p in (exp / "estado").glob("*")} if (exp / "estado").is_dir() else set()
    e: dict = {"jogos_ps4": _roms_ps4(roms_root)}
    log = exp / "preparar.log"
    if "ps4_bb_build" in marcas:
        e["ps4_build"] = "pronto"
    elif log.exists():
        cauda = log.read_text(encoding="utf-8", errors="replace")[-4000:]
        if "FALHA ps4_bb_build" in cauda.rsplit("início", 1)[-1]:
            e["ps4_build"] = "falhou"
            erro = [l for l in cauda.splitlines() if "error" in l.lower()]
            if erro:
                e["ps4_erro"] = erro[-1].strip()[:200]
        else:
            e["ps4_build"] = "compilando"
    nivel = exp / "ps4_nivel"
    if nivel.exists():
        e["ps4_nivel"] = nivel.read_text(encoding="utf-8").strip()
    cob = exp / "ps3_cobertura.json"
    if cob.exists():
        try:
            e["ps3_cobertura"] = float(json.loads(cob.read_text(encoding="utf-8"))["fracao"])
        except (ValueError, KeyError, TypeError):
            pass
    return e


def aplicar(acao: dict | None, exp: Path = EXP) -> None:
    if acao and acao.get("tipo") == "qualidade":
        exp.mkdir(parents=True, exist_ok=True)
        (exp / "ps4_nivel").write_text(acao["nivel"], encoding="utf-8")


def responder_comando_console(console: str, args: list[str], estado: dict | None = None) -> dict:
    if estado is None:
        func = globals()["estado"]
        try:
            estado = func()
        except TypeError:
            estado = func(Path.home() / "native" / "roms")
    mod = globals().get("bot_consoles")
    if mod is None:  # pragma: no cover
        from dc import bot_consoles as mod  # type: ignore
    return mod.responder(console, args, estado)
