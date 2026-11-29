"""Trazer jogos do RG505 para o Deck (pedido do dono, 29/11/2026: "tem muito jogo no RG505 que poderia estar nas
bibliotecas pra eu poder baixar dele").

Caminho: o Deck guarda o pedido (data/dispositivos/deck-fila.json); o agente do PC (tools/pc/rg505_agente.py),
que é quem fala com o RG505 por ADB, copia os arquivos do jogo (o .cue e todas as faixas .bin, o .m3u e os discos),
confere tamanho, calcula o sha256 e manda para a área de recebimento do Deck por scp. Aqui:

  1. confere o sha256 de cada arquivo (nada entra se um arquivo chegou diferente);
  2. confere o espaço (deixa 20 GB livres);
  3. põe em ~/Emulation/roms/<console>/ (jogo de vários arquivos numa pasta com o nome do jogo); GameCube que
     está em .7z no RG505 é extraído aqui (o Dolphin não abre .7z), e o .7z não fica;
  4. registra os arquivos como trazidos pelo Deck Commander (assim entram na biblioteca mesmo com EmuDeck);
  5. cria o atalho no Steam (a mesma função do /sync) e avisa no Telegram.

Nada é baixado da internet: o arquivo é o mesmo que já está no RG505. Também é o que deixa o jogo pronto para o
celular depois (o app baixa da biblioteca do Deck pela Commander API).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from .arquivo_json import gravar, ler

DESTINO = "deck"
# console da biblioteca universal -> pasta/console do Deck (dc/emulators)
CONSOLE_DECK = {"mastersystem": "sms", "3ds": "n3ds"}
RESERVA = 20 * 10**9
_ID = re.compile(r"^[0-9]+-[0-9]+$")


def _fila(paths) -> Path:
    return paths.data / "dispositivos" / f"{DESTINO}-fila.json"


def _area(paths, jid: str) -> Path:
    return paths.data / "receber-rg505" / jid


def console_deck(console: str | None) -> str | None:
    c = CONSOLE_DECK.get(console or "", console)
    from .emulators import CONSOLES
    return c if c in CONSOLES else None


def pedir(paths, consulta: str, agora: float | None = None) -> tuple[str, list[dict]]:
    from . import universal as U
    itens = [x for x in U.achar(U.biblioteca(paths), consulta) if "rg505" in x["aparelhos"]]
    if not itens:
        return f"Não achei \"{consulta}\" entre os jogos do RG505.", []
    exatos = [x for x in itens if U._sem_acento(x["titulo"]) == U._sem_acento(consulta)]
    if len(itens) > 1 and len(exatos) != 1:
        return "Qual deles?", itens[:8]
    x = exatos[0] if exatos else itens[0]
    if "deck" in x["aparelhos"]:
        return f"{x['titulo']} já está no Deck.", []
    c = console_deck(x["console"])
    if not c:
        return f"O Deck ainda não abre jogos de {U.CONSOLES.get(x['console'], x['console'])}.", []
    fila = ler(_fila(paths), [])
    if any(j["chave"] == x["chave"] and j["estado"] in ("pendente", "copiando") for j in fila):
        return f"{x['titulo']} já está na fila para vir do RG505.", []
    jid = f"{int(agora or time.time())}-{len(fila)}"
    fila.append({"id": jid, "chave": x["chave"], "titulo": x["titulo"], "console": c,
                 "origem": x["aparelhos"]["rg505"], "estado": "pendente", "criado": agora or time.time()})
    gravar(_fila(paths), fila[-300:])
    return (f"Na fila: {x['titulo']} vem do RG505 para o Deck. O PC copia com o RG505 ligado (por Wi-Fi demora: "
            "um jogo de PSP leva uns minutos) e eu aviso aqui quando estiver na biblioteca.", [])


def so_no_rg505(paths) -> list[dict]:
    """Jogos que estão no RG505 e não no Deck, com o estado do pedido (para o painel e o /rg505)."""
    from . import universal as U
    fila = {j["chave"]: j for j in ler(_fila(paths), [])}
    out = []
    for x in U.biblioteca(paths):
        if "rg505" in x["aparelhos"] and "deck" not in x["aparelhos"]:
            j = fila.get(x["chave"])
            out.append({"titulo": x["titulo"], "console": x["console"], "abre": bool(console_deck(x["console"])),
                        "pedido": j["estado"] if j else None})
    return out


def pendentes(paths) -> list[dict]:
    """Pendentes + os que ficaram "copiando" há mais de 6 h (o PC desligou no meio: recomeça)."""
    agora = time.time()
    return [j for j in ler(_fila(paths), []) if j["estado"] == "pendente"
            or (j["estado"] == "copiando" and agora - j.get("inicio", 0) > 6 * 3600)]


def _marcar(paths, jid: str, **campos) -> dict | None:
    fila = ler(_fila(paths), [])
    alvo = None
    for j in fila:
        if j["id"] == jid:
            j.update(campos)
            alvo = j
    gravar(_fila(paths), fila)
    return alvo


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _nome_pasta(titulo: str) -> str:
    t = re.sub(r"\s*\((Disc|Disco) \d+\)|\s*\(Track \d+\)", "", titulo)
    return re.sub(r'[\\/:*?"<>|]', "", t).strip() or "jogo"


def receber(paths, jid: str, roms: Path | None = None, biblioteca: bool = True, run=subprocess.run) -> str:
    """Instala o que o agente deixou em data/receber-rg505/<jid>/ (arquivos + SHA256SUMS)."""
    if not _ID.match(jid):
        raise ValueError(f"pedido inválido: {jid}")
    job = next((j for j in ler(_fila(paths), []) if j["id"] == jid), None)
    if not job:
        raise ValueError(f"pedido {jid} não está na fila")
    area = _area(paths, jid)
    somas = {}
    for ln in (area / "SHA256SUMS").read_text("utf-8").splitlines():
        if ln.strip():
            h, _, nome = ln.partition("  ")
            if "/" in nome or nome in ("", ".", "..") or nome == "SHA256SUMS":
                raise ValueError(f"nome estranho no SHA256SUMS: {nome!r}")
            somas[nome] = h.strip().lower()
    if not somas:
        raise ValueError("nenhum arquivo chegou")
    for nome, h in somas.items():
        p = area / nome
        if not p.is_file() or _sha(p) != h:
            raise ValueError(f"{nome} chegou diferente do RG505 (sha256): o PC copia de novo na próxima rodada")
    roms = roms or Path.home() / "Emulation/roms"
    destino = roms / job["console"]
    tamanho = sum((area / n).stat().st_size for n in somas)
    destino.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(destino).free - tamanho * 2 < RESERVA:
        raise ValueError("pouco espaço no Deck (deixo 20 GB livres)")
    varios = len(somas) > 1
    pasta = destino / _nome_pasta(job["titulo"]) if varios else destino
    sete = [n for n in somas if n.lower().endswith(".7z")]
    if sete and job["console"] in ("gc", "wii"):  # Dolphin não abre .7z: extrai aqui, numa pasta do jogo
        pasta = destino / _nome_pasta(job["titulo"])
        pasta.mkdir(parents=True, exist_ok=True)
        r = run(["7z", "x", "-y", f"-o{pasta}", str(area / sete[0])], capture_output=True, text=True, timeout=3600)
        if r.returncode != 0:
            raise ValueError("não consegui extrair o .7z: " + (r.stderr or r.stdout).strip()[-200:])
        colocados = [str(p) for p in pasta.rglob("*") if p.is_file()]
    else:
        pasta.mkdir(parents=True, exist_ok=True)
        colocados = []
        for nome in somas:
            alvo = pasta / nome
            if alvo.exists() and _sha(alvo) != somas[nome]:
                raise ValueError(f"já existe outro {nome} no Deck: não sobrescrevo")
            tmp = alvo.with_name(alvo.name + ".dc-recebendo")
            shutil.move(str(area / nome), tmp)
            tmp.replace(alvo)
            colocados.append(str(alvo))
    from . import syncer
    st = syncer._state(paths)
    st.setdefault("ingested", {})[f"rg505-{jid}"] = {"name": job["titulo"], "files": colocados + ([str(pasta)] if varios or sete else []),
                                                    "origem": "rg505", "em": time.time()}
    syncer._save_state(paths, st)
    shutil.rmtree(area, ignore_errors=True)
    bib = ""
    if biblioteca:
        from .receber import _biblioteca
        bib = _biblioteca()
    _marcar(paths, jid, estado="feito", fim=time.time(), avisar=True, msg=bib[:200])
    return f"{job['titulo']}: veio do RG505 ({len(colocados)} arquivo(s), {tamanho / 1e9:.2f} GB). {bib}".strip()


def concluir_erro(paths, jid: str, msg: str) -> None:
    _marcar(paths, jid, estado="erro", fim=time.time(), avisar=True, msg=msg[:300])


def avisos(paths) -> list[str]:
    fila = ler(_fila(paths), [])
    out = []
    for j in fila:
        if j.get("avisar"):
            out.append(f"🎮 {j['titulo']} chegou do RG505 e já está na biblioteca do Deck." if j["estado"] == "feito"
                       else f"Não consegui trazer {j['titulo']} do RG505: {j.get('msg') or 'erro'}")
            j["avisar"] = False
    if out:
        gravar(_fila(paths), fila)
    return out


def texto(paths) -> str:
    itens = so_no_rg505(paths)
    if not itens:
        return "Todo jogo do RG505 já está no Deck (ou o RG505 ainda não mandou a lista)."
    from . import universal as U
    por: dict[str, int] = {}
    for x in itens:
        por[x["console"]] = por.get(x["console"], 0) + 1
    resumo = ", ".join(f"{U.CONSOLES.get(c, c)} {n}" for c, n in sorted(por.items(), key=lambda kv: -kv[1]))
    pend = [x for x in itens if x["pedido"] in ("pendente", "copiando")]
    ls = [f"{len(itens)} jogos estão só no RG505: {resumo}."]
    if pend:
        ls.append("Vindo agora: " + ", ".join(x["titulo"] for x in pend[:10]))
    ls.append("/trazer_rg505 <jogo> — copia para o Deck (o PC faz, com o RG505 ligado)")
    return "\n".join(ls)


def main(argv: list[str]) -> int:
    from .paths import get_paths
    paths = get_paths().ensure()
    if argv[:1] == ["pendentes"]:
        print(json.dumps(pendentes(paths), ensure_ascii=False))
        return 0
    if argv[:1] == ["copiando"] and len(argv) > 1:
        _marcar(paths, argv[1], estado="copiando", inicio=time.time())
        return 0
    if argv[:1] == ["area"] and len(argv) > 1:
        a = _area(paths, argv[1])
        shutil.rmtree(a, ignore_errors=True)
        a.mkdir(parents=True)
        print(a)
        return 0
    if argv[:1] == ["receber"] and len(argv) > 1:
        try:
            print(receber(paths, argv[1]))
            return 0
        except (OSError, ValueError) as e:
            concluir_erro(paths, argv[1], str(e))
            print(f"ERRO: {e}")
            return 1
    if argv[:1] == ["erro"] and len(argv) > 2:
        concluir_erro(paths, argv[1], " ".join(argv[2:]))
        return 0
    if argv[:1] == ["pedir"] and len(argv) > 1:
        print(pedir(paths, " ".join(argv[1:]))[0])
        return 0
    print(texto(paths))
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
