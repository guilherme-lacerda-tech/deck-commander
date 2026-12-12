"""Registro dinâmico de plataformas (pedido 12/12, itens 4 e 5): um lugar só, compartilhado por Web, Deck, Android e bot.

Base = o que o projeto já conhece (dc/emulators.CONSOLES: extensões e emulador do Deck; dc/dispositivos: o que cada
aparelho roda) + uma lista de catálogo para plataformas sem execução ainda. O dono acrescenta ou ajusta plataformas
pelo painel; isso fica em data/plataformas.json e vence a base (campo por campo).

Estar no catálogo NÃO quer dizer que roda: "execucao" separa catalogo | emulacao | nativo | streaming | port.
"""
from __future__ import annotations

import re
import time

from .arquivo_json import gravar, ler

ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
CAMPOS = ("nome", "curto", "icone", "categoria", "fabricante", "extensoes", "formatos", "emuladores", "runtimes",
          "dispositivos", "instalacao", "fontes", "traducao", "execucao", "apelidos")
LISTAS = {"extensoes", "formatos", "emuladores", "runtimes", "dispositivos", "instalacao", "fontes", "traducao", "apelidos"}

# só catálogo (sem emulador gerenciado pelo Commander ainda): (id, nome, curto, fabricante, categoria)
_CATALOGO = [
    ("ps5", "PlayStation 5", "PS5", "Sony", "console"), ("vita", "PlayStation Vita", "Vita", "Sony", "portatil"),
    ("vb", "Virtual Boy", "VB", "Nintendo", "console"), ("xone", "Xbox One", "XOne", "Microsoft", "console"),
    ("xseries", "Xbox Series", "XSeries", "Microsoft", "console"), ("32x", "Sega 32X", "32X", "Sega", "console"),
    ("a2600", "Atari 2600", "2600", "Atari", "console"), ("a5200", "Atari 5200", "5200", "Atari", "console"),
    ("a7800", "Atari 7800", "7800", "Atari", "console"), ("jaguar", "Atari Jaguar", "Jaguar", "Atari", "console"),
    ("lynx", "Atari Lynx", "Lynx", "Atari", "portatil"), ("linux", "Linux", "Linux", "", "computador"),
    ("mac", "macOS", "Mac", "Apple", "computador"), ("dos", "DOS", "DOS", "", "computador"),
    ("amiga", "Amiga", "Amiga", "Commodore", "computador"), ("c64", "Commodore 64", "C64", "Commodore", "computador"),
    ("msx", "MSX", "MSX", "", "computador"), ("web", "Jogos de navegador", "Web", "", "computador"),
    ("mame", "MAME", "MAME", "", "arcade"), ("neogeo", "Neo Geo", "Neo Geo", "SNK", "arcade"),
    ("fbneo", "FinalBurn Neo", "FBNeo", "", "arcade"), ("cps1", "CPS1", "CPS1", "Capcom", "arcade"),
    ("cps2", "CPS2", "CPS2", "Capcom", "arcade"), ("cps3", "CPS3", "CPS3", "Capcom", "arcade"),
    ("android", "Android", "Android", "Google", "movel"), ("ios", "iOS", "iOS", "Apple", "movel"),
    ("homebrew", "Homebrew", "Homebrew", "", "categoria"), ("indie", "Jogos independentes", "Indie", "", "categoria"),
    ("ports", "Ports nativos", "Ports", "", "categoria"), ("recomp", "Recompilações", "Recomp", "", "categoria"),
]
_FABRICANTE = {"ps": "Sony", "psx": "Sony", "psp": "Sony", "gc": "Nintendo", "wii": "Nintendo", "n": "Nintendo",
               "gb": "Nintendo", "nds": "Nintendo", "snes": "Nintendo", "nes": "Nintendo", "switch": "Nintendo",
               "x": "Microsoft", "xbox": "Microsoft", "genesis": "Sega", "sms": "Sega", "gg": "Sega", "segacd": "Sega",
               "saturn": "Sega", "dc": "Sega", "pce": "NEC"}


def _fabricante(cid: str) -> str:
    for pre, f in sorted(_FABRICANTE.items(), key=lambda kv: -len(kv[0])):
        if cid.startswith(pre):
            return f
    return ""


def base() -> dict[str, dict]:
    from . import dispositivos as D
    from .emulators import CONSOLES
    from .universal import CONSOLES as NOMES
    out: dict[str, dict] = {}
    for cid, spec in CONSOLES.items():
        devs = [a for a in ("deck", "rg505", "celular") if D.compatibilidade(a, cid)[0] in ("bom", "varia")]
        exe = "streaming" if spec.get("remoto") else "port" if spec.get("port") else "emulacao"
        out[cid] = {"id": cid, "nome": spec.get("label", cid), "curto": NOMES.get(D.APELIDO.get(cid, cid), NOMES.get(cid, cid)),
                    "icone": "", "categoria": "computador" if cid in ("pc", "doom") else "console",
                    "fabricante": _fabricante(cid), "extensoes": list(spec.get("exts", [])), "formatos": [],
                    "emuladores": [], "runtimes": [], "dispositivos": devs, "instalacao": ["commander"],
                    "fontes": [], "traducao": [], "execucao": exe, "apelidos": [], "base": True}
    for cid, nome, curto, fab, cat in _CATALOGO:
        out.setdefault(cid, {"id": cid, "nome": nome, "curto": curto, "icone": "", "categoria": cat, "fabricante": fab,
                             "extensoes": [], "formatos": [], "emuladores": [], "runtimes": [], "dispositivos": [],
                             "instalacao": [], "fontes": [], "traducao": [], "execucao": "catalogo", "apelidos": [],
                             "base": True})
    for cid, nome in NOMES.items():  # nomes do catálogo universal (mastersystem, 3ds…) também são plataformas
        out.setdefault(cid, {**out.get(D.APELIDO.get(cid, ""), {}), "id": cid, "nome": nome, "curto": nome, "base": True}
                       if D.APELIDO.get(cid) in out else
                       {"id": cid, "nome": nome, "curto": nome, "icone": "", "categoria": "console", "fabricante": "",
                        "extensoes": [], "formatos": [], "emuladores": [], "runtimes": [], "dispositivos": [],
                        "instalacao": [], "fontes": [], "traducao": [], "execucao": "catalogo", "apelidos": [],
                        "base": True})
    return out


def _arq(paths):
    return paths.data / "plataformas.json"


def todas(paths) -> list[dict]:
    b = base()
    for cid, mud in ler(_arq(paths), {}).items():
        if mud.get("removida"):
            b.pop(cid, None)
            continue
        b[cid] = {**b.get(cid, {"id": cid, "base": False, **{c: [] if c in LISTAS else "" for c in CAMPOS}}),
                  **{k: v for k, v in mud.items() if k in CAMPOS}, "id": cid, "personalizada": True}
    return sorted(b.values(), key=lambda p: (p.get("categoria") != "console", p.get("fabricante") or "~", p["nome"]))


def obter(paths, cid: str) -> dict | None:
    return next((p for p in todas(paths) if p["id"] == cid), None)


def _limpar(dados: dict) -> dict:
    out = {}
    for c in CAMPOS:
        if c not in dados:
            continue
        v = dados[c]
        if c in LISTAS:
            if isinstance(v, str):
                v = [x.strip() for x in v.split(",")]
            v = [str(x).strip()[:60] for x in (v or []) if str(x).strip()][:40]
        else:
            v = str(v or "").strip()[:80]
        out[c] = v
    if "extensoes" in out:
        out["extensoes"] = [e if e.startswith(".") else "." + e for e in (x.lower() for x in out["extensoes"])]
    if out.get("execucao") and out["execucao"] not in ("catalogo", "emulacao", "nativo", "streaming", "port"):
        raise ValueError("execução: catalogo, emulacao, nativo, streaming ou port")
    return out


def salvar(paths, cid: str, dados: dict) -> dict:
    cid = str(cid or "").strip().lower()
    if not ID.match(cid):
        raise ValueError("id da plataforma: letras minúsculas, números, - ou _ (até 32)")
    limpo = _limpar(dados)
    if cid not in base() and not limpo.get("nome"):
        raise ValueError("informe o nome da plataforma")
    reg = ler(_arq(paths), {})
    reg[cid] = {**{k: v for k, v in reg.get(cid, {}).items() if k != "removida"}, **limpo, "em": time.time()}
    gravar(_arq(paths), reg)
    return obter(paths, cid)


def remover(paths, cid: str) -> bool:
    reg = ler(_arq(paths), {})
    if cid in base():
        reg[cid] = {"removida": True, "em": time.time()}  # some do painel; desfaz com restaurar
    elif reg.pop(cid, None) is None:
        return False
    gravar(_arq(paths), reg)
    return True


def restaurar(paths, cid: str) -> bool:
    reg = ler(_arq(paths), {})
    if reg.pop(cid, None) is None:
        return False
    gravar(_arq(paths), reg)
    return True
