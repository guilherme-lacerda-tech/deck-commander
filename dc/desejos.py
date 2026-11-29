"""Lista de desejos com radar (2.0 §29): jogos que você quer, conferidos de tempos em tempos.

/desejo god of war ghost of sparta psp  → entra na lista.
O radar roda na manutenção do bot: no máximo 2 jogos por vez, cada um no máximo 1x por dia (sem martelar as fontes).
Avisa só o que é NOVO desde a última conferida: fonte que apareceu, versão PT-BR que apareceu, ou que o jogo já
está na sua biblioteca (aí sai da lista sozinho). Achar não baixa nada: o aviso diz como pedir.
"""
from __future__ import annotations

import time

from .arquivo_json import gravar, ler

INTERVALO = 86400
POR_RODADA = 2


def _path(paths):
    return paths.data / "desejos.json"


def lista(paths) -> list[dict]:
    return ler(_path(paths), [])


def adicionar(paths, texto: str, agora: float | None = None) -> str:
    texto = " ".join(texto.split())
    if len(texto) < 2:
        return "Uso: /desejo <nome do jogo> [plataforma]"
    ds = lista(paths)
    if any(d["texto"].lower() == texto.lower() for d in ds):
        return f"\"{texto}\" já está na lista de desejos."
    ds.append({"id": f"{int(agora or time.time())}{len(ds)}", "texto": texto, "criado": agora or time.time(),
               "conferido": 0, "vistos": [], "ptbr": False})
    gravar(_path(paths), ds)
    return f"Na lista de desejos: {texto}. Confiro 1x por dia e aviso quando aparecer fonte ou tradução."


def remover(paths, texto: str) -> str:
    ds = lista(paths)
    resto = [d for d in ds if texto.lower() not in d["texto"].lower()]
    gravar(_path(paths), resto)
    return f"Tirei {len(ds) - len(resto)} da lista." if len(resto) != len(ds) else "Não achei na lista."


def texto(paths) -> str:
    ds = lista(paths)
    if not ds:
        return "Lista de desejos vazia. /desejo <jogo> adiciona."
    return "Lista de desejos:\n" + "\n".join(
        f"• {d['texto']}" + (" — PT-BR encontrado" if d.get("ptbr") else "") +
        (f" — {len(d['vistos'])} fonte(s) já vista(s)" if d.get("vistos") else "") for d in ds) + \
        "\n/desejo tirar <nome> remove."


def radar(paths, pesquisar, agora: float | None = None) -> list[str]:
    """pesquisar(paths, texto) -> {"resultados": [...]} (dc.busca.pesquisar)."""
    agora = agora or time.time()
    ds = lista(paths)
    vez = sorted([d for d in ds if agora - d.get("conferido", 0) >= INTERVALO], key=lambda d: d.get("conferido", 0))
    msgs = []
    for d in vez[:POR_RODADA]:
        d["conferido"] = agora
        try:
            rs = pesquisar(paths, d["texto"]).get("resultados", [])
        except Exception:  # noqa: BLE001 - fonte fora do ar: tenta amanhã
            continue
        if any(r.get("fonte") == "biblioteca" for r in rs):
            msgs.append(f"Lista de desejos: \"{d['texto']}\" já está na sua biblioteca. Tirei da lista.")
            d["sair"] = True
            continue
        novos = [r for r in rs if r.get("rid") and r["rid"] not in d["vistos"]]
        if novos and d["vistos"] is not None:
            primeira = not d["vistos"]
            d["vistos"] = sorted(set(d["vistos"]) | {r["rid"] for r in rs if r.get("rid")})
            ptbr = [r for r in novos if r.get("ptbr")]
            if ptbr and not d.get("ptbr"):
                d["ptbr"] = True
                msgs.append(f"Lista de desejos: apareceu versão em PT-BR de \"{d['texto']}\": {ptbr[0]['titulo']}. "
                            f"Mande \"{d['texto']}\" para ver e baixar.")
            elif primeira:
                msgs.append(f"Lista de desejos: achei {len(novos)} fonte(s) para \"{d['texto']}\" "
                            f"(ex.: {novos[0]['titulo']}). Mande \"{d['texto']}\" para ver e baixar.")
            else:
                msgs.append(f"Lista de desejos: fonte nova para \"{d['texto']}\": {novos[0]['titulo']}.")
    gravar(_path(paths), [d for d in ds if not d.get("sair")])
    return msgs
