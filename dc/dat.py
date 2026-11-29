"""Conferência de ROMs pelas listas No-Intro / Redump (formato DAT "Logiqx XML"), OE-11-27 e DM-2-4.

Os DATs são listas públicas com o hash de cada cópia ORIGINAL de cada jogo. Com eles:
- "original": o arquivo bate com um jogo do DAT (diz qual, com região/versão);
- "não está no DAT": pode ser tradução/hack, versão diferente ou arquivo estragado — não é afirmado qual;
- "sem DAT": não há lista para esse console na pasta.
Pasta dos DATs: ~/.config/deck-commander/dats/ (.dat/.xml soltos ou dentro de .zip). /dats baixar <console> pega os
do Redump (PS1, PS2, PSP, GameCube, Wii, Dreamcast, Saturn, Sega CD) — o site distribui os DATs livremente.
ZIP: confere pelo CRC32 de cada arquivo de dentro (sem descompactar). Demais: SHA-1 do arquivo inteiro.
"""
from __future__ import annotations

import hashlib
import io
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

REDUMP = {"psx": "psx", "ps2": "ps2", "psp": "psp", "gc": "gc", "wii": "wii", "dc": "dc", "saturn": "ss",
          "segacd": "mcd"}


def _pasta(paths) -> Path:
    return paths.config / "dats"


def _ler_dat(dados: bytes, nome: str) -> list[dict]:
    raiz = ET.fromstring(dados)
    titulo = (raiz.findtext("header/name") or nome).strip()
    out = []
    for jogo in raiz.iter("game"):
        for rom in jogo.iter("rom"):
            out.append({"jogo": jogo.get("name", ""), "arquivo": rom.get("name", ""), "dat": titulo,
                        "sha1": (rom.get("sha1") or "").lower(), "crc": (rom.get("crc") or "").lower(),
                        "tamanho": int(rom.get("size") or 0)})
    return out


def indice(paths) -> dict:
    """{"sha1": {hash: rom}, "crc": {(crc, tamanho): rom}} de todos os DATs da pasta (cache por data dos arquivos)."""
    pasta = _pasta(paths)
    arqs = sorted(pasta.glob("*")) if pasta.is_dir() else []
    assinatura = [[a.name, a.stat().st_mtime, a.stat().st_size] for a in arqs]
    cache = paths.state / "dats-indice.json"
    try:
        c = json.loads(cache.read_text("utf-8"))
        if c["assinatura"] == assinatura:
            return {"sha1": c["sha1"], "crc": {tuple(k.split("|")): v for k, v in c["crc"].items()}}
    except (OSError, ValueError, KeyError):
        pass
    roms = []
    for a in arqs:
        try:
            if a.suffix.lower() == ".zip":
                with zipfile.ZipFile(a) as z:
                    for n in z.namelist():
                        if n.lower().endswith((".dat", ".xml")):
                            roms += _ler_dat(z.read(n), n)
            elif a.suffix.lower() in (".dat", ".xml"):
                roms += _ler_dat(a.read_bytes(), a.name)
        except (OSError, ET.ParseError, zipfile.BadZipFile):
            continue
    sha1 = {r["sha1"]: r for r in roms if r["sha1"]}
    crc = {(r["crc"], str(r["tamanho"])): r for r in roms if r["crc"]}
    paths.state.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"assinatura": assinatura, "sha1": sha1, "crc": {"|".join(k): v for k, v in crc.items()}},
                                ensure_ascii=False), "utf-8")
    return {"sha1": sha1, "crc": crc}


def _sha1(p: Path) -> str:
    h = hashlib.sha1()
    with p.open("rb") as f:
        for bloco in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def verificar(paths, rom: str) -> dict:
    """{"situacao": original|nao_esta|sem_dat, "detalhe": str}"""
    idx = indice(paths)
    if not idx["sha1"] and not idx["crc"]:
        return {"situacao": "sem_dat", "detalhe": "Nenhuma lista No-Intro/Redump na pasta de DATs (/dats baixar <console>)."}
    p = Path(rom)
    if not p.exists():
        return {"situacao": "erro", "detalhe": "Arquivo do jogo não encontrado."}
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            for info in z.infolist():
                r = idx["crc"].get((f"{info.CRC:08x}", str(info.file_size)))
                if r:
                    return {"situacao": "original", "detalhe": f"{r['jogo']} — {r['dat']}"}
        return {"situacao": "nao_esta", "detalhe": "Não bate com nenhum jogo das listas (pode ser tradução/hack, outra "
                                                   "versão ou arquivo estragado)."}
    if p.suffix.lower() in (".chd", ".cso", ".rvz", ".nsp", ".xci", ".nsz", ".7z"):
        return {"situacao": "sem_dat", "detalhe": f"Formato {p.suffix} é comprimido/convertido: o hash não é o do disco "
                                                  "original, então a lista não serve para conferir."}
    r = idx["sha1"].get(_sha1(p))
    if r:
        return {"situacao": "original", "detalhe": f"{r['jogo']} — {r['dat']}"}
    return {"situacao": "nao_esta", "detalhe": "Não bate com nenhum jogo das listas (pode ser tradução/hack, outra versão "
                                               "ou arquivo estragado)."}


def baixar_redump(paths, console: str, abrir=None) -> str:
    import urllib.request
    sistema = REDUMP.get(console)
    if not sistema:
        return "O Redump tem lista para: " + ", ".join(sorted(REDUMP)) + ". Cartuchos (NES, SNES, GBA…) usam No-Intro: " \
               "baixe o DAT em datomatic.no-intro.org e ponha em ~/.config/deck-commander/dats/."
    req = urllib.request.Request(f"http://redump.org/datfile/{sistema}/", headers={"User-Agent": "DeckCommander"})
    with (abrir or urllib.request.urlopen)(req, timeout=60) as r:
        dados = r.read(64 * 1024 * 1024)
    try:
        zipfile.ZipFile(io.BytesIO(dados)).namelist()
    except zipfile.BadZipFile:
        return "O Redump não devolveu um arquivo válido agora; tente mais tarde."
    _pasta(paths).mkdir(parents=True, exist_ok=True)
    (_pasta(paths) / f"redump-{sistema}.zip").write_bytes(dados)
    n = len(indice(paths)["sha1"])
    return f"Lista do Redump para {console} guardada ({n} arquivos conhecidos no total)."
