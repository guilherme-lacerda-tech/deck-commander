"""Agente do RG505 (2.0 §6): roda no PC, que é quem fala com o RG505 por ADB, e manda o "batimento" ao Deck.

Batimento = ligado?, bateria, espaço de cada armazenamento e a lista de jogos por console (lida das pastas, sem
abrir nada). Vai por SSH para o Deck (python3 -m dc.universal receber), onde aparece no /dispositivos e na
biblioteca única do bot. Se o RG505 não responder, não manda nada: o Deck mostra "desligado (visto há X)".

Uso: pythonw rg505_agente.py [--uma-vez]   (a tarefa agendada "DeckCommander RG505 agente" roda a cada 10 min)
Endereços (fora do Git): %LOCALAPPDATA%\DeckCommanderg505_agente.json = {"adb": "<ip:porta>", "deck": "deck@<ip>"}
ou as variáveis DC_RG505_ADB e DC_DECK.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BASE = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share") / "DeckCommander"
try:
    _CFG = json.loads((BASE / "rg505_agente.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    _CFG = {}
ADB = os.environ.get("DC_RG505_ADB") or _CFG.get("adb", "")
DECK = os.environ.get("DC_DECK") or _CFG.get("deck", "")
CHAVE = str(Path.home() / ".ssh/deck_commander_ed25519")
SEM_JANELA = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW: nada pisca na tela do PC
LOG = BASE / "rg505_agente.log"

PASTAS = {"PSP": "psp", "PSX": "psx", "PS2": "ps2", "GBA": "gba", "GB": "gb", "GBC": "gbc", "NES": "nes",
          "SNES": "snes", "N64": "n64", "NDS": "nds", "3DS": "3ds", "CUBE": "gc", "GC": "gc", "MS": "mastersystem",
          "MASTERSYSTEM": "mastersystem", "GENESIS": "genesis", "MD": "genesis", "SWITCH": "switch", "DC": "dreamcast",
          "DREAMCAST": "dreamcast"}
EXT = re.compile(r"\.(iso|cso|chd|pbp|cue|bin|img|gba|gb|gbc|nes|sfc|smc|z64|n64|v64|nds|3ds|cci|cia|rvz|gcm|wbfs|"
                 r"sms|md|gen|smd|nsp|xci|nsz|gdi|cdi|zip|7z)$", re.I)
_ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def adb(*args: str, timeout: int = 60) -> str:
    r = subprocess.run(["adb", "-s", ADB, *args], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, creationflags=SEM_JANELA, env=_ENV)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "adb falhou")
    return r.stdout


def ligado() -> bool:
    try:
        subprocess.run(["adb", "connect", ADB], capture_output=True, timeout=15, creationflags=SEM_JANELA, env=_ENV)
        return adb("get-state", timeout=15).strip() == "device"
    except (RuntimeError, subprocess.TimeoutExpired, OSError):
        return False


def raizes(saida_ls: str) -> list[str]:
    """Pastas de jogos: /sdcard/ROMS e cada cartão em /storage (menos emulated/self)."""
    out = ["/sdcard/ROMS"]
    for nome in saida_ls.split():
        if re.fullmatch(r"[0-9A-F]{4}-[0-9A-F]{4}", nome):
            out += [f"/storage/{nome}", f"/storage/{nome}/RG505-Library/ROMS"]
    return out


def jogos_de(listagem: str, raiz: str) -> list[dict]:
    """listagem = saída de `find <raiz> -maxdepth 3 -type f` . Console = primeira pasta conhecida abaixo da raiz."""
    out = []
    for linha in listagem.splitlines():
        c = linha.strip()
        if not c.startswith(raiz + "/") or not EXT.search(c):
            continue
        partes = c[len(raiz) + 1:].split("/")
        console = PASTAS.get(partes[0].upper()) if len(partes) > 1 else None
        if not console or any(p.lower() in ("cheats", "config", "nand", "log", "sdmc", "sysdata") for p in partes):
            continue
        titulo = re.sub(r"\.[^.]+$", "", partes[-1])
        titulo = re.sub(r"^\d{4} - ", "", titulo)  # "0346 - Daxter (USA)" -> "Daxter (USA)"
        out.append({"titulo": titulo, "console": console, "caminho": c})
    return out


def espaco(df: str) -> list[dict]:
    out = []
    for linha in df.splitlines()[1:]:
        p = linha.split()
        if len(p) >= 6 and (p[5] == "/storage/emulated" or re.fullmatch(r"/storage/[0-9A-F]{4}-[0-9A-F]{4}", p[5])):
            try:
                total, livre = int(p[1]) * 1024, int(p[3]) * 1024
            except ValueError:
                continue
            out.append({"onde": "Interno" if "emulated" in p[5] else "SD", "livre_gb": round(livre / 1e9),
                        "total_gb": round(total / 1e9)})
    return out


def batimento() -> dict:
    bat = re.search(r"level: (\d+)", adb("shell", "dumpsys battery"))
    jogos = []
    for r in raizes(adb("shell", "ls /storage")):
        try:
            jogos += jogos_de(adb("shell", f"find '{r}' -maxdepth 3 -type f 2>/dev/null", timeout=120), r)
        except RuntimeError:
            continue
    vistos, unicos = set(), []
    for j in jogos:
        if j["caminho"] not in vistos:
            vistos.add(j["caminho"]); unicos.append(j)
    versao = adb("shell", "getprop ro.build.version.release").strip()
    return {"id": "rg505", "nome": "Anbernic RG505", "so": f"Android {versao}", "tipo": "portátil",
            "plataformas": sorted({j["console"] for j in unicos}), "emuladores": [],
            "armazenamento": espaco(adb("shell", "df -k")), "bateria": int(bat.group(1)) if bat else None,
            "versao_agente": "1", "jogos": unicos, "visto": time.time()}


def enviar(b: dict) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(b, f, ensure_ascii=False)
        local = f.name
    try:
        remoto = "/tmp/dc-batimento-rg505.json"
        base = ["-i", CHAVE, "-o", "BatchMode=yes", "-o", "ConnectTimeout=15"]
        subprocess.run(["scp", *base, local, f"{DECK}:{remoto}"], check=True, capture_output=True, timeout=60,
                       creationflags=SEM_JANELA)
        subprocess.run(["ssh", *base, DECK, f"cd ~/deck-commander && python3 -m dc.universal receber {remoto} && rm -f {remoto}"],
                       check=True, capture_output=True, timeout=60, creationflags=SEM_JANELA)
    finally:
        os.unlink(local)


def log(msg: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")


def main(argv: list[str]) -> int:
    if not ADB or not DECK:
        log("faltam os endereços em rg505_agente.json (adb e deck)")
        return 2
    if not ligado():
        log("RG505 não respondeu (desligado ou fora da rede)")
        return 0
    try:
        b = batimento()
        enviar(b)
        log(f"ok: {len(b['jogos'])} jogos, bateria {b['bateria']}%")
    except Exception as e:  # noqa: BLE001 - o agente nunca derruba nada: registra e tenta na próxima
        log(f"falhou: {e}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
