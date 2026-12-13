"""Commander Universal (2.0 §6, §7, §23, §24): dispositivos, biblioteca única e estados de cada jogo.

- Cada aparelho manda um "batimento" (JSON) para data/dispositivos/<id>.json: o Deck gera o próprio; o RG505 é
  lido pelo agente no PC (tools/pc/rg505_agente.py), que é quem fala com ele por ADB, e enviado ao Deck por SSH.
  Sem batimento há 15 min = offline; o último estado conhecido continua visível com a hora da última comunicação.
- A biblioteca junta os jogos de todos os aparelhos pela chave de dedup.match_key (título normalizado + console),
  então o mesmo jogo em dois aparelhos é UMA linha com os dois aparelhos. Edições diferentes (ex.: tradução)
  continuam separadas porque a chave as distingue.
- Estado de cada jogo (quero jogar, em andamento, ...) é só o que o dono marcar: nada vira "abandonado" sozinho.
  "Em andamento" automático só quando o jogo foi aberto nos últimos 30 dias e não tem estado marcado.
"""
from __future__ import annotations

import json
import random
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from . import dedup
from .arquivo_json import gravar, ler

ESTADOS = {"quero": "Quero jogar", "jogando": "Em andamento", "pausado": "Pausado", "abandonado": "Abandonado",
           "zerado": "Concluído", "favorito": "Favorito", "arquivado": "Arquivado"}
SINONIMOS = {"zerei": "zerado", "concluido": "zerado", "terminado": "zerado", "terminei": "zerado",
             "andamento": "jogando", "jogo": "jogando", "quero jogar": "quero", "desejo": "quero",
             "abandonei": "abandonado", "larguei": "abandonado", "pausei": "pausado", "fav": "favorito",
             "arquivar": "arquivado"}
FORA_DO_RADAR = {"zerado", "abandonado", "arquivado"}
ONLINE_S = 15 * 60
NOMES_DISPOSITIVO = {"deck": "Steam Deck", "rg505": "Anbernic RG505", "pc": "PC"}
CONSOLES = {"ps2": "PS2", "psx": "PS1", "psp": "PSP", "ps3": "PS3", "switch": "Switch", "switch2": "Switch 2",
            "gba": "GBA", "gb": "Game Boy", "gbc": "Game Boy Color", "nes": "NES", "snes": "SNES", "n64": "N64",
            "nds": "DS", "3ds": "3DS", "gc": "GameCube", "wii": "Wii", "wiiu": "Wii U", "genesis": "Mega Drive",
            "mastersystem": "Master System", "saturn": "Saturn", "dreamcast": "Dreamcast", "x360": "Xbox 360", "xbox": "Xbox", "pc": "PC"}
# mesmo console com nomes diferentes em cada aparelho (Deck usa sms/n3ds; RG505 usa mastersystem/3ds).
# Falha real 29/11/2026: o Sonic copiado do RG505 aparecia duas vezes na biblioteca.
ALIAS_CONSOLE = {"sms": "mastersystem", "n3ds": "3ds"}
_POR_NOME = {v.casefold(): k for k, v in CONSOLES.items()} | {"master system": "mastersystem", "mega drive": "genesis",
                                                             "playstation 2": "ps2", "playstation": "psx"}


def codigo_console(c: str | None) -> str | None:
    """Código canônico: o app do celular manda o nome ("GBA", "Master System") e duplicava jogos (12/12)."""
    if not c:
        return c
    c = ALIAS_CONSOLE.get(c, c)
    return c if c in CONSOLES else _POR_NOME.get(c.casefold(), ALIAS_CONSOLE.get(c.casefold(), c.casefold() if c.casefold() in CONSOLES else c))


IMPOSSIVEL_RG505 = {"switch", "switch2", "xbox", "x360", "ps3", "wiiu", "pc"}
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")


def _pasta(paths) -> Path:
    return paths.data / "dispositivos"


def _sem_acento(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").lower()) if unicodedata.category(c) != "Mn")


# ---------------- dispositivos -----------------------------------------------------------------------------------

def gravar_batimento(paths, b: dict, agora: float | None = None) -> dict:
    """Valida e grava o batimento de um aparelho. Recusa id estranho (vira nome de arquivo)."""
    did = str(b.get("id", ""))
    if not _ID.match(did):
        raise ValueError(f"id de dispositivo inválido: {did!r}")
    b = dict(b, id=did, visto=float(b.get("visto") or agora or time.time()))
    b["jogos"] = [j for j in b.get("jogos", []) if isinstance(j, dict) and j.get("titulo")][:20000]
    _pasta(paths).mkdir(parents=True, exist_ok=True)
    gravar(_pasta(paths) / f"{did}.json", b)
    return b


def batimento_deck(paths, raizes: list[Path] | None = None, agora: float | None = None) -> dict:
    """O próprio Deck: jogos do mapa (sem os escondidos), espaço e bateria."""
    lm = ler(paths.data / "launch-map.json", {})
    jogos = [{"titulo": e.get("title", g), "console": e.get("console"), "caminho": e.get("rom", ""), "game_id": g}
             for g, e in lm.items() if not e.get("removed")]
    arm = []
    for nome, r in (raizes if raizes is not None else _raizes_deck()):
        try:
            u = shutil.disk_usage(r)
            arm.append({"onde": nome, "livre_gb": round(u.free / 1e9), "total_gb": round(u.total / 1e9)})
        except OSError:
            continue
    bat = None
    for cap in Path("/sys/class/power_supply").glob("BAT*/capacity"):
        try:
            bat = int(cap.read_text().strip())
        except (OSError, ValueError):
            pass
    try:
        versao = (Path(__file__).resolve().parents[1] / "VERSION").read_text().strip()
    except OSError:
        versao = "?"
    return {"id": "deck", "nome": "Steam Deck", "so": "SteamOS", "tipo": "portátil",
            "plataformas": sorted({j["console"] for j in jogos if j.get("console")}),
            "armazenamento": arm, "bateria": bat,
            "versao_agente": versao, "jogos": jogos, "visto": agora or time.time()}


def _raizes_deck() -> list[tuple[str, Path]]:
    out = [("Interno", Path.home())]
    out += [(f"SD ({p.name})", p) for p in sorted(Path("/run/media/deck").glob("*")) if p.is_dir()]
    return out


def dispositivos(paths, agora: float | None = None) -> list[dict]:
    agora = agora or time.time()
    out = []
    for f in sorted(_pasta(paths).glob("*.json")):
        b = ler(f, {})
        if not isinstance(b, dict) or not b.get("id"):
            continue
        b["online"] = agora - float(b.get("visto", 0)) < ONLINE_S
        out.append(b)
    return out


def _quando(ts: float, agora: float) -> str:
    s = int(agora - ts)
    if s < 120:
        return "agora"
    if s < 3600:
        return f"há {s // 60} min"
    if s < 86400:
        return f"há {s // 3600} h"
    return datetime.fromtimestamp(ts).strftime("em %d/%m %H:%M")


def texto_dispositivos(paths, agora: float | None = None) -> str:
    agora = agora or time.time()
    ds = dispositivos(paths, agora)
    if not ds:
        return "Nenhum aparelho registrado ainda."
    linhas = ["Seus aparelhos:"]
    for d in ds:
        est = "ligado" if d["online"] else f"desligado (visto {_quando(d['visto'], agora)})"
        arm = ", ".join(f"{a['onde']} {a['livre_gb']} GB livres" for a in d.get("armazenamento", []))
        bat = f", bateria {d['bateria']}%" if d.get("bateria") is not None else ""
        linhas.append(f"\n{d.get('nome', d['id'])} — {est}")
        st = d.get("streaming")
        if st:  # anfitrião de streaming (PC): o que vale é o serviço, não o ping
            linhas.append(f"  Streaming: {'pronto' if st.get('sunshine') else 'Sunshine parado'}"
                          + (f" · {', '.join(st.get('gpus') or [])}" if st.get("gpus") else "")
                          + (f" · encoder {st['encoder']}" if st.get("encoder") else "") + (f"\n  {arm}" if arm else ""))
        else:
            linhas.append(f"  {len(d.get('jogos', []))} jogos{bat}" + (f"\n  {arm}" if arm else ""))
    return "\n".join(linhas)


# ---------------- biblioteca única -------------------------------------------------------------------------------

def _estados_path(paths, perfil: str | None = None) -> Path:
    """Estados do dono em estados-jogos.json; cada outro perfil tem o seu (2.0 §33: não mistura listas)."""
    if perfil:
        return paths.data / f"estados-jogos-{re.sub(r'[^0-9a-z-]', '', str(perfil).lower())[:32]}.json"
    return paths.data / "estados-jogos.json"


def estados(paths, perfil: str | None = None) -> dict:
    return ler(_estados_path(paths, perfil), {})


def biblioteca(paths, ultimas: dict | None = None, agora: float | None = None, perfil: str | None = None) -> list[dict]:
    """Uma linha por jogo (chave canônica), com os aparelhos onde está, estado e última vez jogado."""
    agora = agora or time.time()
    if ultimas is None:
        from .espaco import ultimas_jogadas
        ultimas = ultimas_jogadas(paths.logs / "launch.log")
    est = estados(paths, perfil)
    linhas: dict[str, dict] = {}
    for d in dispositivos(paths, agora):
        for j in d.get("jogos", []):
            c = codigo_console(j.get("console"))
            k = dedup.match_key(j["titulo"], c, j.get("caminho", ""))
            ln = linhas.setdefault(k, {"chave": k, "titulo": j["titulo"], "console": c,
                                       "aparelhos": {}, "ultima": None})
            ln["aparelhos"][d["id"]] = j.get("caminho", "")
            u = ultimas.get(j.get("game_id")) if j.get("game_id") else None
            if u is not None:
                ts = u.timestamp() if isinstance(u, datetime) else float(u)
                ln["ultima"] = max(ln["ultima"] or 0, ts)
    for k, e in ler(_extra_path(paths), {}).items():  # só no catálogo: sem aparelho nenhum
        linhas.setdefault(k, {"chave": k, "titulo": e["titulo"], "console": codigo_console(e.get("console")), "aparelhos": {},
                              "ultima": None})
    for k, ln in linhas.items():
        e = est.get(k, {})
        ln["estado"] = e.get("estado") or ("jogando" if ln["ultima"] and agora - ln["ultima"] < 30 * 86400 else None)
        ln["estado_marcado"] = bool(e.get("estado"))
        ln["favorito"] = bool(e.get("favorito"))
    return sorted(linhas.values(), key=lambda x: _sem_acento(x["titulo"]))


def achar(itens: list[dict], consulta: str) -> list[dict]:
    q = [w for w in re.findall(r"[a-z0-9]+", _sem_acento(consulta))]
    return [x for x in itens if q and all(w in _sem_acento(x["titulo"] + " " + (x["console"] or "")) for w in q)]


def marcar(paths, consulta: str, estado: str, perfil: str | None = None) -> tuple[str, list[dict]]:
    """Marca o estado de um jogo. Devolve (mensagem, candidatos se a consulta for ambígua)."""
    estado = SINONIMOS.get(_sem_acento(estado).strip(), _sem_acento(estado).strip())
    if estado not in ESTADOS and estado != "limpar":
        return "Estados: " + ", ".join(ESTADOS) + " (ou limpar).", []
    cands = achar(biblioteca(paths), consulta)
    if not cands:
        return f"Não achei \"{consulta}\" na biblioteca.", []
    exatos = [c for c in cands if _sem_acento(c["titulo"]) == _sem_acento(consulta)]
    if len(cands) > 1 and len(exatos) != 1:
        return "Qual deles?", cands[:8]
    alvo = exatos[0] if exatos else cands[0]
    est = estados(paths, perfil)
    e = est.get(alvo["chave"], {})
    if estado == "limpar":
        est.pop(alvo["chave"], None)
    elif estado == "favorito":
        e["favorito"] = not e.get("favorito")
        est[alvo["chave"]] = dict(e, titulo=alvo["titulo"], em=time.time())
    else:
        est[alvo["chave"]] = dict(e, estado=estado, titulo=alvo["titulo"], em=time.time())
    gravar(_estados_path(paths, perfil), est)
    if estado == "favorito":
        return f"{alvo['titulo']}: {'nos favoritos' if est[alvo['chave']]['favorito'] else 'fora dos favoritos'}.", []
    return f"{alvo['titulo']}: {ESTADOS.get(estado, 'sem estado')}.", []


def filtrar(itens: list[dict], texto: str) -> list[dict]:
    """Filtros em palavras: aparelho (deck, rg505), console (psp, ps2...), estado (zerados, jogando, quero,
    favoritos...), "pt"/"traduzidos". O que sobrar é busca no título."""
    resto = []
    for w in re.findall(r"[a-z0-9-]+", _sem_acento(texto)):
        if w in ("deck", "rg505", "pc"):
            itens = [x for x in itens if w in x["aparelhos"]]
        elif w in CONSOLES:
            itens = [x for x in itens if x["console"] == w]
        elif w in ("zerados", "zerado", "concluidos"):
            itens = [x for x in itens if x["estado"] == "zerado"]
        elif w in ("jogando", "andamento", "continuar"):
            itens = [x for x in itens if x["estado"] == "jogando"]
        elif w in ("pendentes", "quero", "backlog"):
            itens = [x for x in itens if x["estado"] in (None, "quero", "pausado")]
        elif w in ("favoritos", "favorito"):
            itens = [x for x in itens if x["favorito"]]
        elif w in ("abandonados", "arquivados", "pausados"):
            itens = [x for x in itens if x["estado"] == w[:-1]]
        elif w in ("pt", "traduzidos", "portugues"):
            itens = [x for x in itens if x["chave"].endswith("+tr") or re.search(r"pt-?br|\bbr\b|portugu", _sem_acento(x["titulo"]))]
        elif w in ("duplicados",):
            itens = [x for x in itens if len(x["aparelhos"]) > 1]
        else:
            resto.append(w)
    if resto:
        itens = [x for x in itens if all(w in _sem_acento(x["titulo"]) for w in resto)]
    return itens


def linha(x: dict) -> str:
    ap = "+".join(NOMES_DISPOSITIVO.get(a, a).replace("Steam ", "").replace("Anbernic ", "") for a in sorted(x["aparelhos"]))
    est = f" · {ESTADOS[x['estado']]}" if x.get("estado") else ""
    fav = " ★" if x.get("favorito") else ""
    return f"{x['titulo']} ({CONSOLES.get(x['console'], x['console'] or '?')}) — {ap}{est}{fav}"


def o_que_jogar(paths, n: int = 5, rng: random.Random | None = None) -> list[dict]:
    """Em andamento primeiro (mais recente antes), depois 'quero jogar', depois instalados nunca abertos.
    Nunca sugere zerados, abandonados ou arquivados."""
    itens = [x for x in biblioteca(paths) if x["estado"] not in FORA_DO_RADAR]
    jog = sorted([x for x in itens if x["estado"] in ("jogando", "pausado")], key=lambda x: -(x["ultima"] or 0))
    quer = [x for x in itens if x["estado"] == "quero" or (x["favorito"] and not x["estado"])]
    novos = [x for x in itens if not x["estado"] and not x["ultima"] and x not in quer]
    (rng or random).shuffle(novos)
    out = []
    for x in jog + quer + novos:
        if x not in out:
            out.append(x)
    return out[:n]


def surpresa(paths, filtro: str = "", rng: random.Random | None = None) -> dict | None:
    """Sorteia um jogo elegível (fora zerados/abandonados/arquivados) com os filtros dados. Não baixa nada."""
    itens = [x for x in filtrar(biblioteca(paths), filtro) if x["estado"] not in FORA_DO_RADAR]
    return (rng or random).choice(itens) if itens else None


def intencao(texto: str) -> str | None:
    """Frase comum -> comando (2.0 §6: "não obrigue a decorar comandos"). Só o que é inequívoco; o resto segue para a
    busca de jogos como antes."""
    t = _sem_acento(texto).strip(" ?!.")
    if re.search(r"\b(aparelhos?|dispositivos?)\b.*\b(ligad|online|conectad)|^(quais|meus) (aparelhos|dispositivos)|quanto espaco", t):
        return "/dispositivos"
    if re.search(r"^o que (eu )?(devo |deveria |vou |posso )?jogar|^(me )?(sugere|recomenda) (um |algum )?jogo pra (agora|hoje)", t):
        return "/oquejogar"
    m = re.search(r"(me surpreend\w*|escolhe (um|algum) jogo|sorteia (um|algum) jogo)(.*)", t)
    if m:
        resto = re.sub(r"\b(pra|para|eu|jogar|agora|de|em|um|jogo|no|na)\b", " ", m.group(4))
        return ("/surpresa " + " ".join(resto.split())).strip()
    m = re.match(r"^(zerei|terminei|abandonei|larguei|pausei) (o |a )?(.+)$", t)
    if m:
        return f"/marcar {m.group(3)} = {m.group(1)}"
    if re.search(r"^o que (esta|ta) baixando|^(como esta|mostra) (a )?fila|^downloads$", t):
        return "/fila"
    m = re.match(r"^(prioriza|pausa|retoma|cancela) (o |a |esse |o download (de |do )?)?(.+)$", t)
    if m and not m.group(4).startswith(("as traduc", "a traduc", "traduc")):  # pausar traduções = modo silencioso (fase 3)
        return {"prioriza": "/prioriza", "pausa": "/pausar", "retoma": "/retomar", "cancela": "/cancelar"}[m.group(1)] + " " + m.group(4)
    m = re.match(r"^(instala|manda|coloca|passa) (o |a |esse |este )?(.+?) (no|pro|para o|pra) (rg505|rg|anbernic)$", t)
    if m:
        return f"/instalar {m.group(3)} = rg505"
    m = re.match(r"^(traz|trazer|traga|copia|passa|puxa) (o |a |esse |este )?(.+?) (do|da) (rg505|rg|anbernic)( (pro|para o|pra|no) deck)?$", t)
    if m:
        return f"/trazer_rg505 {m.group(3)}"
    if re.match(r"^(jogos|o que tem) (do|no) (rg505|rg|anbernic)( que nao (esta|ta) no deck)?$", t):
        return "/trazer_rg505"
    m = re.search(r"(jogos?|algo) (parecidos?|tipo|igual|como) (com |a |ao |o )?(.+)$", t)
    if m and len(m.group(4)) > 1:
        return "/parecidos " + m.group(4)
    m = re.match(r"^prepara (o |meu )?deck (pra|para) viajar( por)? ?(\d+)?", t)
    if m:
        return f"/viagem {m.group(4) or 3}"
    if re.match(r"^(meus jogos|minha biblioteca)$", t):
        return "/meusjogos"
    return None


# ---------------- instalar em outro aparelho (melhoria aprovada 2: "instala esse jogo no RG505") ----------------
# O Deck guarda o pedido; o agente do aparelho (no PC, para o RG505) busca os pendentes, copia e devolve o resultado.
# O arquivo sai do Deck: só jogos que já estão no Deck podem ir (nada é baixado de fonte nova aqui).

def _fila_path(paths, destino: str) -> Path:
    return _pasta(paths) / f"{destino}-fila.json"


def pedir_instalacao(paths, destino: str, consulta: str, agora: float | None = None) -> tuple[str, list[dict]]:
    if destino not in ("rg505",):
        return "Por enquanto dá para mandar jogos do Deck para o RG505.", []
    itens = [x for x in achar(biblioteca(paths), consulta) if "deck" in x["aparelhos"]]
    if not itens:
        return f"Não achei \"{consulta}\" entre os jogos do Deck.", []
    exatos = [x for x in itens if _sem_acento(x["titulo"]) == _sem_acento(consulta)]
    if len(itens) > 1 and len(exatos) != 1:
        return "Qual deles?", itens[:8]
    x = exatos[0] if exatos else itens[0]
    if destino in x["aparelhos"]:
        return f"{x['titulo']} já está no RG505.", []
    from . import dispositivos as D
    console = {"mastersystem": "sms", "3ds": "n3ds"}.get(x["console"], x["console"])
    nivel, por = D.compatibilidade(destino, console)
    if console in IMPOSSIVEL_RG505:  # PS2/GameCube "variam" (o dono já joga vários lá); estes não rodam
        return f"Não mando {x['titulo']} para o RG505: o RG505 não roda {CONSOLES.get(x['console'], x['console'])}.", []
    r = pedir_item(paths, destino, x, agora)
    if r["situacao"] == "na_fila":
        return f"{x['titulo']} já está na fila do RG505.", []
    aviso = "" if nivel == "bom" else f" (atenção: {por})"
    return (f"Na fila do RG505: {x['titulo']}{aviso}. O PC copia assim que o RG505 estiver ligado e avisa aqui.", [])


def _trava_fila(paths, destino: str):
    """A fila é lida e regravada pelo bot, pela API e pelo agente do PC (via ssh): uma escrita por vez."""
    from .lock import OperationLock
    return OperationLock(_pasta(paths) / f"{destino}-fila.lock", "fila", destino, timeout=15)


def pedir_item(paths, destino: str, x: dict, agora: float | None = None) -> dict:
    """Pede a cópia do jogo EXATO x (item de biblioteca(), com aparelhos["deck"]) de forma atômica.

    Devolve {"situacao": "instalado"|"na_fila"|"novo", "id": <id do pedido ou None>}; quem chama guarda o id e
    acompanha o estado desse pedido (nunca o último da fila)."""
    if destino in x["aparelhos"]:
        return {"situacao": "instalado", "id": None}
    origem = x["aparelhos"]["deck"]
    with _trava_fila(paths, destino):
        fila = ler(_fila_path(paths, destino), [])
        j = next((j for j in fila if j["estado"] in ("pendente", "copiando")
                  and (j["chave"] == x["chave"] or j.get("origem") == origem)), None)
        if j:
            return {"situacao": "na_fila", "id": j["id"]}
        import uuid
        jid = f"{int(agora or time.time())}-{uuid.uuid4().hex[:6]}"
        fila.append({"id": jid, "chave": x["chave"], "titulo": x["titulo"], "console": x["console"],
                     "origem": origem, "estado": "pendente", "criado": agora or time.time()})
        gravar(_fila_path(paths, destino), fila)
    return {"situacao": "novo", "id": jid}


def pedido(paths, destino: str, jid: str) -> dict | None:
    return next((j for j in ler(_fila_path(paths, destino), []) if j.get("id") == jid), None)


def _aparar(fila: list[dict], manter: int = 200) -> list[dict]:
    """Limpa o histórico sem nunca tirar pedido em aberto (pendente/copiando)."""
    fechados = [i for i, j in enumerate(fila) if j["estado"] not in ("pendente", "copiando")]
    fora = set(fechados[:-manter]) if len(fechados) > manter else set()
    return [j for i, j in enumerate(fila) if i not in fora]


def pendentes(paths, destino: str) -> list[dict]:
    return [j for j in ler(_fila_path(paths, destino), []) if j["estado"] == "pendente"]


def concluir(paths, destino: str, jid: str, ok: bool, msg: str = "") -> None:
    with _trava_fila(paths, destino):
        fila = ler(_fila_path(paths, destino), [])
        for j in fila:
            if j["id"] == jid:
                j.update(estado="feito" if ok else "erro", msg=msg[:300], fim=time.time(), avisar=True)
        gravar(_fila_path(paths, destino), _aparar(fila))


def avisos(paths, destino: str) -> list[str]:
    with _trava_fila(paths, destino):
        fila = ler(_fila_path(paths, destino), [])
        out = []
        for j in fila:
            if j.get("avisar"):
                out.append(f"RG505: {j['titulo']} instalado." if j["estado"] == "feito"
                           else f"RG505: não consegui instalar {j['titulo']} ({j.get('msg') or 'erro'}).")
                j["avisar"] = False
        if out:
            gravar(_fila_path(paths, destino), fila)
    return out


# ---------------- só no catálogo / encaminhar depois do download (2.0 Mobile §13) --------------------------------

def _extra_path(paths) -> Path:
    return paths.data / "catalogo-extra.json"


def so_catalogo(paths, titulo: str, console: str | None) -> str:
    """Põe o jogo no catálogo SEM baixar arquivo nenhum (ex.: para lembrar ou jogar por streaming depois)."""
    k = dedup.match_key(titulo, console)
    ex = ler(_extra_path(paths), {})
    if k in ex or any(k == x["chave"] for x in biblioteca(paths)):
        return f"{titulo} já está no catálogo."
    ex[k] = {"titulo": titulo, "console": console, "em": time.time()}
    gravar(_extra_path(paths), ex)
    return f"{titulo} entrou no catálogo, sem baixar nada."


def encaminhar_depois(paths, titulo: str, console: str | None, destinos: list[str]) -> None:
    """Quando o download chegar à biblioteca do Deck, pede a cópia para cada destino (RG505 por enquanto)."""
    f = ler(paths.data / "encaminhar.json", [])
    f.append({"titulo": titulo, "console": console, "destinos": destinos, "em": time.time()})
    gravar(paths.data / "encaminhar.json", f[-100:])


def processar_encaminhamentos(paths, agora: float | None = None) -> list[str]:
    """Roda na manutenção do bot. Casa pelo mesmo título normalizado + console (dedup.same_game)."""
    agora = agora or time.time()
    f = ler(paths.data / "encaminhar.json", [])
    if not f:
        return []
    deck = [x for x in biblioteca(paths) if "deck" in x["aparelhos"]]
    msgs, resto = [], []
    for e in f:
        k = dedup.match_key(e["titulo"], e.get("console"))
        x = next((x for x in deck if dedup.same_game(x["chave"].replace("+tr", ""), k.replace("+tr", ""))), None)
        if x is None:
            if agora - e["em"] < 14 * 86400:  # download pode demorar; depois de 2 semanas desiste
                resto.append(e)
            continue
        for d in e["destinos"]:
            msg, _ = pedir_instalacao(paths, d, x["titulo"])
            msgs.append(msg)
    gravar(paths.data / "encaminhar.json", resto)
    return msgs


# ---------------- saúde dos aparelhos e alertas (2.0 §13 Doctor, §34 painel de saúde) ---------------------------

def problemas_de(d: dict, agora: float) -> list[str]:
    out = list(d.get("problemas") or [])
    if not d.get("online"):
        out.append(f"sem notícia desde {datetime.fromtimestamp(d.get('visto', 0)):%d/%m %H:%M}")
    for a in d.get("armazenamento") or []:
        if a.get("total_gb", 0) >= 32 and a.get("livre_gb", 999) < 5 and not any(a["onde"] in p for p in out):
            out.append(f"pouco espaço em {a['onde']}: {a['livre_gb']} GB livres")
    if d.get("bateria") is not None and d["bateria"] < 15 and d.get("online"):
        out.append(f"bateria em {d['bateria']}%")
    return out


def texto_saude(paths, agora: float | None = None, deck_problemas: list[str] | None = None) -> str:
    agora = agora or time.time()
    linhas = ["Saúde dos aparelhos:"]
    for d in dispositivos(paths, agora):
        ps = problemas_de(d, agora) + (deck_problemas or [] if d["id"] == "deck" else [])
        linhas.append(f"\n{'✅' if not ps else '⚠️'} {d.get('nome', d['id'])}" + ("" if ps else ": tudo certo"))
        linhas += [f"  • {x}" for x in ps]
    pend = pendentes(paths, "rg505")
    if pend:
        linhas.append(f"\nFila do RG505: {len(pend)} jogo(s) esperando ele ligar")
    return "\n".join(linhas)


def alertas(paths, agora: float | None = None) -> list[str]:
    """Avisa uma vez quando um problema aparece e uma vez quando some (sem repetir a cada ciclo).
    "Sem notícia" só vira alerta depois de 1 dia (aparelho desligado de noite não é problema)."""
    agora = agora or time.time()
    vistos = ler(paths.state / "alertas.json", {})
    atuais = {}
    for d in dispositivos(paths, agora):
        for pr in problemas_de(d, agora):
            if pr.startswith("sem notícia") and agora - d.get("visto", 0) < 86400:
                continue
            chave = f"{d['id']}|{re.sub(r'[0-9]+', '#', pr)}"
            atuais[chave] = f"{d.get('nome', d['id'])}: {pr}"
    msgs = [f"⚠️ {txt}" for k, txt in atuais.items() if k not in vistos]
    msgs += [f"✅ Resolvido — {vistos[k]}" for k in vistos if k not in atuais]
    gravar(paths.state / "alertas.json", atuais)
    return msgs


# ---------------- coleções inteligentes no Steam (2.0 §26) --------------------------------------------------------
COLECOES = {"jogando": "Jogando agora", "quero": "Quero jogar", "zerado": "Zerados", "favorito": "Favoritos"}


def colecoes_por_estado(data_dir: Path, launch_map: dict, done: dict) -> dict[str, list[int]]:
    """{nome da coleção: [appids]} a partir dos estados MARCADOS pelo dono (nada automático aqui).
    Vazio se o dono nunca marcou nada (não cria coleções vazias à toa)."""
    est = ler(data_dir / "estados-jogos.json", {})
    if not est:
        return {}
    out = {nome: [] for nome in COLECOES.values()}
    for gid, e in launch_map.items():
        appid = int((done.get(gid) or {}).get("appid") or 0)
        if not appid or e.get("removed"):
            continue
        m = est.get(dedup.match_key(e.get("title", gid), e.get("console"), e.get("rom", ""))) or {}
        estado = "jogando" if m.get("estado") == "pausado" else m.get("estado")
        if estado in COLECOES:
            out[COLECOES[estado]].append(appid)
        if m.get("favorito"):
            out["Favoritos"].append(appid)
    return out


def main(argv: list[str]) -> int:
    from .paths import get_paths
    paths = get_paths().ensure()
    if argv[:1] == ["batimento"]:
        gravar_batimento(paths, batimento_deck(paths))
        return 0
    if argv[:1] == ["receber"] and len(argv) > 1:  # agente do PC manda o JSON (arquivo) por SSH
        gravar_batimento(paths, json.loads(Path(argv[1]).read_text(encoding="utf-8")))
        return 0
    if argv[:1] == ["pendentes"] and len(argv) > 1:
        print(json.dumps(pendentes(paths, argv[1]), ensure_ascii=False))
        return 0
    if argv[:1] == ["concluir"] and len(argv) >= 4:
        concluir(paths, argv[1], argv[2], argv[3] == "ok", " ".join(argv[4:]))
        return 0
    print(texto_dispositivos(paths))
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
