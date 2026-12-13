"""Edições de fontes com distribuição autorizada, importadas sem cadastro manual de cada jogo.

A fonte é uma lista fechada (FONTES) de repositórios públicos cujo projeto declara que todos os jogos foram
aprovados pelos autores para distribuição ali (retrobrews: "All games listed ... have been approved by it's owner
as allowed to be shared here"), com um .txt de licença/detalhes para cada jogo. Regras:
- só entra ROM que tem o .txt correspondente (a licença fica registrada no item);
- o conteúdo é baixado uma vez pelo commit fixado e o SHA-256 é calculado aqui (o tamanho tem de bater com o git);
- o item resultante passa pela mesma validação do catálogo incorporado (catalogo_downloads._validate) e o
  download/instalação continuam conferindo o SHA-256 antes de publicar.
Bots ou bibliotecas de terceiros NUNCA alimentam este catálogo: ele vem só das FONTES abaixo.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

from .arquivo_json import gravar, ler

API = "https://api.github.com/repos/"
RAW = "https://raw.githubusercontent.com/"
FONTES = (
    {"id": "retrobrews-gba", "repo": "retrobrews/gba-games", "exts": {".gba": "gba"}},
    {"id": "retrobrews-nes", "repo": "retrobrews/nes-games", "exts": {".nes": "nes"}},
    {"id": "retrobrews-snes", "repo": "retrobrews/snes-games", "exts": {".sfc": "snes", ".smc": "snes"}},
    {"id": "retrobrews-gbc", "repo": "retrobrews/gbc-games", "exts": {".gbc": "gbc", ".gb": "gb"}},
    {"id": "retrobrews-md", "repo": "retrobrews/md-games", "exts": {".md": "genesis", ".gen": "genesis", ".bin": "genesis"}},
    {"id": "retrobrews-sms", "repo": "retrobrews/sms-games", "exts": {".sms": "sms"}},
)
LICENCA = "Distribuição aprovada pelo autor no projeto retrobrews; detalhes e licença: "
MAX_ROM = 64 * 1024 * 1024
UA = {"User-Agent": "deck-commander-catalogo"}


def arquivo(paths) -> Path:
    return Path(paths.data) / "catalogo-autorizado.json"


def _get(url: str, timeout: int = 60, limite: int = MAX_ROM + 1) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        dados = r.read(limite)
    if len(dados) >= limite:
        raise ValueError("resposta maior que o limite")
    return dados


def _slug(t: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", t.lower())).strip("-")


def _chave(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", t.lower())


def _nomes_readme(texto: str) -> dict[str, str]:
    """README do repositório: '- <b>ANGUNA</b> by ...' -> {'anguna': 'Anguna'}."""
    out = {}
    for m in re.finditer(r"<b>([^<]{1,80})</b>", texto):
        nome = " ".join(w.capitalize() if w.isupper() else w for w in m.group(1).split())
        out.setdefault(_chave(nome), nome)
    return out


def _seguro(t: str) -> str:
    t = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", t)
    return re.sub(r"\s+", " ", t).strip().rstrip(". ") or "Jogo"


def importar(paths, fontes=FONTES, por_fonte: int | None = None, get=_get, agora: float | None = None) -> dict:
    """Atualiza o catálogo importado. `por_fonte` limita os downloads NOVOS por fonte nesta rodada (amostragem e
    rodadas leves); o que já foi conferido é reaproveitado pelo SHA do blob git (não baixa de novo)."""
    from . import catalogo_downloads as CD
    atual = ler(arquivo(paths), {})
    cache = {g.get("git_blob"): g for g in (atual.get("games") or []) if isinstance(g, dict) and g.get("git_blob")}
    jogos, rel = [], {"fontes": {}, "novos": 0, "reaproveitados": 0, "recusados": 0}
    for f in fontes:
        r = {"novos": 0, "reaproveitados": 0, "recusados": 0, "sem_licenca": 0}
        try:
            commit = json.loads(get(API + f["repo"] + "/commits/master", 30, 2_000_000))["sha"]
            arvore = json.loads(get(API + f["repo"] + f"/git/trees/{commit}?recursive=1", 60, 20_000_000))
            if not re.fullmatch(r"[0-9a-f]{40}", commit) or arvore.get("truncated"):
                raise ValueError("árvore incompleta")
            blobs = {x["path"]: x for x in arvore["tree"] if x.get("type") == "blob"}
            try:
                nomes = _nomes_readme(get(RAW + f"{f['repo']}/{commit}/README.md", 30, 2_000_000).decode("utf-8", "replace"))
            except (OSError, ValueError):
                nomes = {}
        except (OSError, ValueError, KeyError, TypeError) as e:
            r["erro"] = type(e).__name__
            # fonte fora do ar: mantém o que já tinha sido conferido dela
            jogos += [g for g in cache.values() if g.get("fonte_id") == f["id"]]
            rel["fontes"][f["id"]] = r
            continue
        novos = 0
        for p, b in sorted(blobs.items()):
            stem, ext = Path(p).stem, Path(p).suffix.lower()
            console = f["exts"].get(ext)
            if not console or "/" in p:
                continue
            txt = blobs.get(stem + ".txt")
            if not txt:
                r["sem_licenca"] += 1
                continue
            antigo = cache.get(b["sha"])
            if antigo and antigo.get("fonte_id") == f["id"]:
                jogos.append(antigo)
                r["reaproveitados"] += 1
                continue
            if por_fonte is not None and novos >= por_fonte:
                continue
            if not 0 < int(b.get("size") or 0) <= MAX_ROM:
                r["recusados"] += 1
                continue
            url = RAW + f"{f['repo']}/{commit}/{p}"
            try:
                dados = get(url, 120)
                novos += 1
                if len(dados) != b["size"]:
                    raise ValueError("tamanho diverge do git")
                titulo = _seguro(nomes.get(_chave(stem)) or stem.replace("_", " ").strip())
                item = CD._validate({
                    "id": ("rb-" + console + "-" + _slug(stem))[:100], "titulo": titulo, "console": console,
                    "filename": _seguro(titulo) + ext, "url": url, "sha256": hashlib.sha256(dados).hexdigest(),
                    "size": len(dados), "license": LICENCA + RAW + f"{f['repo']}/{commit}/{stem}.txt",
                    "source_url": RAW + f"{f['repo']}/{commit}/{stem}.txt",
                    "aliases": sorted({stem, stem.replace("_", " ")} - {titulo}),
                })
                item.update(fonte_id=f["id"], fonte=f"{f['repo']}@{commit}", git_blob=b["sha"])
                jogos.append(item)
                r["novos"] += 1
            except (OSError, ValueError, KeyError, TypeError):
                r["recusados"] += 1
        rel["fontes"][f["id"]] = r
    vistos, unicos = set(), []
    for g in jogos:  # IDs únicos: o primeiro vence (mesmo jogo em .gb e .gbc etc.)
        if g["id"] not in vistos:
            vistos.add(g["id"])
            unicos.append(g)
    for k in ("novos", "reaproveitados", "recusados"):
        rel[k] = sum(v.get(k, 0) for v in rel["fontes"].values())
    gravar(arquivo(paths), {"version": 1, "atualizado": agora or time.time(), "games": unicos})
    rel["total"] = len(unicos)
    return rel


def carregar(paths) -> list[dict]:
    """Itens importados, revalidados um a um (arquivo alterado à mão não passa)."""
    from . import catalogo_downloads as CD
    d = ler(arquivo(paths), {})
    if not isinstance(d, dict) or d.get("version") != 1 or not isinstance(d.get("games"), list):
        return []
    fontes = {f["id"]: f for f in FONTES}
    out = []
    for g in d["games"]:
        try:
            f = fontes.get(g.get("fonte_id"))
            if not f or not str(g.get("url", "")).startswith(RAW + f["repo"] + "/") \
                    or not str(g.get("source_url", "")).startswith(RAW + f["repo"] + "/"):
                continue
            item = CD._validate({k: v for k, v in g.items() if k not in ("fonte_id", "fonte", "git_blob")})
            if item["console"] not in f["exts"].values():
                continue
            out.append(item | {"fonte_id": g["fonte_id"], "fonte": g.get("fonte")})
        except (ValueError, KeyError, TypeError):
            continue
    return out


def importar_se_preciso(paths, horas: float = 24, por_fonte: int = 40) -> dict | None:
    """Manutenção: no máximo uma rodada por dia, leve (até `por_fonte` downloads novos por fonte)."""
    d = ler(arquivo(paths), {})
    if isinstance(d, dict) and time.time() - float(d.get("atualizado") or 0) < horas * 3600:
        return None
    return importar(paths, por_fonte=por_fonte)


if __name__ == "__main__":
    import sys

    from .paths import get_paths
    n = int(sys.argv[1]) if len(sys.argv) > 1 else None
    print(json.dumps(importar(get_paths().ensure(), por_fonte=n), ensure_ascii=False, indent=1))
