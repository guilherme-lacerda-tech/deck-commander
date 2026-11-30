"""Saves de cartucho (bateria) iguais entre Deck e RG505: GBA, GB, GBC, SNES, NES, Mega Drive, Master System.
Pedido do dono 29/11/2026: "jogar no Deck, parar, pegar o RG505 e continuar" (2.0 Mobile §19).

    python3 -m dc.saves_cartucho simular   -> o que faria agora, sem escrever nada
    python3 -m dc.saves_cartucho ligar | desligar

Usa as MESMAS regras de dc/saves_continuo.py (impressão digital + "base", conflito nunca sobrescreve, cópia de
segurança antes de escrever, não escreve com jogo aberto, o RG505 só recebe por pedido que o agente do PC cumpre).
Diferenças do cartucho:
  Deck   RetroArch: ~/Emulation/saves/retroarch/saves/<núcleo>/<nome da ROM>.srm
  RG505  ao lado da ROM: <nome>.sav (My Boy!, GBA) ou <nome>.srm (Snes9x EX+ e outros)
O par é pelo nome da ROM (sem extensão, sem "(Track N)"); sem par claro não sincroniza. Tamanho diferente entre os
lados (emuladores que gravam blocos diferentes) vira conflito explicado — nunca copia por cima.
Vem DESLIGADO: só simula até o dono ligar (`ligar`).
"""
from __future__ import annotations

import io
import json
import re
import tarfile
import time
from pathlib import Path

from .arquivo_json import gravar, ler
from .saves_continuo import H, _estado_path, _guardar_copia, _hash_arquivos, decidir

RETRO = H / "Emulation/saves/retroarch/saves"
RAIZES_RG = ("storage/7629-D7E8/", "sdcard/ROMS/")
EXT = (".srm", ".sav")
# núcleo do RetroArch do Deck por console (pastas vistas em 29/11: mGBA, Nestopia, Genesis Plus GX)
NUCLEO = {"gba": "mGBA", "gb": "Gambatte", "gbc": "Gambatte", "snes": "Snes9x", "nes": "Nestopia",
          "genesis": "Genesis Plus GX", "megadrive": "Genesis Plus GX", "mastersystem": "Genesis Plus GX",
          "sms": "Genesis Plus GX"}
EXT_RG = {"gba": ".sav"}  # My Boy! grava .sav; o resto .srm


def _norm(stem: str) -> str:
    s = re.sub(r"\(track \d+\)", "", stem.lower())
    return " ".join(re.findall(r"[a-z0-9]+", s))


def _config(paths) -> Path:
    return paths.config / "saves-cartucho.json"


def ligado(paths) -> bool:
    return bool(ler(_config(paths), {}).get("ligado"))


def lado_deck(retro: Path = RETRO) -> dict[str, tuple[Path, bytes]]:
    """item -> (arquivo, conteúdo). Nome repetido em dois núcleos = ambíguo, fica de fora."""
    out: dict[str, tuple[Path, bytes]] = {}
    vistos: set[str] = set()
    if retro.is_dir():
        for f in sorted(retro.glob("*/*")):
            if f.is_file() and f.suffix.lower() in EXT:
                it = "cart/" + _norm(f.stem)
                if it in vistos:
                    out.pop(it, None)
                    continue
                vistos.add(it)
                out[it] = (f, f.read_bytes())
    return out


def lado_rg505(tgz: Path) -> dict[str, tuple[str, bytes]]:
    """item -> (caminho no RG505 sem a barra inicial, conteúdo), a partir do pacote que o agente do PC manda."""
    out: dict[str, tuple[str, bytes]] = {}
    vistos: set[str] = set()
    with tarfile.open(tgz) as t:
        for m in t.getmembers():
            nome = m.name.lstrip("./")
            if not m.isfile() or not nome.startswith(RAIZES_RG) or Path(nome).suffix.lower() not in EXT:
                continue
            it = "cart/" + _norm(Path(nome).stem)
            if it in vistos:
                out.pop(it, None)
                continue
            vistos.add(it)
            out[it] = (nome, t.extractfile(m).read())
    return out


def _caminhos_biblioteca(paths) -> dict[str, dict]:
    """item -> {"console", "deck": caminho da ROM no Deck, "rg505": caminho no RG505} (da biblioteca unificada)."""
    from . import universal as U
    out: dict[str, dict] = {}
    for x in U.biblioteca(paths):
        ap = x.get("aparelhos", {})
        for lado in ("deck", "rg505"):
            c = ap.get(lado)
            if c:
                it = "cart/" + _norm(Path(c).stem)
                out.setdefault(it, {"console": x.get("console")})[lado] = c
    return out


def _destino_rg(rom_rg: str, console: str | None) -> str:
    p = Path(rom_rg.lstrip("/"))
    return (p.parent / (p.stem + EXT_RG.get(console or "", ".srm"))).as_posix()


def _destino_deck(rom_deck: str, console: str | None, retro: Path) -> Path | None:
    nucleo = NUCLEO.get(console or "")
    return retro / nucleo / (Path(rom_deck).stem + ".srm") if nucleo else None


def _pedido_rg(paths, it: str, caminho_rg: str, dados: bytes) -> None:
    pasta = paths.data / "dispositivos" / "rg505-saves"
    pasta.mkdir(parents=True, exist_ok=True)
    nome = f"{int(time.time() * 1000)}-{it.replace('/', '_').replace(' ', '_')}.tgz"
    with tarfile.open(pasta / nome, "w:gz") as t:
        info = tarfile.TarInfo(caminho_rg)
        info.size = len(dados)
        info.mtime = int(time.time())
        t.addfile(info, io.BytesIO(dados))
    fila = ler(paths.data / "dispositivos" / "rg505-saves-fila.json", [])
    fila.append({"item": it, "pacote": str(pasta / nome), "hash": _hash_arquivos({"save": dados}), "estado": "pendente",
                 "criado": time.time()})
    gravar(paths.data / "dispositivos" / "rg505-saves-fila.json", fila)


def plano(paths, tgz_rg: Path, retro: Path = RETRO) -> list[dict]:
    """O que fazer com cada save de cartucho: [{"item", "acao", "motivo", ...}]. Não escreve nada."""
    est = ler(_estado_path(paths), {})
    pend = {j["item"] for j in ler(paths.data / "dispositivos" / "rg505-saves-fila.json", []) if j["estado"] == "pendente"}
    d_, r_ = lado_deck(retro), lado_rg505(tgz_rg)
    bib = None
    out = []
    for it in sorted(set(d_) | set(r_)):
        if it in pend:
            continue
        d = _hash_arquivos({"save": d_[it][1]}) if it in d_ else None
        r = _hash_arquivos({"save": r_[it][1]}) if it in r_ else None
        acao = decidir(d, r, est.get(it, {}).get("base"))
        passo = {"item": it, "acao": acao, "hash_deck": d, "hash_rg": r}
        if acao in ("deck_para_rg", "rg_para_deck") and it in d_ and it in r_ and len(d_[it][1]) != len(r_[it][1]):
            passo.update(acao="conflito", motivo=f"tamanhos diferentes ({len(d_[it][1])} no Deck, {len(r_[it][1])} "
                                                  "no RG505): emuladores diferentes, não copio por cima")
        elif acao == "deck_para_rg":
            if it in r_:
                passo["destino"] = r_[it][0]
            else:
                bib = bib if bib is not None else _caminhos_biblioteca(paths)
                rg = bib.get(it, {}).get("rg505")
                if not rg:
                    passo.update(acao="sem_par", motivo="o jogo não está no RG505")
                else:
                    passo["destino"] = _destino_rg(rg, bib[it].get("console"))
        elif acao == "rg_para_deck":
            if it in d_:
                passo["destino"] = str(d_[it][0])
            else:
                bib = bib if bib is not None else _caminhos_biblioteca(paths)
                info = bib.get(it, {})
                dest = _destino_deck(info["deck"], info.get("console"), retro) if info.get("deck") else None
                if not dest:
                    passo.update(acao="sem_par", motivo="o jogo não está no Deck (ou console sem núcleo conhecido)")
                else:
                    passo["destino"] = str(dest)
        out.append(passo)
    return out


def sincronizar(paths, tgz_rg: Path | None = None, retro: Path = RETRO, jogo_aberto=None) -> list[str]:
    """Uma rodada (só se ligado). Frases para o Telegram com o que aconteceu de fato."""
    from . import ops, saves_rg505
    if not ligado(paths):
        return []
    if tgz_rg is None:
        hs = saves_rg505.historico()
        if not hs:
            return []
        tgz_rg = saves_rg505.pasta() / hs[0]["nome"] / "saves.tgz"
    d_, r_ = lado_deck(retro), lado_rg505(tgz_rg)
    est = ler(_estado_path(paths), {})
    aberto = (jogo_aberto or ops.game_running)()
    msgs = []
    for p in plano(paths, tgz_rg, retro):
        it, acao = p["item"], p["acao"]
        e = est.setdefault(it, {})
        nome = it.split("/", 1)[1]
        if acao == "igual":
            e.update(base=p["hash_deck"], conflito=None)
        elif acao == "deck_para_rg":
            _pedido_rg(paths, it, p["destino"], d_[it][1])
            msgs.append(f"Save {nome}: Deck mais novo, indo para o RG505.")
        elif acao == "rg_para_deck":
            if aberto:
                continue
            alvo = Path(p["destino"])
            if alvo.exists():
                _guardar_copia(paths, f"deck-{it}", {alvo.name: alvo.read_bytes()})
            alvo.parent.mkdir(parents=True, exist_ok=True)
            tmp = alvo.with_name(alvo.name + ".dc-tmp")
            tmp.write_bytes(r_[it][1])
            tmp.replace(alvo)
            e.update(base=p["hash_rg"], conflito=None)
            msgs.append(f"Save {nome}: veio do RG505 para o Deck (a versão anterior ficou guardada).")
        elif acao == "conflito" and e.get("conflito") != [p["hash_deck"], p["hash_rg"]]:
            if it in r_:
                _guardar_copia(paths, f"rg505-{it}", {Path(r_[it][0]).name: r_[it][1]})
            e["conflito"] = [p["hash_deck"], p["hash_rg"]]
            msgs.append(f"Save {nome}: " + (p.get("motivo") or "mudou no Deck E no RG505") +
                        ". Não sobrescrevi nada; as duas versões estão guardadas.")
    gravar(_estado_path(paths), est)
    return msgs


def main(argv: list[str]) -> int:
    from . import saves_rg505
    from .paths import get_paths
    paths = get_paths().ensure()
    if argv[:1] in (["ligar"], ["desligar"]):
        gravar(_config(paths), {"ligado": argv[0] == "ligar"})
        print("Saves de cartucho:", "LIGADOS" if argv[0] == "ligar" else "desligados (só simulação)")
        return 0
    if argv[:1] == ["simular"]:
        hs = saves_rg505.historico()
        if not hs:
            print("Ainda não tenho os saves do RG505.")
            return 1
        p = plano(paths, saves_rg505.pasta() / hs[0]["nome"] / "saves.tgz")
        print(json.dumps(p, ensure_ascii=False, indent=1))
        print(f"{len(p)} save(s); ligado={ligado(paths)}")
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
