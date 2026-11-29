"""Vitrine de jogos — "a minha Netflix de jogos" (pedido do dono, 29/11/2026).

Navegar por tudo o que dá para ter no Deck SEM encher a biblioteca do Steam: o jogo só vira atalho quando você aperta
Baixar. Prateleiras:

  - Nos seus aparelhos: o que está no RG505 ou no PC e não no Deck (vem pela cópia do agente / transferência do PC);
  - Lista de desejos;
  - Mais bem avaliados de um console ou gênero (dc/descobrir.py, Wikidata).

Detalhes de um jogo: capa (SteamGridDB, a mesma chave das capas da biblioteca), "sobre" (resumo da Wikipédia em
português; sem página em português, a inglesa) e onde ele está. Baixar:
  - RG505 -> pedido de cópia (dc/trazer_rg505.py);  PC -> transferência do PC (dc/receber.py);
  - os outros -> "Onde baixar": a mesma busca do bot (dc/busca.py), nas fontes que VOCÊ configurou; você escolhe a
    fonte e o download segue o caminho de sempre (confere espaço, avisa no Telegram, entra na biblioteca ao terminar).
Capa e resumo ficam guardados (state/vitrine-cache) por 30 dias; nada é baixado só por abrir a prateleira.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "DeckCommander/0.11 (+https://github.com/guilherme-lacerda-tech/deck-commander)"
CACHE_S = 30 * 86400
# consoles que aparecem no seletor de "mais bem avaliados" (os que o Deck abre)
CONSOLES_TOP = ["ps2", "psp", "psx", "ps3", "gc", "wii", "wiiu", "switch", "switch2", "nes", "snes", "n64", "gb", "gbc",
                "gba", "nds", "n3ds", "genesis", "sms", "saturn", "dc", "xbox", "x360", "pc"]  # todas com código no Wikidata


def _norm(t: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().casefold()
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


_LIXO = re.compile(r"\b(EUR|USA|JPN|JAP|PAL|NTSC|NDS|GBA|PSP|ROM|MULTI\d*|DDumpers|Trashman|Psyfer|XenoPhobia|M\d)\b", re.I)


def nome_bonito(titulo: str) -> str:
    """Nome de arquivo -> nome do jogo: "5535_-_Inazuma_Eleven_EUR_NDS-DDumpers" -> "Inazuma Eleven";
    "Legend of Zelda, The - A Link to the Past (USA)" -> "The Legend of Zelda - A Link to the Past"."""
    t = re.sub(r"\.(sms|gb|gbc|gba|nes|sfc|smc|md|bin|zip|7z|iso|nds|3ds)$", "", (titulo or "").strip(), flags=re.I)
    t = re.sub(r"[-_ ]v?\d+(\.\d+)+[a-z]?$", "", t, flags=re.I).replace("_", " ")  # "astro_hunter-0.2" -> "astro hunter"
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)
    t = re.sub(r"^\s*\d{3,5}\s*-\s*", "", t)
    t = _LIXO.sub(" ", t)
    t = re.sub(r"\s*-\s*$|\s-(?=\s*$)", "", re.sub(r"\s{2,}", " ", t)).strip(" -")
    m = re.match(r"^(.+?), (The|A|An|O|A)\b(.*)$", t)
    if m:
        t = f"{m.group(2)} {m.group(1)}{m.group(3)}"
    return re.sub(r"\s{2,}", " ", t).strip(" -") or titulo


def _do_deck(paths) -> set[str]:
    from . import universal as U
    return {_norm(x["titulo"]) for x in U.biblioteca(paths) if "deck" in x["aparelhos"]}


def _ref(*partes: str) -> str:
    return ":".join(partes)


# ------------------------------------------------------------------------------------------------- prateleiras
def aparelhos(paths) -> list[dict]:
    from . import receber, trazer_rg505
    out = []
    for x in trazer_rg505.so_no_rg505(paths):
        info = {"pendente": "Vindo do RG505…", "copiando": "Vindo do RG505…"}.get(x["pedido"] or "", "No RG505")
        out.append({"ref": _ref("rg505", x["titulo"]), "titulo": nome_bonito(x["titulo"]), "console": x["console"], "info": info,
                    "pode": x["abre"]})
    deck = _do_deck(paths)
    for j in receber.ler_jogos_pc().get("jogos") or []:
        if _norm(j.get("titulo", "")) not in deck:
            out.append({"ref": _ref("pc", j["id"]), "titulo": j.get("titulo", j["id"]), "console": j.get("console"),
                        "info": f"No PC · {receber.gb(j.get('tamanho', 0))}", "pode": True})
    return out


def desejos(paths) -> list[dict]:
    from . import desejos as D
    return [{"ref": _ref("busca", d["texto"]), "titulo": d["texto"], "console": None, "info": "Na lista de desejos",
             "pode": True} for d in D.lista(paths)]


def melhores(paths, console: str | None = None, genero: str | None = None, abrir=None) -> list[dict]:
    from . import descobrir
    g = descobrir.GENEROS.get(_norm(genero)) if genero else None
    jogos = descobrir.melhores(paths, console, g, limite=40, abrir=abrir)
    deck = _do_deck(paths)
    out = []
    for j in jogos:
        tem = _norm(j["nome"]) in deck
        nota = f"Nota {j['nota']}" if j.get("nota") else "Entre os mais conhecidos"
        out.append({"ref": _ref("busca", j["nome"] + (f" {console}" if console else "")), "titulo": j["nome"],
                    "console": console, "info": ("Você tem · " if tem else "") + nota + (f" · {j['ano']}" if j.get("ano") else ""),
                    "pode": not tem, "tem": tem})
    return out


# ------------------------------------------------------------------------------------------------- detalhes
def _cache(paths, chave: str) -> Path:
    p = paths.state / "vitrine-cache"
    p.mkdir(parents=True, exist_ok=True)
    return p / (hashlib.sha1(chave.encode()).hexdigest()[:20] + ".json")


def _get(url: str, abrir=None, timeout: int = 15) -> bytes:
    if abrir:
        return abrir(url)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
        return r.read()


def _eh_jogo(resumo: dict) -> bool:
    d = (resumo.get("description") or "").casefold()
    if any(w in d for w in ("série", "serie", "series", "franquia", "franchise", "personagem", "character")):
        return False  # página da série/personagem não é o resumo do jogo
    return any(w in d for w in ("jogo", "videojogo", "video game", "videogame"))


def sobre(titulo: str, abrir=None, avisar_rede: bool = False) -> dict | None:
    """{"texto", "fonte", "url"} da Wikipédia (pt, senão en). Só aceita página descrita como jogo."""
    termo = nome_bonito(titulo)
    rede_caiu = False
    for lang, extra in (("pt", " jogo eletrônico"), ("en", " video game")):
        try:
            busca = json.loads(_get(f"https://{lang}.wikipedia.org/w/rest.php/v1/search/page?"
                                    + urllib.parse.urlencode({"q": termo + extra, "limit": 3}), abrir))
            import difflib
            pags = sorted(busca.get("pages", []), key=lambda pg: -difflib.SequenceMatcher(
                None, _norm(pg.get("title") or pg["key"].replace("_", " ")), _norm(termo)).ratio())
            for pg in pags:
                nome = _norm(pg.get("title") or pg["key"].replace("_", " "))
                if difflib.SequenceMatcher(None, nome, _norm(termo)).ratio() < 0.8 and _norm(termo) not in nome:
                    continue  # página de outro jogo da série (ex.: o de 1992 no lugar de The New Nightmare)
                r = json.loads(_get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/"
                                    + urllib.parse.quote(pg["key"], safe=""), abrir))
                if _eh_jogo(r) and r.get("extract"):
                    texto = r["extract"]
                    return {"texto": texto[:900] + ("…" if len(texto) > 900 else ""),
                            "fonte": "Wikipédia" if lang == "pt" else "Wikipédia (inglês)",
                            "url": (r.get("content_urls") or {}).get("desktop", {}).get("page"),
                            "qid": r.get("wikibase_item")}
        except OSError:
            rede_caiu = True
            continue
        except (ValueError, KeyError):
            continue
    if avisar_rede and rede_caiu:
        raise OSError("sem resposta da Wikipédia")  # quem coleta não confunde "sem internet" com "não existe"
    return None


def capa(paths, titulo: str, fetch=None) -> str | None:
    """Capa vertical do SteamGridDB como data URI (o painel mostra sem acessar a internet)."""
    from . import artwork
    if fetch is None:
        key = artwork.read_key(paths.secrets)
        if not key:
            return None
        fetch = artwork.make_fetch(key)
    try:
        termo = artwork.search_term(nome_bonito(titulo))
        achados = artwork._api(fetch, "search/autocomplete/" + urllib.parse.quote(termo))
        if not achados:
            return None
        jogo = artwork.best_match(achados, termo)
        grids = artwork._api(fetch, f"grids/game/{jogo['id']}", {"dimensions": "600x900"})
        if not grids:
            return None
        url = grids[0].get("thumb") or grids[0]["url"]
        dados = fetch(url, {})
    except (OSError, ValueError, RuntimeError, KeyError):
        return None
    tipo = "image/png" if url.lower().endswith(".png") else "image/webp" if url.lower().endswith(".webp") else "image/jpeg"
    return f"data:{tipo};base64," + base64.b64encode(dados).decode()


def detalhes(paths, ref: str, titulo: str, console: str | None = None, abrir=None, fetch=None,
             agora: float | None = None, com_capa: bool = True, rede: bool = True) -> dict:
    agora = agora or time.time()
    arq = _cache(paths, f"{titulo}|{console}|{int(com_capa)}")
    try:
        c = json.loads(arq.read_text("utf-8"))
        if agora - c["em"] < CACHE_S:
            info = c["info"]
        else:
            raise ValueError
    except (OSError, ValueError, KeyError):
        if not rede:  # página rápida: o que não está guardado vem no segundo pedido
            info = {"sobre": None, "capa": None}
        else:
            info = {"sobre": sobre(titulo, abrir), "capa": capa(paths, titulo, fetch) if com_capa else None}
            em = agora if (info["sobre"] or info["capa"]) else agora - CACHE_S + 86400  # nada achado: tenta amanhã
            arq.write_text(json.dumps({"em": em, "info": info}, ensure_ascii=False), "utf-8")
    from . import universal as U
    alvo = _norm(nome_bonito(titulo))
    onde = [x for x in U.biblioteca(paths) if _norm(nome_bonito(x["titulo"])) == alvo]
    aparelhos_ = sorted({a for x in onde for a in x["aparelhos"]})
    tipo = ref.split(":", 1)[0]
    acao = {"rg505": "Trazer do RG505", "pc": "Trazer do PC"}.get(tipo, "Onde baixar")
    return {"ok": True, "titulo": titulo, "console": U.CONSOLES.get(console or "", console or ""),
            "sobre": info.get("sobre"), "capa": info.get("capa"),
            "onde": [U.NOMES_DISPOSITIVO.get(a, a) for a in aparelhos_], "tem": "deck" in aparelhos_, "acao": acao}


# ------------------------------------------------------------------------------------------------- baixar
def baixar(paths, ref: str) -> str:
    """Só para RG505 e PC. Os demais vão pela busca ("Onde baixar"), onde você escolhe a fonte."""
    tipo, _, alvo = ref.partition(":")
    if tipo == "rg505":
        from . import trazer_rg505
        msg, cands = trazer_rg505.pedir(paths, alvo)
        if cands:  # título exato não é único: pega o do mesmo nome
            exato = [c for c in cands if c["titulo"] == alvo]
            if len(exato) != 1:
                return "Há mais de um jogo com esse nome no RG505; peça pelo Telegram: /trazer_rg505"
        return msg
    if tipo == "pc":
        from . import receber
        from types import SimpleNamespace
        return receber.comando_trazer(SimpleNamespace(paths=paths, next_buttons=None), [alvo, "enviar"])
    raise ValueError("esse jogo vem por \"Onde baixar\"")


def termo_busca(ref: str) -> str:
    tipo, _, alvo = ref.partition(":")
    if tipo != "busca":
        raise ValueError("esse jogo não usa a busca")
    return alvo
