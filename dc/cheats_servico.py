"""Cheats dos jogos retrô (2.0 §35: cheats no painel e no bot), usando a base de cheats que já vem no RetroArch.

Como funciona no RetroArch: com "aplicar cheats ao abrir o jogo" ligado (já está no Deck), ele carrega sozinho o
arquivo <pasta de cheats>/<núcleo>/<nome do jogo>.cht. Aqui escolhemos os cheats da base pelo nome EXATO do jogo
(nunca por parecido: código do jogo errado pode estragar o progresso), traduzimos os nomes e gravamos esse arquivo.
Vale na próxima vez que o jogo abrir (o RetroArch não troca cheat de um jogo já aberto por fora).
RetroAchievements no modo hardcore desliga cheats: o aviso diz isso.
"""
from __future__ import annotations

from pathlib import Path

from . import cheats as C

H = Path.home()
RA = H / ".var/app/org.libretro.RetroArch/config/retroarch"
BASES = (H / ".local/share/flatpak/app/org.libretro.RetroArch/current/active/files/share/libretro/database/cht",
         Path("/var/lib/flatpak/app/org.libretro.RetroArch/current/active/files/share/libretro/database/cht"))
# console do Deck Commander -> (pasta da base de cheats, nome do núcleo que abre o jogo)
CONSOLES = {"nes": ("Nintendo - Nintendo Entertainment System", "Nestopia"),
            "snes": ("Nintendo - Super Nintendo Entertainment System", "Snes9x"),
            "gba": ("Nintendo - Game Boy Advance", "mGBA"),
            "gb": ("Nintendo - Game Boy", "Gambatte"), "gbc": ("Nintendo - Game Boy Color", "Gambatte"),
            "n64": ("Nintendo - Nintendo 64", "Mupen64Plus-Next"),
            "genesis": ("Sega - Mega Drive - Genesis", "Genesis Plus GX"),
            "sms": ("Sega - Master System - Mark III", "Genesis Plus GX"),
            "mastersystem": ("Sega - Master System - Mark III", "Genesis Plus GX"),
            "gg": ("Sega - Game Gear", "Genesis Plus GX")}


def _base(console: str, bases=BASES) -> Path | None:
    if console not in CONSOLES:
        return None
    for b in bases:
        p = b / CONSOLES[console][0]
        if p.is_dir():
            return p
    return None


def _arquivo_do_jogo(console: str, rom: str, ra: Path = RA) -> Path:
    return ra / "cheats" / CONSOLES[console][1] / (Path(rom).stem + ".cht")


def listar(console: str, titulo: str, rom: str, bases=BASES, ra: Path = RA) -> dict:
    if console not in CONSOLES:
        return {"ok": False, "erro": "Cheats daqui só para jogos retrô do RetroArch (NES, SNES, GB/GBC/GBA, N64, Mega Drive, Master System)."}
    base = _base(console, bases)
    if not base:
        return {"ok": False, "erro": "A base de cheats do RetroArch não foi encontrada no Deck."}
    nome = C.achar_cht([f.name for f in base.glob("*.cht")], titulo) or C.achar_cht([f.name for f in base.glob("*.cht")], Path(rom).stem)
    if not nome:
        return {"ok": False, "erro": f"A base de cheats não tem \"{titulo}\" com esse nome exato (não chuto parecido: "
                                     "cheat do jogo errado pode estragar o save)."}
    lista = C.ler_cht((base / nome).read_text("utf-8", "replace"))
    meu = _arquivo_do_jogo(console, rom, ra)
    ativos = set()
    if meu.exists():
        ativos = {c["i"] for c in C.ler_cht(meu.read_text("utf-8", "replace")) if c["enable"]}
    return {"ok": True, "fonte": nome, "cheats": [{"i": c["i"], "nome": C.traduzir_desc(c["desc"]) or f"Cheat {c['i']}",
                                                    "ativo": c["i"] in ativos} for c in lista]}


def aplicar(console: str, titulo: str, rom: str, ativos: set[int], bases=BASES, ra: Path = RA) -> dict:
    info = listar(console, titulo, rom, bases, ra)
    if not info["ok"]:
        return info
    base = _base(console, bases)
    lista = C.ler_cht((base / info["fonte"]).read_text("utf-8", "replace"))
    destino = _arquivo_do_jogo(console, rom, ra)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if not ativos:
        destino.unlink(missing_ok=True)
        return {"ok": True, "texto": f"Cheats de {titulo} desligados (vale na próxima vez que o jogo abrir)."}
    tmp = destino.with_suffix(".cht.tmp")
    tmp.write_text(C.escrever_cht(C.com_ativos(lista, ativos)), "utf-8")
    tmp.replace(destino)
    nomes = [C.traduzir_desc(c["desc"]) for c in lista if c["i"] in ativos]
    return {"ok": True, "texto": f"{len(nomes)} cheat(s) ligado(s) em {titulo}: {', '.join(nomes[:5])}. Vale na próxima vez "
                                 "que o jogo abrir. Se o RetroAchievements estiver no modo hardcore, os cheats ficam desligados por ele."}
