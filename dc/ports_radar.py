"""Radar de ports novos (2.0 §19): descobre projetos de recompilação/decompilação para PC que ainda não estão no
catálogo (config/ports-nativos.json).

Uma consulta por dia à busca do GitHub (respeita o limite de uso; cache em state/ports-radar.json). Só avisa projeto
NOVO, com pelo menos 300 estrelas e atualizado nos últimos 6 meses. O aviso diz claramente que NÃO foi verificado:
nada é instalado; para acompanhar de verdade ele precisa entrar no catálogo (com teste no Deck).
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from .arquivo_json import gravar, ler

TOPICOS = ("recompilation", "decompilation", "static-recompilation", "pc-port")  # a busca do GitHub não aceita OU entre tópicos
MIN_ESTRELAS = 300


import re

_JOGO = re.compile(r"decompilation of|recompilation of|recomp|native (pc )?port|pc port|port of|ported to", re.I)
_NAO_JOGO = re.compile(r"awesome|curated|decompiler\b|reverse engineer|\bAI\b|\btools?\b.*(for|to) |list of|research", re.I)


def parece_jogo(a: dict) -> bool:
    """Projeto de um JOGO (não ferramenta nem lista)."""
    texto = f"{a['repo']} {a['descricao']}"
    return bool(_JOGO.search(texto)) and not _NAO_JOGO.search(texto)


def _conhecidos(paths) -> set[str]:
    from . import ports_nativos
    return {p["repo"].lower() for p in ports_nativos.catalogo(paths)}


def buscar(abrir=None, agora: float | None = None) -> list[dict]:
    desde = (datetime.fromtimestamp(agora or time.time(), timezone.utc) - timedelta(days=183)).strftime("%Y-%m-%d")
    from .ports_nativos import USER_AGENT
    vistos, out = set(), []
    for t in TOPICOS:  # 4 consultas por dia: bem abaixo do limite da busca sem login
        url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(
            {"q": f"topic:{t} stars:>={MIN_ESTRELAS} pushed:>={desde}", "sort": "stars", "order": "desc", "per_page": 30})
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
        with (abrir or urllib.request.urlopen)(req, timeout=30) as r:
            itens = json.loads(r.read(4 * 1024 * 1024)).get("items", [])
        for i in itens:
            if i["full_name"] not in vistos:
                vistos.add(i["full_name"])
                out.append({"repo": i["full_name"], "nome": i.get("name"), "descricao": (i.get("description") or "")[:160],
                            "estrelas": i.get("stargazers_count", 0), "atualizado": (i.get("pushed_at") or "")[:10]})
    return sorted([a for a in out if parece_jogo(a)], key=lambda a: -a["estrelas"])


def rodar(paths, abrir=None, agora: float | None = None) -> list[str]:
    """Na manutenção do bot: no máximo 1 consulta por dia. Devolve avisos de projetos novos."""
    agora = agora or time.time()
    st = ler(paths.state / "ports-radar.json", {"conferido": 0, "vistos": []})
    if agora - st.get("conferido", 0) < 86400:
        return []
    st["conferido"] = agora
    try:
        achados = buscar(abrir, agora)
    except Exception:  # noqa: BLE001 - GitHub fora do ar ou limite: tenta amanhã
        gravar(paths.state / "ports-radar.json", st)
        return []
    primeira = not st.get("vistos")
    conhecidos = _conhecidos(paths) | {v.lower() for v in st.get("vistos", [])}
    novos = [a for a in achados if a["repo"].lower() not in conhecidos]
    st["vistos"] = sorted(set(st.get("vistos", [])) | {a["repo"] for a in achados})
    st["ultimos"] = achados[:30]
    gravar(paths.state / "ports-radar.json", st)
    if primeira:  # primeira rodada só aprende o que existe (não manda 30 avisos de uma vez)
        return []
    return [f"Radar de ports: projeto novo — {a['repo']} ({a['estrelas']} estrelas): {a['descricao']} "
            f"https://github.com/{a['repo']} — NÃO verificado; nada foi instalado." for a in novos[:3]]


def texto(paths) -> str:
    st = ler(paths.state / "ports-radar.json", {})
    conhecidos = _conhecidos(paths)
    fora = [a for a in st.get("ultimos", []) if a["repo"].lower() not in conhecidos]
    if not st.get("conferido"):
        return "O radar de ports ainda não rodou (roda 1x por dia)."
    if not fora:
        return "Radar de ports: nenhum projeto popular fora do catálogo agora."
    linhas = ["Projetos de port fora do catálogo (descobertos no GitHub, NÃO verificados):"]
    linhas += [f"• {a['repo']} — {a['estrelas']}★ — {a['descricao'][:90]}" for a in fora[:12]]
    return "\n".join(linhas)
