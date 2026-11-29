"""Continuar o jogo em outro aparelho: saves sempre iguais entre Deck e RG505, como a nuvem da Steam (pedido do dono
29/11/2026; 2.0 Mobile §19).

Só formatos que são o MESMO arquivo nos dois emuladores (save state não entra: não é compatível entre emuladores):
  PSP  PPSSPP SAVEDATA/<jogo>            (Deck ~/.var/app/org.ppsspp.PPSSPP/…  ↔ RG505 /sdcard/PSP/SAVEDATA)
  PS1  DuckStation memcards/<jogo>.mcd   (Deck ~/.local/share/duckstation    ↔ RG505 DuckStation)
  PS2  PCSX2 memcards/Mcd00N.ps2         (Deck PCSX2                          ↔ RG505 AetherSX2)

Quem vale se decide pela impressão digital, nunca pelo relógio: para cada save guardo como ele estava na última vez
que os dois ficaram iguais ("base"). Mudou só de um lado -> copia para o outro. Mudou dos dois lados (ou, na primeira
vez, já eram diferentes) -> CONFLITO: nada é sobrescrito, as duas versões ficam e o dono escolhe (/saves usar).
Antes de escrever qualquer save, a versão que existia vai para a cópia de segurança. Não escreve com jogo aberto.
O lado do RG505 vem do último pacote de saves que o agente do PC manda (dc/saves_rg505.py); escrever no RG505 é um
pedido na fila que o agente cumpre (com cópia lá também).
"""
from __future__ import annotations

import hashlib
import io
import json
import shutil
import tarfile
import time
from pathlib import Path

from .arquivo_json import gravar, ler

H = Path.home()
DECK = {"psp": H / ".var/app/org.ppsspp.PPSSPP/config/ppsspp/PSP/SAVEDATA",
        "ps1": H / ".local/share/duckstation/memcards",
        "ps2": H / ".var/app/net.pcsx2.PCSX2/config/PCSX2/memcards"}
RG = {"psp": "sdcard/PSP/SAVEDATA",
      "ps1": "sdcard/Android/data/com.github.stenzek.duckstation/files/memcards",
      "ps2": "sdcard/Android/data/xyz.aethersx2.android/files/memcards"}
NOMES = {"psp": "PSP", "ps1": "PS1", "ps2": "PS2"}


def _estado_path(paths) -> Path:
    return paths.state / "saves-continuo.json"


def _hash_arquivos(arqs: dict[str, bytes]) -> str:
    h = hashlib.sha256()
    for nome in sorted(arqs):
        h.update(nome.encode() + b"\0" + hashlib.sha256(arqs[nome]).digest())
    return h.hexdigest()


def item_de(cat: str, rel: str) -> str | None:
    """Caminho relativo à pasta da categoria -> nome do item (PSP: a pasta do jogo; PS1/PS2: o arquivo)."""
    partes = [p for p in rel.split("/") if p]
    if not partes:
        return None
    if cat == "psp":
        return f"psp/{partes[0]}" if len(partes) >= 2 else None
    nome = partes[-1]
    if cat == "ps1" and nome.lower().endswith(".mcd") and len(partes) == 1:
        return f"ps1/{nome}"
    if cat == "ps2" and nome.lower().endswith(".ps2") and len(partes) == 1:
        return f"ps2/{nome}"
    return None


def lado_deck(deck: dict = DECK) -> dict[str, dict[str, bytes]]:
    out: dict[str, dict[str, bytes]] = {}
    for cat, base in deck.items():
        if not base.is_dir():
            continue
        for f in base.rglob("*"):
            if f.is_file():
                rel = f.relative_to(base).as_posix()
                it = item_de(cat, rel)
                if it:
                    out.setdefault(it, {})[rel] = f.read_bytes()
    return out


def lado_rg505(tgz: Path) -> dict[str, dict[str, bytes]]:
    out: dict[str, dict[str, bytes]] = {}
    with tarfile.open(tgz) as t:
        for m in t.getmembers():
            if not m.isfile():
                continue
            nome = m.name.lstrip("./")
            for cat, raiz in RG.items():
                if nome.startswith(raiz + "/"):
                    rel = nome[len(raiz) + 1:]
                    it = item_de(cat, rel)
                    if it:
                        out.setdefault(it, {})[rel] = t.extractfile(m).read()
    return out


def decidir(d: str | None, r: str | None, base: str | None) -> str:
    if d == r:
        return "igual" if d else "nada"
    if d and not r:
        return "deck_para_rg" if base in (None, d) else "conflito"
    if r and not d:
        return "rg_para_deck" if base in (None, r) else "conflito"
    if base == r:
        return "deck_para_rg"
    if base == d:
        return "rg_para_deck"
    return "conflito"  # mudou dos dois lados, ou primeira vez já diferentes


def _guardar_copia(paths, rotulo: str, arqs: dict[str, bytes]) -> Path:
    from datetime import datetime, timezone
    import os
    base = Path(os.environ.get("DC_BACKUP_DIR") or H / "Backups/DeckCommander") / "saves-continuo"
    dest = base / datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S") / rotulo.replace("/", "_")
    for rel, dados in arqs.items():
        p = dest / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(dados)
    return dest


def _escrever_deck(cat: str, arqs: dict[str, bytes], deck: dict) -> None:
    for rel, dados in arqs.items():
        alvo = deck[cat] / rel
        alvo.parent.mkdir(parents=True, exist_ok=True)
        tmp = alvo.with_name(alvo.name + ".dc-tmp")
        tmp.write_bytes(dados)
        tmp.replace(alvo)


def _pedido_rg(paths, it: str, arqs: dict[str, bytes]) -> str:
    """Pacote para o agente gravar no RG505 (caminhos absolutos do RG505 sem a barra inicial)."""
    cat = it.split("/", 1)[0]
    pasta = paths.data / "dispositivos" / "rg505-saves"
    pasta.mkdir(parents=True, exist_ok=True)
    nome = f"{int(time.time() * 1000)}-{it.replace('/', '_')}.tgz"
    with tarfile.open(pasta / nome, "w:gz") as t:
        for rel, dados in arqs.items():
            info = tarfile.TarInfo(f"{RG[cat]}/{rel}")
            info.size = len(dados)
            info.mtime = int(time.time())  # sem isto o arquivo chegava no RG505 com data de 1969
            t.addfile(info, io.BytesIO(dados))
    fila = ler(paths.data / "dispositivos" / "rg505-saves-fila.json", [])
    fila.append({"item": it, "pacote": str(pasta / nome), "hash": _hash_arquivos(arqs), "estado": "pendente",
                 "criado": time.time()})
    gravar(paths.data / "dispositivos" / "rg505-saves-fila.json", fila)
    return nome


def sincronizar(paths, tgz_rg: Path | None = None, deck: dict = DECK, jogo_aberto=None) -> list[str]:
    """Uma rodada. Devolve frases para o Telegram (só o que aconteceu de fato)."""
    from . import ops, saves_rg505
    if tgz_rg is None:
        hs = saves_rg505.historico()
        if not hs:
            return []
        tgz_rg = saves_rg505.pasta() / hs[0]["nome"] / "saves.tgz"
    est = ler(_estado_path(paths), {})
    pend_rg = {j["item"] for j in ler(paths.data / "dispositivos" / "rg505-saves-fila.json", []) if j["estado"] == "pendente"}
    lado_d, lado_r = lado_deck(deck), lado_rg505(tgz_rg)
    msgs = []
    aberto = (jogo_aberto or ops.game_running)()
    for it in sorted(set(lado_d) | set(lado_r)):
        if it in pend_rg:
            continue  # já tem cópia indo para o RG505: espera ela chegar antes de decidir de novo
        d = _hash_arquivos(lado_d[it]) if it in lado_d else None
        r = _hash_arquivos(lado_r[it]) if it in lado_r else None
        e = est.setdefault(it, {})
        acao = decidir(d, r, e.get("base"))
        cat, nome = it.split("/", 1)
        rot = f"{NOMES[cat]} {nome}"
        if acao == "igual":
            e.update(base=d, conflito=None)
        elif acao == "deck_para_rg":
            _pedido_rg(paths, it, lado_d[it])
            msgs.append(f"Save {rot}: Deck mais novo, indo para o RG505.")
        elif acao == "rg_para_deck":
            if aberto:
                continue  # não escreve save com jogo aberto no Deck: tenta na próxima rodada
            existia = it in lado_d
            if existia:
                _guardar_copia(paths, f"deck-{it}", lado_d[it])
            _escrever_deck(cat, lado_r[it], deck)
            e.update(base=r, conflito=None)
            msgs.append(f"Save {rot}: " + ("RG505 mais novo, trouxe para o Deck (a versão anterior ficou guardada)."
                                            if existia else "veio do RG505 para o Deck."))
        elif acao == "conflito" and e.get("conflito") != [d, r]:
            _guardar_copia(paths, f"rg505-{it}", lado_r.get(it, {}))
            e["conflito"] = [d, r]
            msgs.append(f"Save {rot}: mudou no Deck E no RG505. Não sobrescrevi nada; as duas versões estão guardadas. "
                        f"Escolha: /saves usar {it} deck  ou  /saves usar {it} rg505")
    gravar(_estado_path(paths), est)
    return msgs


def usar(paths, it: str, lado: str, deck: dict = DECK) -> str:
    """Resolve um conflito: o lado escolhido vale; o outro fica guardado na cópia de segurança."""
    from . import saves_rg505
    hs = saves_rg505.historico()
    if not hs:
        return "Ainda não tenho os saves do RG505."
    lado_r = lado_rg505(saves_rg505.pasta() / hs[0]["nome"] / "saves.tgz")
    lado_d = lado_deck(deck)
    if it not in lado_d and it not in lado_r:
        return f"Não achei o save {it}."
    est = ler(_estado_path(paths), {})
    cat = it.split("/", 1)[0]
    if lado == "deck":
        if it not in lado_d:
            return "Esse save não existe no Deck."
        _guardar_copia(paths, f"rg505-{it}", lado_r.get(it, {}))
        _pedido_rg(paths, it, lado_d[it])
        est.setdefault(it, {})["conflito"] = None
        gravar(_estado_path(paths), est)
        return f"Vale o do Deck: indo para o RG505 (o do RG505 ficou guardado)."
    if it not in lado_r:
        return "Esse save não existe no RG505."
    from . import ops
    if ops.game_running():
        return "Feche o jogo no Deck antes."
    _guardar_copia(paths, f"deck-{it}", lado_d.get(it, {}))
    _escrever_deck(cat, lado_r[it], deck)
    est.setdefault(it, {}).update(base=_hash_arquivos(lado_r[it]), conflito=None)
    gravar(_estado_path(paths), est)
    return "Vale o do RG505: trazido para o Deck (o do Deck ficou guardado)."


def confirmar_rg(paths, pacote: str, ok: bool) -> None:
    """O agente avisa que gravou (ou não) um pacote no RG505; a base passa a ser o que foi gravado."""
    fila = ler(paths.data / "dispositivos" / "rg505-saves-fila.json", [])
    est = ler(_estado_path(paths), {})
    for j in fila:
        if j["pacote"] == pacote and j["estado"] == "pendente":
            j["estado"] = "feito" if ok else "erro"
            if ok:
                est.setdefault(j["item"], {}).update(base=j["hash"], conflito=None)
            Path(pacote).unlink(missing_ok=True)
    gravar(paths.data / "dispositivos" / "rg505-saves-fila.json", fila[-200:])
    gravar(_estado_path(paths), est)


def texto(paths) -> str:
    est = ler(_estado_path(paths), {})
    conf = [k for k, v in est.items() if v.get("conflito")]
    iguais = [k for k, v in est.items() if v.get("base") and not v.get("conflito")]
    linhas = [f"Saves entre Deck e RG505: {len(iguais)} em dia" + (f", {len(conf)} em conflito" if conf else "") + "."]
    linhas += [f"⚠️ {k}: /saves usar {k} deck  ou  /saves usar {k} rg505" for k in conf]
    linhas.append("Vale para PSP (PPSSPP), PS1 (DuckStation) e PS2 (cartões do PCSX2 e AetherSX2). Save state não vai.")
    return "\n".join(linhas)


def main(argv: list[str]) -> int:
    from .paths import get_paths
    paths = get_paths().ensure()
    if argv[:1] == ["pendentes"]:
        print(json.dumps([j for j in ler(paths.data / "dispositivos" / "rg505-saves-fila.json", [])
                          if j["estado"] == "pendente"]))
        return 0
    if argv[:1] == ["confirmar"] and len(argv) >= 3:
        confirmar_rg(paths, argv[1], argv[2] == "ok")
        return 0
    for m in sincronizar(paths):
        print(m)
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
