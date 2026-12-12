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
    for lang, extra in (("pt", " jogo eletrônico"), ("en", " video game"), ("en", "")):
        try:
            busca = json.loads(_get(f"https://{lang}.wikipedia.org/w/rest.php/v1/search/page?"
                                    + urllib.parse.urlencode({"q": termo + extra, "limit": 5}), abrir))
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


# Wikidata P400 (plataforma) -> console do Commander, pelo nome em inglês (sem depender de QIDs decorados)
PLATAFORMAS = {"playstation 2": "ps2", "playstation": "psx", "playstation portable": "psp", "playstation 3": "ps3",
               "game boy advance": "gba", "game boy": "gb", "game boy color": "gbc", "nintendo entertainment system": "nes",
               "family computer": "nes", "super nintendo entertainment system": "snes", "super famicom": "snes",
               "nintendo 64": "n64", "nintendo ds": "nds", "nintendo 3ds": "3ds", "nintendo gamecube": "gc", "wii": "wii",
               "wii u": "wiiu", "nintendo switch": "switch", "nintendo switch 2": "switch2", "sega genesis": "genesis",
               "mega drive": "genesis", "master system": "mastersystem", "sega saturn": "saturn", "dreamcast": "dreamcast",
               "xbox": "xbox", "xbox 360": "x360", "microsoft windows": "pc", "playstation 4": "ps4", "playstation vita": "vita"}
ERA = ["nes", "mastersystem", "genesis", "gb", "snes", "saturn", "psx", "n64", "gbc", "dreamcast", "ps2", "gba", "gc",
       "xbox", "nds", "psp", "x360", "wii", "ps3", "3ds", "vita", "wiiu", "ps4", "switch", "switch2", "pc"]
_DESC_JOGO = re.compile(r"\b(video ?game|videogame|game|jogo|videojogo)\b", re.I)
_SEM_PAREN = re.compile(r"\s*\([^)]*(video ?game|jogo)[^)]*\)$", re.I)
_ROMANOS = {"2": "ii", "3": "iii", "4": "iv", "5": "v", "6": "vi", "7": "vii", "8": "viii", "9": "ix", "10": "x"}


def _comparavel(t: str) -> str:
    """"Soul Calibur 2" == "Soulcalibur II": sem espaços/pontuação e com números romanos."""
    return "".join(_ROMANOS.get(w, w) for w in re.findall(r"[a-z0-9]+", _norm(t)))


_DESC_NAO = re.compile(r"\b(series|série|franchise|franquia|character|personagem|film|filme|novel|board game|card game|"
                       r"jogo de tabuleiro|soundtrack|album|company|empresa|developer|desenvolvedora)\b", re.I)


ABREVIACOES = {"gta": "grand theft auto", "gow": "god of war", "re": "resident evil", "nfs": "need for speed",
               "ff": "final fantasy", "mgs": "metal gear solid", "dbz": "dragon ball z", "kh": "kingdom hearts",
               "sotc": "shadow of the colossus", "rdr": "red dead redemption", "cod": "call of duty", "mk": "mortal kombat",
               "pes": "pro evolution soccer", "gt": "gran turismo", "tlou": "the last of us", "dmc": "devil may cry",
               "botw": "breath of the wild", "totk": "tears of the kingdom", "oot": "ocarina of time", "mm": "majoras mask",
               "smb": "super mario bros", "mk8": "mario kart 8", "ssb": "super smash bros", "sf": "street fighter",
               "kof": "the king of fighters", "ac": "assassins creed", "bf": "battlefield", "tw": "tony hawk"}


def expandir(termo: str) -> str:
    """"gta san andreas" -> "grand theft auto san andreas" (só palavras inteiras; o resto fica igual)."""
    return " ".join(ABREVIACOES.get(p.casefold(), p) for p in (termo or "").split())


def _sugestao_wiki(lang: str, termo: str, abrir=None) -> str | None:
    """Correção de digitação ("devi king" -> "Devil Kings"): busca aproximada da Wikipédia (opensearch fuzzy e
    termo~), e só aceita título bem parecido com o que foi digitado. Nunca inventa um nome."""
    import difflib
    cands = json.loads(_get(f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "opensearch", "search": termo, "limit": 10, "profile": "fuzzy", "format": "json"}), abrir))[1]
    b = json.loads(_get(f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "list": "search", "srsearch": " ".join(w + "~" for w in termo.split()) + " video game",
         "srlimit": 10, "format": "json"}), abrir))
    cands += [x["title"] for x in (b.get("query") or {}).get("search", [])]
    alvo = _comparavel(_norm(termo))
    nota = lambda t: difflib.SequenceMatcher(None, _comparavel(_norm(_SEM_PAREN.sub("", t))), alvo).ratio()
    bons = sorted({c for c in cands if nota(c) >= 0.8 and _norm(c) != _norm(termo)}, key=nota, reverse=True)
    return bons[0] if bons else None


def identificar(paths, termo: str, abrir=None, agora: float | None = None, so_cache: bool = False, _corrigido: bool = False) -> dict | None:
    """Que jogo é esse nome? {"titulo", "qid", "consoles", "ano", "texto", "fonte", "url", "capa_url"}.
    Falha real 12/12: "devil king" (Devil Kings, PS2 2005) virava página sem plataforma = "não roda", botões apagados.
    A busca com o sufixo " video game" escondia o jogo; agora busca o nome puro e filtra pela descrição da página.
    Só aceita página descrita como jogo e com nome parecido: desconhecido continua desconhecido (None)."""
    import difflib
    agora = agora or time.time()
    termo = expandir(termo)
    alvo = _norm(nome_bonito(termo))
    if len(alvo) < 2:
        return None
    arq = _cache(paths, "id2|" + alvo)
    try:
        c = json.loads(arq.read_text("utf-8"))
        if agora - c["em"] < (CACHE_S if c["r"] else 86400):
            return c["r"]
    except (OSError, ValueError, KeyError):
        pass
    if so_cache:
        return None
    achado, caiu = None, False
    for lang in ("en", "pt"):
        try:
            cands = []
            for q in (nome_bonito(termo), nome_bonito(termo) + (" video game" if lang == "en" else " jogo")):
                b = json.loads(_get(f"https://{lang}.wikipedia.org/w/rest.php/v1/search/page?"
                                    + urllib.parse.urlencode({"q": q, "limit": 8}), abrir))
                for pg in b.get("pages", []):
                    desc = pg.get("description") or ""
                    if not _DESC_JOGO.search(desc) or _DESC_NAO.search(desc):
                        continue
                    nome = _norm(_SEM_PAREN.sub("", pg.get("title") or ""))
                    a, n = _comparavel(alvo), _comparavel(nome)
                    nota = 1.0 if a == n else difflib.SequenceMatcher(None, n, a).ratio()
                    if nota < 0.9 and len(a) >= 8 and a in n:
                        nota = 0.86  # "zelda ocarina of time" dentro de "The Legend of Zelda: Ocarina of Time"
                    if nota >= 0.9:
                        ano = re.search(r"\b(19[7-9]\d|20[0-4]\d)\b", desc + " " + (pg.get("title") or ""))
                        # empate: o original antes do remake (RE4 2005 x 2023), que é o que se emula
                        cands.append((round(nota, 2), -int(ano.group(1)) if ano else -9999, pg["key"]))
            if not cands:
                continue
            key = max(cands)[2]
            r = json.loads(_get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(key, safe=""), abrir))
            achado = {"titulo": _SEM_PAREN.sub("", r.get("title") or key.replace("_", " ")),
                      "qid": r.get("wikibase_item"), "texto": (r.get("extract") or "")[:900], "consoles": [], "ano": None,
                      "fonte": "Wikipédia" if lang == "pt" else "Wikipédia (inglês)",
                      "url": (r.get("content_urls") or {}).get("desktop", {}).get("page"),
                      "capa_url": (r.get("originalimage") or r.get("thumbnail") or {}).get("source")}
            break
        except OSError:
            caiu = True
        except (ValueError, KeyError):
            continue
    if achado and achado["qid"]:
        try:
            ent = json.loads(_get("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
                {"action": "wbgetentities", "ids": achado["qid"], "props": "claims", "format": "json"}), abrir))
            cl = ent["entities"][achado["qid"]]["claims"]
            plats = [c["mainsnak"]["datavalue"]["value"]["id"] for c in cl.get("P400", []) if c["mainsnak"].get("datavalue")][:20]
            anos = [c["mainsnak"]["datavalue"]["value"]["time"][1:5] for c in cl.get("P577", []) if c["mainsnak"].get("datavalue")]
            achado["ano"] = min(anos) if anos else None
            if plats:
                lb = json.loads(_get("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
                    {"action": "wbgetentities", "ids": "|".join(plats), "props": "labels", "languages": "en|mul", "format": "json"}), abrir))
                for q in plats:
                    lbs = lb["entities"].get(q, {}).get("labels") or {}
                    nome = (lbs.get("en") or lbs.get("mul") or {}).get("value", "").casefold()
                    cod = PLATAFORMAS.get(nome)
                    if cod and cod not in achado["consoles"]:
                        achado["consoles"].append(cod)
        except (OSError, ValueError, KeyError):
            caiu = True
    if achado:  # plataforma original primeiro (Devil Kings: PS2 antes do relançamento no PS3)
        achado["consoles"].sort(key=lambda c: ERA.index(c) if c in ERA else len(ERA))
    if achado is None and caiu:
        return None  # sem internet: não grava "não existe"
    if achado is None and not _corrigido:  # erro de digitação: tenta a sugestão do buscador uma vez
        try:
            sug = _sugestao_wiki("en", nome_bonito(termo), abrir)
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            return None
        if sug:
            achado = identificar(paths, sug, abrir, agora, _corrigido=True)
            if achado:
                achado = {**achado, "corrigido_de": termo}
    arq.write_text(json.dumps({"em": agora, "r": achado}, ensure_ascii=False), "utf-8")
    return achado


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
