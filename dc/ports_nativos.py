"""Ports nativos (recompilações e reimplementações de PC) — acompanhar para decidir se algum compensa
(pedido do dono, 28/11/2026: "crie a plataforma ports onde eu quero ver e ir acompanhando os ports").

    ports            -> lista: situação, última versão e data, se tem Linux, se você tem o jogo, se está no Deck
    /port <id>       -> detalhes, o que exige, observações, link
    aviso automático -> versão nova de um port acompanhado (1 consulta por port por dia; o GitHub limita a 60/hora)

Catálogo: config/ports-nativos.json (+ ~/.config/deck-commander/ports-nativos.json do dono, se existir).
Nada é baixado nem instalado aqui: só leitura de releases públicas do GitHub.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

CATALOGO = Path(__file__).resolve().parents[1] / "config/ports-nativos.json"
USER_AGENT = "DeckCommander/0.11 (+https://github.com/guilherme-lacerda-tech/deck-commander)"
CACHE_HORAS = 24
SITUACAO = {"serve": "✅ serve", "parcial": "⚠️ parcial", "sem": "❌ sem port jogável", "ferramenta": "🧰 ferramenta"}


def catalogo(paths) -> list[dict]:
    ports = {}
    for arq in (CATALOGO, paths.config / "ports-nativos.json"):
        try:
            for p in json.loads(arq.read_text("utf-8")).get("ports", []):
                if re.fullmatch(r"[a-z0-9-]{1,40}", str(p.get("id", ""))) and \
                        re.fullmatch(r"[\w.-]+/[\w.-]+", str(p.get("repo", ""))):
                    ports[p["id"]] = p
        except (OSError, ValueError):
            continue
    return list(ports.values())


def _cache(paths) -> Path:
    return paths.state / "ports-releases.json"


def releases(paths, ports: list[dict], abrir=None, agora: float | None = None) -> dict[str, dict]:
    """{id: {"versao", "data", "linux", "url", "erro"}}. Consulta só o que venceu (24 h); limite do GitHub (403)
    mantém o que já se sabia e marca "não consultado agora" — nunca some a informação anterior."""
    agora = time.time() if agora is None else agora
    try:
        cache = json.loads(_cache(paths).read_text("utf-8"))
    except (OSError, ValueError):
        cache = {}
    limitado = False
    for p in ports:
        c = cache.get(p["id"], {})
        if c.get("repo") == p["repo"] and agora - c.get("at", 0) < CACHE_HORAS * 3600:
            continue
        if limitado:
            continue
        url = f"https://api.github.com/repos/{p['repo']}/releases?per_page=1"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
        try:
            with (abrir or urllib.request.urlopen)(req, timeout=20) as r:
                lista = json.loads(r.read(2 * 1024 * 1024))
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                limitado = True  # limite do GitHub: tenta o resto amanhã
                cache.setdefault(p["id"], {}).update(erro="não consultado agora (limite do GitHub)")
                continue
            cache[p["id"]] = {**c, "repo": p["repo"], "at": agora, "erro": f"GitHub respondeu {e.code}"}
            continue
        except (OSError, ValueError):
            cache.setdefault(p["id"], {}).update(erro="sem conexão com o GitHub agora")
            continue
        rel = lista[0] if isinstance(lista, list) and lista else {}
        nomes = " ".join(a.get("name", "") for a in rel.get("assets", [])).lower()
        cache[p["id"]] = {"repo": p["repo"], "at": agora, "versao": rel.get("tag_name"),
                          "data": (rel.get("published_at") or "")[:10] or None, "url": rel.get("html_url"),
                          "linux": any(k in nomes for k in ("linux", "appimage", "flatpak", "steamos")),
                          "previa": bool(rel.get("prerelease")), "erro": None if rel else "sem versão publicada"}
    _cache(paths).parent.mkdir(parents=True, exist_ok=True)
    _cache(paths).write_text(json.dumps(cache, ensure_ascii=False, indent=1), "utf-8")
    return cache


def _norm(t: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (t or "").casefold()))


def na_biblioteca(port: dict, mapa: dict) -> bool:
    titulos = [_norm(e.get("title", "")) for e in mapa.values()]
    return any(_norm(k) in t for k in port.get("biblioteca", []) for t in titulos if _norm(k))


def no_deck(port: dict, home: Path) -> bool:
    return any((home / c).exists() for c in port.get("no_deck", []))


def novidades(paths, cache: dict) -> list[str]:
    """Versões novas desde o último aviso (a primeira vez só registra, sem avisar tudo de uma vez)."""
    arq = paths.state / "ports-avisados.json"
    try:
        vistos = json.loads(arq.read_text("utf-8"))
        primeira = False
    except (OSError, ValueError):
        vistos, primeira = {}, True
    avisos = []
    nomes = {p["id"]: p["jogo"] for p in catalogo(paths)}
    for pid, c in cache.items():
        v = c.get("versao")
        if v and vistos.get(pid) != v:
            if not primeira and pid in nomes:
                avisos.append(f"🆕 Port nativo: {nomes[pid]} — versão {v} ({c.get('data') or 'sem data'})."
                              f" Detalhes: /port {pid}")
            vistos[pid] = v
    arq.write_text(json.dumps(vistos, ensure_ascii=False), "utf-8")
    return avisos
