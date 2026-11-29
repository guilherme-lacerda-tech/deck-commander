"""Commander Multiplayer — preparar partida com o irmão (2.0 §30).

/multiplayer            → jogos que os dois têm e que dá para jogar em rede (pelo catálogo que o Deck dele publica)
/multiplayer <jogo>     → confere tudo antes: par configurado e online, Tailscale, o jogo nos dois, MESMO arquivo
                          (netplay exige a mesma ROM: hash igual) e console com netplay. Diz o que falta.
Netplay aqui é o do RetroArch (/netplay). Consoles fora da lista não são prometidos.
"""
from __future__ import annotations

import re
import unicodedata

NETPLAY = {"nes", "snes", "genesis", "mastersystem", "sms", "gb", "gbc", "gba"}


def _n(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[\(\[].*?[\)\]]", " ", t)
    return " ".join(re.findall(r"[a-z0-9]+", t))


def em_comum(meus: list[dict], do_par: list[dict]) -> list[dict]:
    """meus/do_par: [{"titulo","console","hash"?}]. Mesmo console e título; marca se o arquivo é o mesmo."""
    par = {}
    for j in do_par:
        par.setdefault((j.get("console"), _n(j["titulo"])), []).append(j)
    out = []
    for j in meus:
        for p in par.get((j.get("console"), _n(j["titulo"])), []):
            mesmo = bool(j.get("hash") and p.get("hash") and j["hash"] == p["hash"])
            out.append({"titulo": j["titulo"], "console": j.get("console"), "mesmo_arquivo": mesmo,
                        "netplay": j.get("console") in NETPLAY})
            break
    return sorted(out, key=lambda x: (not x["netplay"], not x["mesmo_arquivo"], x["titulo"].casefold()))


def meus_jogos(paths) -> list[dict]:
    from . import remove, syncer
    lm = remove.effective_map(paths)
    ing = syncer._state(paths).get("ingested", {})
    por_arquivo = {f: h for h, d in ing.items() for f in d.get("files", [])}
    return [{"titulo": e["title"], "console": e.get("console"), "hash": por_arquivo.get(e.get("rom", ""))}
            for g, e in lm.items() if not e.get("removed")]


def preparar(paths, nome: str, par_online, catalogo_par: list[dict], meu_ip: str | None, meus: list[dict]) -> str:
    linhas = [f"Partida em rede: {nome}"]
    falta = False
    if not catalogo_par and par_online is None:
        return ("O Deck do seu irmão ainda não está ligado ao seu. Quando ele instalar o Deck Commander: "
                "/familia par <nome> <deck@ip-tailscale-dele> e /familia chave.")
    linhas.append(("✅" if par_online else "⚠️") + (" Deck do par ligado" if par_online else " Deck do par desligado ou fora da rede"))
    falta |= not par_online
    linhas.append(("✅ Seu Tailscale: " + meu_ip) if meu_ip else "⚠️ Tailscale deste Deck desligado")
    falta |= not meu_ip
    alvo = [x for x in em_comum(meus, catalogo_par) if _n(nome) in _n(x["titulo"])]
    if not alvo:
        linhas.append("⚠️ Esse jogo não está nos dois Decks (/familia puxar manda o seu para ele)")
        return "\n".join(linhas + ["Ainda não dá para jogar."])
    x = alvo[0]
    if x["netplay"]:
        linhas.append(f"✅ {x['titulo']}: console com netplay (RetroArch)")
    else:
        falta = True
        linhas.append(f"⚠️ {x['titulo']}: jogo em rede para esse console não é suportado aqui")
    if x["mesmo_arquivo"]:
        linhas.append("✅ Mesmo arquivo nos dois (o netplay exige)")
    else:
        falta = True
        linhas.append("⚠️ Arquivos diferentes ou sem como comparar: o netplay pode não conectar. /familia puxar deixa igual")
    linhas.append("Pronto: /netplay " + nome + " convida ele." if not falta else "Resolva os pontos ⚠️ e tente de novo.")
    return "\n".join(linhas)


def lista(meus: list[dict], catalogo_par: list[dict]) -> str:
    cs = em_comum(meus, catalogo_par)
    if not catalogo_par:
        return "Ainda não tenho o catálogo do Deck do seu irmão (ele precisa estar pareado: /familia)."
    if not cs:
        return "Nenhum jogo em comum ainda."
    linhas = ["Jogos que vocês dois têm:"]
    for x in cs[:30]:
        marca = "🎮 rede" if x["netplay"] and x["mesmo_arquivo"] else ("rede, arquivo diferente" if x["netplay"] else "sem rede")
        linhas.append(f"• {x['titulo']} ({x['console']}) — {marca}")
    linhas.append("/multiplayer <jogo> confere tudo antes de convidar.")
    return "\n".join(linhas)
