"""Commander Play — a vitrine principal do ecossistema ("abrir é como abrir a Netflix"; pedido do dono 29/11/2026).

Arquitetura (decisão registrada em docs/execution/COMMANDER_PLAY.md):
- frontend web em dc/play/ (HTML/CSS/JS sem build), servido pela Commander API (dc/api.py) em /play/;
- no Deck, um atalho da Steam ("Commander Play") abre o Firefox em quiosque com perfil próprio, em Gaming Mode;
  a navegação é por controle (Gamepad API). PC/TV/celular usam o mesmo frontend com o token de pareamento;
- ESTE módulo é só composição do que já existe: biblioteca universal e estados (dc/universal.py), vitrine
  (dc/vitrine.py: capa, resumo, RG505/PC), descoberta (dc/descobrir.py: melhores, parecidos, franquia; Wikidata),
  busca e downloads do bot (dc/busca.py + fila do painel), cópia RG505<->Deck, streaming do PC (dc/pc_remoto.py).
  Nada de banco paralelo: lista/estados/avaliações ficam em estados-jogos.json (o "passaporte" de cada jogo).

Regras: catálogo ≠ arquivos (adicionar à lista nunca baixa nada); só aparece a ação que funciona de verdade neste
aparelho; informação ausente fica ausente (nada inventado); fonte externa fora do ar não trava a tela.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

from . import universal as U
from . import vitrine as V
from .arquivo_json import gravar, ler

# estados do "Minha lista" (§11) — os de universal.ESTADOS + os novos daqui
ESTADOS_PLAY = {"quero": "Quero jogar", "proximo": "Próximo jogo", "jogando": "Jogando", "pausado": "Pausado",
                "zerado": "Zerado", "rejogar": "Quero jogar de novo", "abandonado": "Abandonado",
                "sem_interesse": "Sem interesse", "arquivado": "Arquivado", "talvez": "Talvez depois"}
AVALIACOES = {"nao_gostei": "Não gostei", "gostei": "Gostei", "adorei": "Adorei"}
MOTIVOS = ["combate", "história", "espadas", "chefes", "dificuldade", "linearidade", "evolução de personagem",
           "gráficos", "música", "exploração", "puzzles", "multiplayer", "duração", "controles", "desempenho"]
PERFIL_INICIAL = {  # §14: ponto de partida, editável; não é regra absoluta
    "gosta": ["campanha linear", "combate intenso", "espadas", "hack and slash", "evolução de personagem",
              "batalhas épicas", "chefes marcantes", "português"],
    "evita": ["exploração excessiva", "excesso de puzzles"],
    "generos": ["hack and slash", "acao e aventura", "beat em up"],
    "descoberta": 30,  # % de jogos fora do perfil habitual nas recomendações (§15)
}
FILEIRAS_REDE = {"recomendados", "porque_jogou", "melhores_a", "melhores_b", "classicos"}


# ------------------------------------------------------------------------------------------------- base
def _launch_map(paths) -> dict:
    return ler(paths.data / "launch-map.json", {})


def _gid_por_rom(paths) -> dict[str, str]:
    return {e.get("rom", ""): g for g, e in _launch_map(paths).items() if not e.get("removed")}


def perfil(paths) -> dict:
    p = dict(PERFIL_INICIAL)
    p.update(ler(paths.data / "perfil-gamer.json", {}))
    return p


def perfil_completo(paths) -> dict:
    p = perfil(paths)
    w = pesos(paths)
    d = dna(paths)
    avaliados = sum(1 for e in U.estados(paths).values() if e.get("avaliacao"))
    return {"ok": True, "perfil": p, "pesos": w, "tracos": TRACOS, "avaliados": avaliados,
            "com_dna_ia": sum(1 for e in d.values() if e.get("ia")), "com_generos": sum(1 for e in d.values() if e.get("generos"))}


def salvar_perfil(paths, mudancas: dict) -> dict:
    p = perfil(paths)
    for k in ("gosta", "evita", "generos"):
        if isinstance(mudancas.get(k), list):
            p[k] = [str(x)[:60] for x in mudancas[k]][:30]
    if isinstance(mudancas.get("pesos_manuais"), dict):
        p["pesos_manuais"] = {k: max(-3.0, min(3.0, float(v))) for k, v in mudancas["pesos_manuais"].items() if k in TRACOS}
    if mudancas.get("pesos_manuais") is None and "pesos_manuais" in mudancas:
        p.pop("pesos_manuais", None)  # voltar ao aprendido automaticamente
    if isinstance(mudancas.get("sem_spoilers"), bool):
        p["sem_spoilers"] = mudancas["sem_spoilers"]
    if isinstance(mudancas.get("descoberta"), (int, float)):
        p["descoberta"] = max(0, min(100, int(mudancas["descoberta"])))
    gravar(paths.data / "perfil-gamer.json", p)
    return p


def _item_lib(x: dict, gids: dict, est: dict) -> dict:
    """Linha da biblioteca universal -> cartão do Play."""
    e = est.get(x["chave"], {})
    deck = x["aparelhos"].get("deck")
    onde = sorted(x["aparelhos"])
    info = " + ".join(U.NOMES_DISPOSITIVO.get(a, a).replace("Steam ", "").replace("Anbernic ", "") for a in onde) or "Só no catálogo"
    return {"ref": "lib:" + x["chave"], "titulo": V.nome_bonito(x["titulo"]), "console": x["console"],
            "gid": gids.get(deck) if deck else None, "estado": e.get("estado") or x.get("estado"),
            "favorito": bool(e.get("favorito")), "info": info, "ultima": x.get("ultima")}


def _rotulo(c: str | None) -> str:
    from .bot import rotulo
    if not c:
        return ""
    r = rotulo(c)
    return U.CONSOLES.get(c, r) if r == c else r  # "mastersystem" -> "Master System"


def _com_rotulo(itens: list[dict]) -> list[dict]:
    for x in itens:
        x["console_nome"] = _rotulo(x.get("console"))
        if x.get("console"):
            x["roda"] = onde_roda(x["console"])["rotulo"]
    return itens


def _norm(t: str) -> str:
    return V._norm(V.nome_bonito(t))


NOMES_CURTOS = {"deck": "Deck", "rg505": "RG505", "celular": "Celular"}


def onde_roda(console: str | None) -> dict:
    """Em que aparelho o console roda (dc/dispositivos.py): para não prometer PS3 no RG505 (§10, pedido 29/11)."""
    from . import dispositivos as D
    niveis = {a: D.compatibilidade(a, console)[0] for a in ("deck", "rg505", "celular")}
    sim = [a for a, n in niveis.items() if n in ("bom", "varia")]
    if not console:
        rotulo = "Plataforma não identificada"  # falta de dado não é incompatibilidade (12/12)
    elif not sim:
        rotulo = "Não roda nos seus aparelhos" if console != "pc" else "PC (streaming)"
    elif sim == ["deck"]:
        rotulo = "Só Steam Deck"
    else:
        rotulo = " · ".join(NOMES_CURTOS[a] + ("*" if niveis[a] == "varia" else "") for a in sim)
    return {"niveis": niveis, "rotulo": rotulo,
            "nota": "* desempenho depende do jogo" if any(niveis[a] == "varia" for a in sim) else ""}


# ------------------------------------------------------------------------------------------------- home (§4/§5)
def home(paths, agora: float | None = None, rng: random.Random | None = None) -> dict:
    """Destaque + fileiras. As locais vêm prontas; as que dependem da internet vêm com "lazy" e o frontend pede
    cada uma em /v1/play/fileira (a tela nunca espera o Wikidata)."""
    agora = agora or time.time()
    dia = datetime.fromtimestamp(agora).astimezone().timetuple().tm_yday
    rng = rng or random.Random(dia)  # muda a cada dia, estável durante o dia (não "pula" a cada volta à tela)
    est = U.estados(paths)
    gids = _gid_por_rom(paths)
    bib = U.biblioteca(paths)
    itens = [_item_lib(x, gids, est) for x in bib]
    fora = {i["ref"] for i in itens if i["estado"] in ("sem_interesse", "arquivado")}  # arquivado: ex. jogos de teste
    vivos = [i for i in itens if i["ref"] not in fora]
    no_deck = [i for i in vivos if i["gid"]]

    fileiras = []

    def add(fid, titulo, lista, motivo="", lazy=False):
        if lazy or lista:
            fileiras.append({"id": fid, "titulo": titulo, "motivo": motivo, "lazy": lazy,
                             "itens": _com_rotulo(lista[:40]) if not lazy else []})

    continuar = sorted([i for i in no_deck if i["ultima"] and i["estado"] not in ("zerado", "abandonado")],
                       key=lambda i: -i["ultima"])
    add("continuar", "Continue jogando", continuar)
    ordem = {"proximo": 0, "quero": 1, "rejogar": 2}
    minha = sorted([i for i in vivos if i["estado"] in ordem or i["favorito"]],
                   key=lambda i: (ordem.get(i["estado"], 3), i["titulo"]))
    add("minha_lista", "Minha lista", minha)
    add("recomendados", "Recomendados para você", [], "Pelo seu perfil: " + ", ".join(perfil(paths)["generos"][:2]), lazy=True)
    if continuar:
        add("porque_jogou", f"Porque você jogou {continuar[0]['titulo']}", [], "Jogos parecidos (Wikidata)", lazy=True)
    aparelhos = _com_rotulo(V.aparelhos(paths))
    add("aparelhos", "Nos seus aparelhos", aparelhos, "Estão no RG505 ou no PC; tocar traz para o Deck")
    nunca = [i for i in no_deck if not i["ultima"] and i["estado"] not in ("zerado",)]
    rng.shuffle(nunca)
    add("nunca", "Você nunca abriu", nunca)
    esquecidos = [i for i in no_deck if i["ultima"] and agora - i["ultima"] > 60 * 86400 and i["estado"] not in ("zerado", "abandonado")]
    add("esquecidos", "Esquecidos na biblioteca", sorted(esquecidos, key=lambda i: i["ultima"]))
    pt = [i for i in no_deck if re.search(r"pt-?br|\bbr\b|portugu|dub", V._norm(i["titulo"]) + " " + i["ref"].lower())]
    add("pt", "Em português", pt)
    if any(i["console"] == "pc" for i in vivos):
        add("streaming", "Jogue sem baixar (PC por streaming)", [i for i in vivos if i["console"] == "pc"])
    consoles = sorted({i["console"] for i in no_deck if i["console"] in V.CONSOLES_TOP}) or ["ps2", "psp"]
    rng.shuffle(consoles)
    for fid, c in zip(("melhores_a", "melhores_b"), consoles[:2]):
        add(fid, f"Os melhores do {_rotulo(c)}", [], "Mais bem avaliados (Metacritic via Wikidata)", lazy=True)
    d = dna(paths)
    for g, titulo_f in (("porradaria", "Porradaria e espadas"), ("historia", "Para mergulhar na história"),
                        ("terror", "Terror"), ("relaxar", "Para relaxar")):
        lista_g = [i for i in no_deck if g in grupos_de(d.get(_norm(i["titulo"]))) and i["estado"] != "zerado"]
        if len(lista_g) >= 3:
            rng.shuffle(lista_g)
            add("g-" + g, titulo_f, lista_g, "Pelo gênero no Wikidata")
    for fid, titulo_f, lista_d in _fileiras_dna(paths, no_deck):
        rng.shuffle(lista_d)
        add(fid, titulo_f, lista_d, "Estimativa da IA local (pode errar)")
    zerados = [i for i in vivos if i["estado"] == "zerado"]
    add("zerados", "Você zerou", zerados)

    destaque = (continuar[:1] or [i for i in minha if i["estado"] == "proximo"][:1] or minha[:1]
                or (rng.sample(no_deck, 1) if no_deck else []))
    return {"destaque": _com_rotulo(destaque)[0] if destaque else None, "fileiras": fileiras,
            "consoles_melhores": dict(zip(("melhores_a", "melhores_b"), consoles[:2]))}


def _de_descoberta(paths, jogos: list[dict], console: str | None, motivo_fn=None) -> list[dict]:
    """Nomes do Wikidata -> cartões, tirando o que você já tem e o que marcou sem interesse."""
    bib = U.biblioteca(paths)
    est = U.estados(paths)
    tem = {_norm(x["titulo"]) for x in bib if x["aparelhos"]}
    rejeitados = {_norm(x["titulo"]) for x in bib if est.get(x["chave"], {}).get("estado") in ("sem_interesse", "arquivado")}
    out = []
    for j in jogos:
        n = _norm(j["nome"])
        if n in rejeitados:
            continue
        info = (f"Nota {j['nota']}" if j.get("nota") else "") + (f" · {j['ano']}" if j.get("ano") else "")
        if motivo_fn:
            info = motivo_fn(j) or info
        out.append({"ref": "busca:" + j["nome"] + (f" {console}" if console else ""), "titulo": j["nome"],
                    "console": console, "info": ("Você tem · " if n in tem else "") + info.strip(" ·"), "tem": n in tem})
    return out


def fileira(paths, fid: str, abrir=None) -> dict:
    """Fileiras que dependem da internet (Wikidata), cada uma com cache de 7 dias em dc/descobrir.py."""
    from . import descobrir as D
    h = home(paths)
    if fid == "recomendados":
        p = perfil(paths)
        no_deck = {e.get("console") for e in _launch_map(paths).values() if not e.get("removed")}
        consoles = [c for c in ("ps2", "psp", "gc", "psx") if c in no_deck] or ["ps2", "psp"]
        itens = []
        for g in p["generos"][:2]:
            gen = D.GENEROS.get(V._norm(g))
            for c in consoles[:2]:
                try:
                    js = D.melhores(paths, c, gen, limite=20, abrir=abrir)
                except OSError:
                    continue
                itens += _de_descoberta(paths, js, c, lambda j, g=g, gen=gen: f"Porque você gosta de {gen[0] if gen else g}")
        vistos, out = set(), []
        for x in itens:
            if not x["tem"] and _norm(x["titulo"]) not in vistos:
                vistos.add(_norm(x["titulo"]))
                out.append(x)
        random.Random(time.strftime("%Y%j")).shuffle(out)
        w, dd = pesos(paths), dna(paths)
        desc = perfil(paths).get("descoberta", 30) / 100
        for x in out:
            pts, txt = afinidade((dd.get(_norm(x["titulo"])) or {}).get("ia"), w)
            x["_af"] = pts
            if txt:
                x["info"] = "Combina: " + txt
        conhecidos = sorted([x for x in out if x["_af"]], key=lambda x: -x["_af"])
        resto = [x for x in out if not x["_af"]]
        n_desc = int(len(conhecidos) * desc) if conhecidos else len(resto)
        mix = conhecidos[:max(0, 30 - n_desc)] + resto[:n_desc]  # §15: um pouco fora do habitual, de propósito
        for x in mix:
            x.pop("_af", None)
        return {"id": fid, "itens": _com_rotulo(mix[:30] or resto[:30])}
    if fid == "porque_jogou":
        cont = next((f for f in h["fileiras"] if f["id"] == "continuar"), None)
        if not cont or not cont["itens"]:
            return {"id": fid, "itens": []}
        base = cont["itens"][0]
        _, js = D.parecidos(paths, base["titulo"], abrir=abrir)
        return {"id": fid, "itens": _com_rotulo(_de_descoberta(paths, js, None, lambda j: j.get("motivo", "")))}
    if fid in ("melhores_a", "melhores_b"):
        c = h["consoles_melhores"].get(fid)
        js = D.melhores(paths, c, None, limite=40, abrir=abrir)
        return {"id": fid, "itens": _com_rotulo(_de_descoberta(paths, js, c))}
    return {"id": fid, "itens": []}


# ------------------------------------------------------------------------------------------------- página (§7/§8)
def _wikidata(qid: str, abrir=None) -> dict:
    """Ano, desenvolvedora, publicadora, gêneros, franquia, plataformas e modos — só o que o Wikidata tem."""
    import urllib.parse
    url = ("https://www.wikidata.org/w/api.php?" +
           urllib.parse.urlencode({"action": "wbgetentities", "ids": qid, "props": "claims", "format": "json"}))
    ent = json.loads(V._get(url, abrir))["entities"][qid]["claims"]

    def ids(p):
        return [c["mainsnak"]["datavalue"]["value"]["id"] for c in ent.get(p, [])
                if c["mainsnak"].get("datavalue", {}).get("type") == "wikibase-entityid"][:6]
    anos = [c["mainsnak"]["datavalue"]["value"]["time"][1:5] for c in ent.get("P577", []) if c["mainsnak"].get("datavalue")]
    campos = {"desenvolvedora": ids("P178"), "publicadora": ids("P123"), "generos": ids("P136"),
              "franquia": ids("P179"), "plataformas": ids("P400"), "modos": ids("P404")}
    todos = sorted({i for v in campos.values() for i in v})[:50]
    nomes = {}
    if todos:
        url = ("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "wbgetentities", "ids": "|".join(todos), "props": "labels", "languages": "pt-br|pt|mul|en", "format": "json"}))
        for k, v in json.loads(V._get(url, abrir)).get("entities", {}).items():
            lb = v.get("labels", {})
            nomes[k] = (lb.get("pt-br") or lb.get("pt") or lb.get("mul") or lb.get("en") or {}).get("value", k)
    # sem nome em idioma nenhum: melhor não mostrar o código cru
    campos = {c: [i for i in v if i in nomes and nomes[i] != i] for c, v in campos.items()}
    out = {k: [nomes.get(i, i) for i in v] for k, v in campos.items()}
    out["ano"] = min(anos) if anos else None
    out["fonte"] = "Wikidata"
    return out


def jogo(paths, ref: str, titulo: str, console: str | None = None, abrir=None, fetch=None, com_rede: bool = True) -> dict:
    """Página do jogo: dados do catálogo + onde está + ações reais deste aparelho + seu estado/avaliação."""
    # com_rede=False: só o que já está guardado (a página abre na hora; o segundo pedido completa)
    ident = None
    if ref.startswith("busca:"):
        # fora da biblioteca: descobre o jogo de verdade (nome, plataforma, ano) antes de dizer onde roda
        ident = V.identificar(paths, titulo, abrir, so_cache=not com_rede)
        if ident:
            titulo = ident["titulo"]
            if not console and ident["consoles"]:
                console = ident["consoles"][0]  # a original; a página deixa trocar
    d = V.detalhes(paths, ref, titulo, console, abrir=abrir, fetch=fetch, com_capa=False, rede=com_rede)
    if ident and not d.get("sobre") and ident.get("texto"):
        d["sobre"] = {k: ident.get(k) for k in ("texto", "fonte", "url", "qid")}
    chave = ref[4:] if ref.startswith("lib:") else None
    bib = U.biblioteca(paths)
    x = next((b for b in bib if b["chave"] == chave), None) if chave else None
    if x is None:
        alvo = _norm(titulo)
        x = next((b for b in bib if _norm(b["titulo"]) == alvo and (not console or b["console"] == console)), None)
    est = U.estados(paths).get(x["chave"], {}) if x else {}
    gids = _gid_por_rom(paths)
    gid = gids.get(x["aparelhos"].get("deck")) if x and "deck" in x["aparelhos"] else None
    acoes = []
    if gid:
        acoes.append({"id": "jogar", "rotulo": "Jogar por streaming" if (console or x["console"]) == "pc" else
                      ("Continuar" if x.get("ultima") else "Jogar"), "principal": True})
    elif ref.startswith("rg505:") or (x and "rg505" in x["aparelhos"] and not gid):
        acoes.append({"id": "trazer_rg505", "rotulo": "Baixar no Deck (do RG505)", "principal": True})
    elif ref.startswith("pc:"):
        acoes.append({"id": "trazer_pc", "rotulo": "Baixar no Deck (do PC)", "principal": True})
    else:
        acoes.append({"id": "onde_baixar", "rotulo": "Onde baixar", "principal": True})
    if gid and x and "rg505" not in x["aparelhos"] and (x["console"] not in U.IMPOSSIVEL_RG505):
        acoes.append({"id": "instalar_rg505", "rotulo": "Instalar no RG505"})
    ficha = None
    qid = (d.get("sobre") or {}).get("qid")
    if qid:
        arq = V._cache(paths, "wd|" + qid)
        try:
            c = json.loads(arq.read_text("utf-8"))
            if time.time() - c["em"] > V.CACHE_S:
                raise ValueError
            ficha = c["ficha"]
        except (OSError, ValueError, KeyError):
            ficha = None
            if com_rede:
                try:
                    ficha = _wikidata(qid, abrir)
                    arq.write_text(json.dumps({"em": time.time(), "ficha": ficha}, ensure_ascii=False), "utf-8")
                    _guardar_dna(paths, titulo, ficha)
                except (OSError, ValueError, KeyError):
                    ficha = None
    return {"ok": True, "ref": ref, "titulo": V.nome_bonito(titulo), "console": console or (x and x["console"]),
            "console_nome": _rotulo(console or (x and x["console"])), "sobre": d.get("sobre"), "ficha": ficha,
            "onde": d.get("onde"), "gid": gid, "acoes": acoes, "estado": est.get("estado"),
            "favorito": bool(est.get("favorito")), "avaliacao": est.get("avaliacao"),
            "gostei": est.get("gostei", []), "nao_gostei": est.get("nao_gostei", []),
            "chave": x["chave"] if x else None, "celular": _vai_pro_celular(x),
            "destinos": destinos(paths, x, gid, ref, console or (x and x["console"])),
            "roda": onde_roda(console or (x and x["console"])),
            "estados": ESTADOS_PLAY, "avaliacoes": AVALIACOES, "motivos": MOTIVOS,
            "horas": None, "completo": com_rede or bool(d.get("sobre")),
            "plataformas": [{"console": c, "nome": _rotulo(c)} for c in (ident or {}).get("consoles", [])],
            "traducao": traducao(paths, gid, x),
            "escolher_plataforma": [] if (console or (x and x["console"])) else _plataformas_escolha(),
            "ano": (ident or {}).get("ano")}


ESTADO_COMUNIDADE = {"procurar": "Procurando tradução PT-BR da comunidade", "aplicado": "Tradução PT-BR da comunidade instalada",
                     "precisa_voce": "Tradução da comunidade achada, mas precisa de você (veja Avisos)",
                     "nao_existe": "Sem tradução da comunidade: tradução própria (IA) na fila COMMANDER TRADUÇÃO",
                     "sem_resposta": "Tradução própria (IA) na fila COMMANDER TRADUÇÃO"}


def traducao(paths, gid: str | None, x: dict | None) -> dict:
    """Estado do PT-BR com o que a infraestrutura de tradução já registra (dc/traducao): nada inventado."""
    from .traducao import comunidade, portugues
    if gid:
        e = _launch_map(paths).get(gid, {})
        st = portugues.status(gid, e, portugues.load_idiomas(paths.data))
        if st:
            return {"estado": st, "texto": {"oficial": "PT-BR oficial", "mod": "Tradução PT-BR instalada (mod do Commander)",
                                            "traduzido": "Versão em PT-BR instalada"}[st]}
        c = comunidade.carregar(paths).get(gid)
        if c:
            return {"estado": c["situacao"], "texto": ESTADO_COMUNIDADE.get(c["situacao"], c["situacao"])}
        return {"estado": "original", "texto": "Instalado no idioma original; a busca de PT-BR roda na próxima sincronização"}
    if x and any(b["chave"].startswith(x["chave"].split("+")[0] + "+tr") for b in U.biblioteca(paths) if b["chave"] != x["chave"]):
        return {"estado": "acervo", "texto": "Há versão traduzida no seu acervo"}
    return {"estado": "automatica", "texto": "Ao instalar: PT-BR oficial → tradução da comunidade → tradução própria por IA (automático)"}


def emulador_presente(console: str | None) -> bool | None:
    """O emulador do Deck para esse console está instalado? None = não dá para saber (não é RetroArch/flatpak)."""
    from .emulators import CONSOLES
    spec = CONSOLES.get({"mastersystem": "sms", "3ds": "n3ds"}.get(console or "", console or ""))
    if not spec:
        return None
    cmd = [str(x) for x in spec.get("cmd", [])]
    if "-L" in cmd:
        core = Path(cmd[cmd.index("-L") + 1])
        return core.exists() if core.is_absolute() and str(core).startswith("/") else None
    return None


def _garantir_emulador(console: str | None) -> str:
    """Emulador ausente com instalador conhecido (núcleos do RetroArch, dc/setup.install_cores): instala em segundo plano."""
    if emulador_presente(console) is not False:
        return ""
    import threading

    def inst():
        from . import setup
        try:
            setup.install_cores([])
        except Exception:  # noqa: BLE001 — sem rede: a próxima tentativa instala
            pass
    threading.Thread(target=inst, daemon=True, name="instala-emulador").start()
    return f"Instalando o emulador de {_rotulo(console)} no Deck. "


def _plataformas_escolha() -> list[dict]:
    """Plataforma não identificada: o dono escolhe (falta de dado não trava o download)."""
    ordem = ["ps2", "psx", "psp", "gba", "snes", "nes", "n64", "nds", "gc", "wii", "3ds", "genesis", "mastersystem",
             "saturn", "dreamcast", "ps3", "x360", "xbox", "switch", "pc"]
    return [{"console": c, "nome": _rotulo(c)} for c in ordem]


def _vai_pro_celular(x: dict | None) -> bool:
    """O app do celular baixa do Deck (dc/api.py /v1/arquivo): jogo no Deck, arquivo único, console de Android."""
    from . import api
    if not x or "deck" not in x["aparelhos"] or x["console"] not in api.CELULAR:
        return False
    f, _ = api.arquivo_do_jogo_info(x["aparelhos"]["deck"])
    return f


def destinos(paths, x: dict | None, gid: str | None, ref: str, console: str | None) -> list[dict]:
    """Onde o jogo pode ficar (§10): cada aparelho diz se já tem, como chega lá ou por que não dá. Nada inventado:
    "pode" só quando existe um caminho de verdade no projeto."""
    from . import receber
    from .emulators import CONSOLES as DECK_CONSOLES
    em = set(x["aparelhos"]) if x else set()
    c = console or (x and x["console"]) or ""
    c_deck = {"mastersystem": "sms", "3ds": "n3ds"}.get(c, c)
    no_pc = ref.startswith("pc:") or (x is not None and any(_norm(j.get("titulo", "")) == _norm(x["titulo"])
                                                           for j in receber.ler_jogos_pc().get("jogos") or []))
    out = []
    if gid:
        out.append({"id": "deck", "nome": "Steam Deck", "estado": "tem", "como": "Já está no Deck"})
    elif "rg505" in em or ref.startswith("rg505:"):
        out.append({"id": "deck", "nome": "Steam Deck", "estado": "pode", "como": "Cópia do RG505 (o PC copia, com o RG505 ligado)"})
    elif no_pc:
        out.append({"id": "deck", "nome": "Steam Deck", "estado": "pode", "como": "Cópia do PC"})
    elif c_deck in DECK_CONSOLES:
        out.append({"id": "deck", "nome": "Steam Deck", "estado": "pode",
                    "como": "Roda no Deck; procuro o jogo nas suas fontes (acervo e fontes configuradas) e você escolhe"})
    elif not c:
        out.append({"id": "deck", "nome": "Steam Deck", "estado": "nao", "como": "Plataforma não identificada (falta dado, não é incompatibilidade)"})
    else:
        out.append({"id": "deck", "nome": "Steam Deck", "estado": "nao", "como": f"Sem emulador de {_rotulo(c)} no Deck"})
    if "rg505" in em:
        out.append({"id": "rg505", "nome": "RG505", "estado": "tem", "como": "Já está no RG505"})
    elif not c:
        out.append({"id": "rg505", "nome": "RG505", "estado": "nao", "como": "Plataforma não identificada"})
    elif onde_roda(c)["niveis"]["rg505"] not in ("bom", "varia"):
        out.append({"id": "rg505", "nome": "RG505", "estado": "nao", "como": f"O RG505 não roda {_rotulo(c) or 'esse jogo'}"})
    elif gid:
        out.append({"id": "rg505", "nome": "RG505", "estado": "pode", "como": "Cópia do Deck (o PC copia, com o RG505 ligado)"})
    else:
        out.append({"id": "rg505", "nome": "RG505", "estado": "pode", "como": "Baixa no Deck e depois copia para o RG505"})
    if not c:
        out.append({"id": "celular", "nome": "Celular", "estado": "nao", "como": "Plataforma não identificada"})
    elif onde_roda(c)["niveis"]["celular"] not in ("bom", "varia"):
        out.append({"id": "celular", "nome": "Celular", "estado": "nao", "como": f"O celular não roda {_rotulo(c) or 'esse jogo'}"})
    elif _vai_pro_celular(x):
        out.append({"id": "celular", "nome": "Celular", "estado": "pode", "como": "Baixa do Deck pelo app (só Wi-Fi)"})
    elif gid:
        out.append({"id": "celular", "nome": "Celular", "estado": "nao", "como": "Jogo em vários arquivos: ainda não vai para o celular"})
    else:
        out.append({"id": "celular", "nome": "Celular", "estado": "depois", "como": "Baixe no Deck primeiro; depois o app baixa dele"})
    if c == "pc" or no_pc:
        out.append({"id": "pc", "nome": "PC", "estado": "tem", "como": "Está no PC" + (" (jogue por streaming)" if c == "pc" else "")})
    elif gid:
        out.append({"id": "pc", "nome": "PC", "estado": "pode", "como": "Transferência do Deck (jogo + dados do emulador)"})
    else:
        out.append({"id": "pc", "nome": "PC", "estado": "depois", "como": "Baixe no Deck primeiro; depois dá para transferir"})
    if c_deck in DECK_CONSOLES and emulador_presente(c) is False:
        for dest in out:
            if dest["id"] == "deck" and dest["estado"] in ("pode", "tem"):
                dest["como"] += " · emulador ausente: instalo automaticamente"
    niveis = onde_roda(c)["niveis"]
    for dest in out:  # aviso honesto quando roda mas depende do jogo
        if dest["estado"] in ("pode", "depois") and niveis.get(dest["id"]) == "varia":
            dest["como"] += " · desempenho depende do jogo"
    return out


def maratona(paths, titulo: str, abrir=None) -> dict:
    """§18: a franquia inteira na Minha lista ("quero"), em ordem de lançamento (Wikidata). Nada é baixado; o que você
    já zerou ou marcou fica como está."""
    r = relacionados(paths, titulo, "franquia", abrir=abrir)
    est = U.estados(paths)
    por_nome = {_norm(e.get("titulo", "")): e for e in est.values()}
    n = 0
    for x in r["itens"]:
        if (por_nome.get(_norm(x["titulo"])) or {}).get("estado"):
            continue
        marcar(paths, x["ref"], x["titulo"], x.get("console"), estado="quero")
        n += 1
    if not r["itens"]:
        return {"ok": False, "erro": "Não achei a franquia deste jogo no Wikidata."}
    return {"ok": True, "texto": f"Maratona montada: {n} jogo(s) da franquia entraram na sua lista, em ordem de lançamento "
                                 "(os que você já tinha marcado ficaram como estavam). Nada foi baixado."}


def baixar_em(paths, corpo: dict) -> dict:
    """Executa os destinos escolhidos. Fontes (busca) só quando o Deck precisa baixar; o RG505 entra como
    "copiar quando chegar" (universal.encaminhar_depois). Celular é feito pelo próprio app."""
    from types import SimpleNamespace
    ref, titulo, console = str(corpo.get("ref", "")), str(corpo.get("titulo", "")), corpo.get("console") or None
    quer = [d for d in corpo.get("destinos", []) if d in ("deck", "rg505", "pc", "celular")]
    j = jogo(paths, ref, titulo, console, com_rede=False)
    ds = {d["id"]: d for d in j["destinos"]}
    msgs, fontes = [], None
    for d in quer:
        e = ds.get(d)
        if not e or e["estado"] in ("tem", "nao") or d == "celular":
            continue
        if d == "deck":
            if "RG505" in e["como"]:
                msgs.append(acao(paths, dict(corpo, acao="trazer_rg505")).get("texto", ""))
            elif "PC" in e["como"]:
                msgs.append(acao(paths, dict(corpo, acao="trazer_pc")).get("texto", ""))
            else:
                fontes = acao(paths, dict(corpo, acao="onde_baixar"))
        elif d == "rg505":
            if j["gid"]:
                msgs.append(acao(paths, dict(corpo, acao="instalar_rg505")).get("texto", ""))
            else:
                U.encaminhar_depois(paths, V.nome_bonito(titulo), console, ["rg505"])
                msgs.append("RG505: copio assim que o download chegar ao Deck.")
                if fontes is None and "deck" not in quer:
                    fontes = acao(paths, dict(corpo, acao="onde_baixar"))
        elif d == "pc" and j["gid"]:
            from . import transferir as tr
            msgs.append(tr.comando_transferir(SimpleNamespace(paths=paths, next_buttons=None), [j["gid"], "enviar"]))
    if "deck" in quer:
        msgs.insert(0, _garantir_emulador(console or j.get("console")))
    out = {"ok": True, "texto": " ".join(m for m in msgs if m) or ("Escolha a fonte abaixo." if fontes else "Nada a fazer.")}
    if fontes and fontes.get("resultados") is not None:
        out.update(resultados=fontes["resultados"], fontes=fontes.get("fontes"))
    return out


# ------------------------------------------------------------------------------------------------- ações
def _chave_para(paths, ref: str, titulo: str, console: str | None) -> str:
    """Jogo fora da biblioteca vai para o catálogo (só metadado, nada baixado) para poder ter estado/lista."""
    if ref.startswith("lib:"):
        return ref[4:]
    alvo = _norm(titulo)
    x = next((b for b in U.biblioteca(paths) if _norm(b["titulo"]) == alvo and (not console or b["console"] == console)), None)
    if x:
        return x["chave"]
    nome = re.sub(rf"\s+{re.escape(console)}$", "", titulo) if console else titulo
    U.so_catalogo(paths, nome, console)
    from . import dedup
    return dedup.match_key(nome, console)


def marcar(paths, ref: str, titulo: str, console: str | None, estado: str | None = None,
           avaliacao: dict | None = None, favorito: bool | None = None) -> str:
    chave = _chave_para(paths, ref, titulo, console)
    est = U.estados(paths)
    e = dict(est.get(chave, {}), titulo=V.nome_bonito(titulo), em=time.time())
    msg = ""
    if estado == "limpar":
        e.pop("estado", None)
        msg = "Tirei da lista."
    elif estado:
        if estado not in ESTADOS_PLAY:
            raise ValueError("estado desconhecido")
        e["estado"] = estado
        msg = {"sem_interesse": "Não vou mais te recomendar este jogo (dá para desfazer na página dele)."}.get(
            estado, f"{V.nome_bonito(titulo)}: {ESTADOS_PLAY[estado]}.")
    if favorito is not None:
        e["favorito"] = bool(favorito)
        msg = msg or ("Nos favoritos." if favorito else "Fora dos favoritos.")
    if avaliacao is not None:
        nota = avaliacao.get("nota")
        if nota and nota not in AVALIACOES:
            raise ValueError("avaliação desconhecida")
        if nota:
            e["avaliacao"] = nota
        elif "nota" in avaliacao:
            e.pop("avaliacao", None)
        for k in ("gostei", "nao_gostei"):
            if isinstance(avaliacao.get(k), list):
                e[k] = [m for m in avaliacao[k] if m in MOTIVOS]
        msg = msg or "Avaliação guardada: ela entra nas próximas recomendações."
    est[chave] = e
    gravar(U._estados_path(paths), est)
    return msg


def abrir_jogo(gid: str, popen=None) -> bool:
    """Abre pelo atalho do Steam (mesmo caminho do v08_comandos._abrir): sessão, saves e retorno ficam iguais."""
    import glob
    import subprocess

    from . import vdf
    for sc in glob.glob(str(Path.home() / ".local/share/Steam/userdata/*/config/shortcuts.vdf")):
        for s in vdf.read_shortcuts(Path(sc)):
            if s.get("LaunchOptions") == gid:
                aid = int(s["appid"]) & 0xFFFFFFFF
                (popen or subprocess.Popen)(["steam", f"steam://rungameid/{vdf.shortcut_gameid64(aid)}"],
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                return True
    return False


DESTINOS_DOWNLOAD = {"deck": "Steam Deck", "pc": "PC", "rg505": "RG505", "celular": "Celular"}


def destinos_download(paths, console: str | None, catalogo: bool) -> list[dict]:
    """Destinos compatíveis mostrados ANTES do Aprovar. O download sempre chega ao Deck; os outros recebem a cópia
    exata pela entrega (dc.entregas_destino). Fonte própria sem SHA-256 do catálogo só vai ao Deck."""
    from . import api, universal as U
    from . import dispositivos as D
    out = [{"id": "deck", "nome": "Steam Deck", "como": "Baixa e instala no Deck"}]
    if not catalogo or not console:
        return out
    c = {"mastersystem": "sms", "3ds": "n3ds"}.get(console, console)
    out.append({"id": "pc", "nome": "PC", "como": "Baixa no Deck e o PC copia quando estiver ligado"})
    if D.compatibilidade("rg505", c)[0] in ("bom", "varia") and c not in U.IMPOSSIVEL_RG505:
        out.append({"id": "rg505", "nome": "RG505", "como": "Baixa no Deck e o RG505 recebe quando estiver ligado"})
    if c in api.CELULAR or console in api.CELULAR:
        for d in U.dispositivos(paths):
            if d.get("tipo") == "celular":
                out.append({"id": "celular:" + d["id"], "nome": "Celular (" + str(d.get("nome") or d["id"]) + ")",
                            "como": "Baixa no Deck e o app do celular recebe no Wi-Fi"})
    return out
PENDENTE_S = 15 * 60


def _pendentes(paths, novo: dict | None = None, tirar: str | None = None) -> dict | None:
    import secrets
    from .arquivo_json import gravar, ler
    from .lock import OperationLock
    arq = Path(paths.state) / "downloads-pendentes.json"
    with OperationLock(arq.with_suffix(".lock"), "play-confirm", "play-confirm", timeout=10):
        d = ler(arq, {})
        if not isinstance(d, dict):
            d = {}
        agora = time.time()
        d = {k: v for k, v in d.items() if isinstance(v, dict)
             and isinstance(v.get("em"), (float, int)) and 0 <= agora - v["em"] < PENDENTE_S}
        out = None
        if novo is not None:
            out = {**novo, "id": secrets.token_urlsafe(24), "em": agora}
            d[out["id"]] = out
        elif tirar:
            out = d.pop(tirar, None)
        gravar(arq, d)
        return out


def preparar_download(paths, corpo: dict, titulo: str, console: str | None) -> dict:
    """Monta a confirmação (jogo, edição, tamanho, origem, destino, autorização) com as MESMAS verificações do
    download; o pedido validado fica no servidor e o Aprovar só o executa (o cliente não troca a oferta depois)."""
    from . import bibliotecas as B
    destino = str(corpo.get("destino") or "deck")
    if destino.split(":", 1)[0] not in DESTINOS_DOWNLOAD:
        return {"ok": False, "erro": "Destino desconhecido."}
    if corpo.get("telegram_verificado_id"):
        from . import telegram_catalogo as TC
        try:
            fonte, item = TC.resolver(paths, corpo["telegram_verificado_id"])
        except (OSError, ValueError, KeyError, TypeError):
            return {"ok": False, "erro": "Entrega Telegram verificada indisponível."}
        if corpo.get("fingerprint") != TC.fingerprint(fonte):
            return {"ok": False, "erro": "Oferta desatualizada ou sem fingerprint. Reabra o jogo e tente de novo."}
        conf = {"jogo": item["titulo"], "edicao": item["id"], "tamanho": item["size"],
                "origem": "Telegram: " + fonte["biblioteca_nome"],
                "autorizacao": "Catálogo distribuível — " + item["license"], "plataforma": item["console"]}
        exec_corpo = {"acao": "baixar_telegram_verificado", "telegram_verificado_id": fonte["id"],
                      "fingerprint": TC.fingerprint(fonte)}
        alvo = item
    elif corpo.get("catalogo_id"):
        from . import catalogo_downloads as CD
        item = next((c for c in CD.pesquisar(paths, titulo, console or "") if c["id"] == corpo["catalogo_id"]), None)
        if not item:
            return {"ok": False, "erro": "Edição não encontrada no catálogo verificado."}
        conf = {"jogo": item["titulo"], "edicao": item.get("versao") or item["id"], "tamanho": item.get("size"),
                "origem": "Catálogo verificado do Commander", "autorizacao": f"Autorizada — licença {item.get('license')}",
                "plataforma": item.get("console")}
        exec_corpo = {"acao": "baixar_catalogo_verificado", "catalogo_id": item["id"], "titulo": item["titulo"],
                      "console": item.get("console")}
        alvo = item
    else:
        o = corpo.get("oferta") or {}
        b = B.obter(paths, str(o.get("biblioteca") or "")) if isinstance(o, dict) else None
        if not b:
            return {"ok": False, "erro": "Biblioteca não encontrada (foi removida?)."}
        if not B.pode_adquirir(b):
            return {"ok": False, "erro": "Biblioteca desativada." if not b.get("ativa", True) else B.MOTIVO_SEM_AQUISICAO}
        origem = {"pasta": "Sua pasta", "pc": "Seu PC", "equipamento": "Seu equipamento", "homebrew": "Catálogo verificado"}
        conf = {"jogo": o.get("titulo_base") or o.get("titulo") or titulo, "edicao": o.get("edicao") or o.get("versao") or o.get("regiao"),
                "tamanho": o.get("tamanho") or o.get("bytes"), "origem": f"{origem.get(b['tipo'], b['tipo'])}: {b.get('nome')}",
                "autorizacao": "Autorizada — fonte sua, registrada em Bibliotecas (sem nova comprovação)",
                "plataforma": o.get("plataforma") or b.get("plataforma") or console}
        exec_corpo = {"acao": "baixar_biblioteca", "oferta": o, "console": conf["plataforma"], "titulo": titulo}
        alvo = None
    ds = destinos_download(paths, conf.get("plataforma"), alvo is not None)
    if destino not in {d["id"] for d in ds}:
        destino = "deck"
    instalado = None
    if alvo is not None:
        from . import catalogo_downloads as CD
        instalado = CD.rom_instalada(paths, alvo)
    conf["destino"] = next(d["nome"] for d in ds if d["id"] == destino)
    conf["destinos"] = ds
    conf["ja_no_deck"] = bool(instalado)
    conf["depois"] = ("Já está no Deck (conteúdo conferido): só envia ao destino escolhido, sem baixar de novo."
                      if instalado else "Baixa, instala, cria o atalho e procura a tradução PT-BR automaticamente.")
    alvo_min = {k: alvo[k] for k in ("id", "titulo", "console", "sha256", "size")} if alvo else None
    if alvo and alvo.get("file_sha256"):
        alvo_min.update(sha256=alvo["file_sha256"], size=alvo["file_size"])
    p = _pendentes(paths, {"corpo": exec_corpo, "conf": conf, "destinos_ok": [d["id"] for d in ds],
                           "alvo": alvo_min, "rom": str(instalado) if instalado else None})
    return {"ok": True, "confirmacao": {**conf, "destino_id": destino, "pedido": p["id"], "expira_min": PENDENTE_S // 60}}


def _aprovar(paths, p: dict, destino: str) -> dict:
    """Executa o pedido guardado e registra a entrega ao destino escolhido (o mesmo validado na confirmação)."""
    from . import entregas_destino as ED
    from .store import Store
    if destino not in p.get("destinos_ok", ["deck"]):
        return {"ok": False, "erro": "Destino não disponível para este jogo; toque em Baixar de novo."}
    tipo, _, aparelho = destino.partition(":")
    alvo = p.get("alvo")
    if tipo != "deck" and p.get("rom") and alvo:  # já instalado: entrega a cópia que está no Deck
        store = Store(paths.db)
        try:
            eid = ED.pedir(paths, store, destino=tipo, aparelho=aparelho or None, titulo=alvo["titulo"],
                           console=alvo["console"], sha256=alvo["sha256"], size=alvo["size"], rom=p["rom"],
                           catalogo_id=alvo["id"])
            ED.processar(paths, store)
            est = ED.estado(store, eid)
        finally:
            store.close()
        return {"ok": True, "entrega": eid, "texto": f"{alvo['titulo']}: já estava no Deck. {est['mensagem'] or ''}".strip()}
    if p["corpo"].get("acao") == "baixar_telegram_verificado":
        from . import telegram_catalogo as TC
        r = TC.agendar(paths, p["corpo"].get("telegram_verificado_id"), p["corpo"].get("fingerprint"))
    else:
        r = acao(paths, p["corpo"])
    if tipo == "deck" or not r.get("ok") or not alvo or not r.get("operacao"):
        return r
    store = Store(paths.db)
    try:
        eid = ED.pedir(paths, store, destino=tipo, aparelho=aparelho or None, titulo=alvo["titulo"],
                       console=alvo["console"], sha256=alvo["sha256"], size=alvo["size"], origem_op=r["operacao"],
                       catalogo_id=alvo["id"])
    finally:
        store.close()
    nome = next((d for d in DESTINOS_DOWNLOAD if d == tipo), tipo)
    return r | {"entrega": eid, "texto": (r.get("texto") or "") +
                f" Depois do Deck, vai para {DESTINOS_DOWNLOAD[nome]} (aguarda o aparelho, se estiver desligado)."}


def acao(paths, corpo: dict) -> dict:
    a = str(corpo.get("acao", ""))
    ref, titulo, console = str(corpo.get("ref", "")), str(corpo.get("titulo", "")), corpo.get("console") or None
    if a == "jogar":
        from .ops import game_running
        if game_running():
            return {"ok": False, "erro": "Já tem um jogo aberto. Feche-o antes de abrir outro."}
        gid = str(corpo.get("gid", ""))
        if not gid or gid not in _launch_map(paths):
            return {"ok": False, "erro": "Esse jogo não está instalado no Deck."}
        if not abrir_jogo(gid):
            return {"ok": False, "erro": "Não achei o atalho dele na Steam (rode /sync)."}
        return {"ok": True, "texto": "Abrindo…"}
    if a == "instalar_native_experimental":
        from .native import instalacao_experimental
        try:
            registro = instalacao_experimental.instalar_experimental(
                paths, str(corpo.get("projeto", "")), confirmar=corpo.get("confirmar") is True)
        except (OSError, ValueError) as erro:
            return {"ok": False, "erro": str(erro)}
        return {"ok": True, "texto": "Instalação experimental enviada ao Deck; ela não vira a opção padrão de jogar.",
                "game_id": registro.get("game_id")}
    if a in ("trazer_rg505", "trazer_pc"):
        r = ref if ref.startswith(("rg505:", "pc:")) else None
        if not r:
            x = next((b for b in U.biblioteca(paths) if b["chave"] == ref[4:]), None) if ref.startswith("lib:") else None
            if not x or "rg505" not in x["aparelhos"]:
                return {"ok": False, "erro": "Não achei esse jogo no RG505."}
            r = "rg505:" + x["titulo"]
        return {"ok": True, "texto": V.baixar(paths, r)}
    if a == "instalar_rg505":
        msg, _ = U.pedir_instalacao(paths, "rg505", titulo)
        return {"ok": msg.startswith("Na fila"), "texto": msg}
    if a == "onde_baixar":
        from types import SimpleNamespace

        from . import painel
        termo = V.termo_busca(ref) if ref.startswith("busca:") else (titulo + (f" {console}" if console else ""))
        return painel.buscar(SimpleNamespace(paths=paths), {"texto": termo})
    if a == "maratona":
        return maratona(paths, titulo)
    if a == "preparar_download":  # 12/12: confirmação dentro do Commander (nada é baixado ainda)
        return preparar_download(paths, corpo, titulo, console)
    if a == "aprovar_download":  # executa EXATAMENTE o pedido mostrado na confirmação (guardado no servidor)
        p = _pendentes(paths, tirar=str(corpo.get("pedido") or ""))
        if not p:
            return {"ok": False, "erro": "Confirmação expirada ou já usada: toque em Baixar de novo."}
        return _aprovar(paths, p, str(corpo.get("destino") or "deck"))
    if a == "baixar_catalogo_verificado":
        from . import bibliotecas as B
        return B.agendar_catalogo_verificado(paths, corpo.get("catalogo_id"), titulo, console)
    if a in ("baixar_biblioteca", "cover_biblioteca"):
        from . import bibliotecas as B
        oferta = corpo.get("oferta") or {}
        if not isinstance(oferta, dict) or not oferta.get("biblioteca"):
            return {"ok": False, "erro": "oferta inválida"}
        if a == "cover_biblioteca":
            return B.cover(paths, oferta["biblioteca"], oferta)
        if corpo.get("console") and not oferta.get("plataforma"):
            oferta["plataforma"] = corpo["console"]
        b = B.obter(paths, oferta["biblioteca"])
        if b and (not b.get("ativa", True) or b["tipo"] not in B.AQUISICAO_AUTORIZADA):
            return {"ok": False, "erro": "Biblioteca desativada." if not b.get("ativa", True) else B.MOTIVO_SEM_AQUISICAO}
        if b and b["tipo"] == "homebrew":
            return B.agendar_catalogo_verificado(paths, oferta.get("catalogo_id"), oferta.get("titulo"),
                                               oferta.get("plataforma") or b.get("plataforma"))
        texto = B.adquirir(paths, oferta)
        if texto in (B.MOTIVO_SEM_AQUISICAO, "Biblioteca desativada.", "Biblioteca não encontrada (foi removida?).",
                     "Essa biblioteca não oferece download."):
            return {"ok": False, "erro": texto}
        return {"ok": True, "texto": _garantir_emulador(oferta.get("plataforma")) + texto}
    if a == "baixar_em":
        return baixar_em(paths, corpo)
    if a == "baixar_fonte":
        from types import SimpleNamespace

        from . import painel
        return painel.buscar_baixar(SimpleNamespace(paths=paths), {"i": corpo.get("i")})
    if a == "marcar":
        try:
            return {"ok": True, "texto": marcar(paths, ref, titulo, console, estado=corpo.get("estado"),
                                                avaliacao=corpo.get("avaliacao"), favorito=corpo.get("favorito"))}
        except ValueError as e:
            return {"ok": False, "erro": str(e)}
    return {"ok": False, "erro": "ação desconhecida"}


# ------------------------------------------------------------------------------------------------- imagens
def imagem(paths, titulo: str, tipo: str = "capa", gid: str | None = None, fetch=None) -> Path | None:
    """Arquivo da capa (2:3) ou do fundo (hero). Ordem: arte que o Deck já tem (offline) -> cache -> SteamGridDB."""
    if tipo not in ("capa", "fundo"):
        raise ValueError("tipo de imagem desconhecido")
    if gid and not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,120}", gid):
        gid = None  # vem da URL: nunca vira caminho fora de data/art
    if gid:
        for f in (paths.data / "art" / gid).glob(("imgp" if tipo == "capa" else "img_hero") + ".*"):
            return f
    pasta = paths.state / "play-imagens"
    pasta.mkdir(parents=True, exist_ok=True)
    base = hashlib.sha1(f"{V.nome_bonito(titulo)}|{tipo}".encode()).hexdigest()[:20]
    for f in pasta.glob(base + ".*"):
        if f.suffix == ".nada":
            if time.time() - f.stat().st_mtime < 86400:
                return None
            f.unlink()
            break
        return f
    from . import artwork
    if fetch is None:
        key = artwork.read_key(paths.secrets)
        fetch = artwork.make_fetch(key) if key else None
    try:
        if fetch is None:
            raise LookupError  # sem chave do SteamGridDB: vai direto para a segunda fonte
        termo = artwork.search_term(V.nome_bonito(titulo))
        achados = artwork._api(fetch, "search/autocomplete/" + urllib.parse.quote(termo))
        jg = artwork.best_match(achados, termo) if achados else None
        itens = (artwork._api(fetch, f"grids/game/{jg['id']}", {"dimensions": "600x900"}) if tipo == "capa"
                 else artwork._api(fetch, f"heroes/game/{jg['id']}")) if jg else []
        if not itens:
            raise LookupError
        url = itens[0].get("thumb") or itens[0]["url"]
        dados = fetch(url, {})
    except (OSError, ValueError, RuntimeError, KeyError, LookupError):
        url = None
        if tipo == "capa":  # segunda fonte: a imagem da página do jogo na Wikipédia (capa da caixa, em geral)
            try:
                ident = V.identificar(paths, titulo)
                url = (ident or {}).get("capa_url")
                dados = V._get(url) if url else None
            except (OSError, ValueError):
                url = None
        if not url or not dados:
            (pasta / (base + ".nada")).write_bytes(b"")
            return None
    ext = Path(url.split("?")[0]).suffix.lower() or ".jpg"
    alvo = pasta / (base + ext)
    alvo.write_bytes(dados)
    _limitar_cache(pasta, 400 * 1024 * 1024)
    return alvo


def _limitar_cache(pasta: Path, limite: int) -> None:
    """Cache de imagens limitado (§33): passa do limite, apaga as mais antigas."""
    arqs = sorted((f for f in pasta.iterdir() if f.is_file()), key=lambda f: f.stat().st_mtime)
    total = sum(f.stat().st_size for f in arqs)
    while arqs and total > limite:
        f = arqs.pop(0)
        total -= f.stat().st_size
        f.unlink(missing_ok=True)


def buscar(paths, q: str) -> dict:
    """Pesquisa (§1, fase 1): sua biblioteca/catálogo primeiro; o resto vira "Procurar nas fontes" na página."""
    est = U.estados(paths)
    gids = _gid_por_rom(paths)
    itens = [_item_lib(x, gids, est) for x in U.achar(U.biblioteca(paths), q)][:40]
    extra = []
    try:
        ident = V.identificar(paths, q) if len(q.strip()) >= 3 else None
    except Exception:  # noqa: BLE001 — catálogo externo nunca derruba a busca
        ident = None
    if ident and not any(_norm(i["titulo"]) == _norm(ident["titulo"]) for i in itens):
        for c in (ident["consoles"] or [None])[:3]:
            extra.append({"ref": "busca:" + ident["titulo"], "titulo": ident["titulo"], "console": c,
                          "info": " · ".join(x for x in ("" if c else "plataforma não identificada",
                                                          ident.get("ano") or "", "fora da biblioteca") if x),
                          "pode": True, "tem": False, "roda": onde_roda(c)["rotulo"]})
    itens = itens + extra
    # Sem "Procurar fora da biblioteca" (pedido 12/12): a mesma busca já traz catálogo externo e bibliotecas.
    # Nada encontrado = "não encontrei", nunca uma ficha inventada com o texto digitado.
    return {"ok": True, "itens": _com_rotulo(itens), "termo": ident["titulo"] if ident else q,
            "corrigido": ident["titulo"] if ident and ident.get("corrigido_de") else None,
            "nao_encontrado": not itens}


# ------------------------------------------------------------------------------------------------- DNA (base, §13)
# Primeira camada do "DNA": gêneros, modos, ano e franquia do Wikidata (fonte declarada), guardados por jogo em
# data/play-dna.json. Coletado aos poucos pelo bot (poucos jogos por rodada, sem martelar a fonte) e sempre que uma
# página de jogo é aberta. Classificações estimadas (IA) entram depois, separadas e com nível de confiança.
GRUPOS_GENERO = {
    "porradaria": ("hack and slash", "beat 'em up", "beat em up", "luta", "fighting", "brawler", "ação", "action game"),
    "historia": ("rpg", "role-playing", "jogo eletrônico de aventura", "adventure game", "visual novel", "narrativ"),
    "terror": ("horror", "terror"),
    "relaxar": ("plataforma", "platform", "quebra-cabeça", "puzzle", "corrida", "racing", "festa", "party", "ritmo"),
    "desafio": ("soulslike", "roguelike", "shoot 'em up", "metroidvania", "bullet hell"),
    "estrategia": ("estratégia", "strategy", "tático", "tactical"),
}
INTENCOES = {"porradaria": "Porradaria", "historia": "História", "relaxar": "Relaxar", "terror": "Terror",
             "nostalgia": "Nostalgia", "desafio": "Desafio", "qualquer": "Qualquer coisa"}
TEMPOS = {"15": "15 min", "30": "30 min", "60": "1 hora", "120": "2 horas", "tarde": "Uma tarde", "fds": "Fim de semana"}
RETRO = {"nes", "snes", "gb", "gbc", "gba", "genesis", "sms", "mastersystem", "psx", "n64", "nds"}
CURTOS = RETRO | {"psp"}  # save state/salvar rápido: bons para sessões curtas


def dna(paths) -> dict:
    return ler(paths.data / "play-dna.json", {})


def _guardar_dna(paths, titulo: str, ficha: dict | None) -> None:
    d = dna(paths)
    d[_norm(titulo)] = ({"generos": ficha.get("generos", []), "modos": ficha.get("modos", []), "ano": ficha.get("ano"),
                         "franquia": ficha.get("franquia", []), "fonte": "Wikidata", "em": time.time()}
                        if ficha else {"nada": True, "em": time.time()})
    gravar(paths.data / "play-dna.json", d)


def grupos_de(e: dict | None) -> set[str]:
    if not e or e.get("nada"):
        return set()
    txt = " | ".join(e.get("generos", [])).casefold()
    return {g for g, kws in GRUPOS_GENERO.items() if any(k in txt for k in kws)}


def enriquecer(paths, n: int = 8, abrir=None, agora: float | None = None) -> int:
    """Completa o DNA de até n jogos do Deck que ainda não têm (ou cuja busca falhou há mais de 7 dias)."""
    agora = agora or time.time()
    d = dna(paths)
    feitos = 0
    for g, e in _launch_map(paths).items():
        if feitos >= n:
            break
        if e.get("removed"):
            continue
        t = e.get("title", g)
        x = d.get(_norm(t))
        if x and (not x.get("nada") or agora - x["em"] < 7 * 86400):
            continue
        try:
            s = V.sobre(t, abrir, avisar_rede=True)
            ficha = _wikidata(s["qid"], abrir) if s and s.get("qid") else None
        except (OSError, ValueError, KeyError):
            continue  # rede fora: tenta na próxima rodada, sem marcar como "nada"
        _guardar_dna(paths, t, ficha)
        d = dna(paths)
        feitos += 1
    return feitos


# ------------------------------------------------------------------------------------------------- DNA estimado (§13/§14/§15)
# Camada 2 do DNA: notas 0–3 estimadas por uma IA LOCAL (o PC roda o qwen2.5:7b pelo Ollama: tools/pc/rg505_agente.py)
# a partir do nome, console, gêneros do Wikidata e sinopse. Sempre marcada como estimativa, com modelo e confiança;
# nunca mostrada como dado oficial. Nada do seu histórico sai do seu PC/Deck.
TRACOS = {"combate": "combate intenso", "espadas": "espadas", "chefes": "chefes marcantes",
          "linearidade": "campanha linear", "exploracao": "exploração", "puzzles": "puzzles", "historia": "história",
          "dificuldade": "dificuldade", "terror": "terror"}
MOTIVO_TRACO = {"combate": "combate", "espadas": "espadas", "chefes": "chefes", "linearidade": "linearidade",
                "exploração": "exploracao", "puzzles": "puzzles", "história": "historia", "dificuldade": "dificuldade"}
PESOS_INICIAIS = {"combate": 1.0, "espadas": 1.0, "chefes": 1.0, "linearidade": 1.0, "exploracao": -1.0, "puzzles": -1.0}


def dna_pendentes(paths, n: int = 12) -> list[dict]:
    """Jogos que ainda não têm a estimativa da IA: os do Deck primeiro, depois os das recomendações/Descobrir."""
    d = dna(paths)
    cands = [(e.get("title", g), e.get("console")) for g, e in _launch_map(paths).items() if not e.get("removed")]
    try:
        cands += [(x["titulo"], x.get("console")) for x in _descobrir(paths, None, 0)["itens"][:30]]
        cands += [(x["titulo"], x.get("console")) for x in fileira(paths, "recomendados")["itens"][:20]]
    except Exception:  # noqa: BLE001, S110 — sem descoberta guardada: só os do Deck
        pass
    out, vistos = [], set()
    for t, c in cands:
        k = _norm(t)
        if k in vistos or (d.get(k) or {}).get("ia"):
            continue
        vistos.add(k)
        e = d.get(k) or {}
        sob = V.detalhes(paths, "", t, c, com_capa=False, rede=False).get("sobre") or {}
        out.append({"chave": k, "titulo": V.nome_bonito(t), "console": _rotulo(c), "generos": e.get("generos", []),
                    "sinopse": (sob.get("texto") or "")[:700]})
        if len(out) >= n:
            break
    return out


def dna_receber(paths, itens: list[dict], modelo: str) -> int:
    """Guarda as estimativas (vindas do PC). Valores fora de 0–3 são cortados; campos estranhos são ignorados."""
    d = dna(paths)
    n = 0
    for it in itens:
        k = str(it.get("chave", ""))
        if not k:
            continue
        notas = {t: max(0, min(3, int(it.get(t, 0) or 0))) for t in TRACOS}
        dur = it.get("duracao_h")
        ia = dict(notas, duracao_h=int(dur) if isinstance(dur, (int, float)) and 0 < dur < 500 else None,
                  confianca=it.get("confianca") if it.get("confianca") in ("baixa", "media", "alta") else "baixa",
                  modelo=modelo[:40], fonte="estimativa da IA local", em=time.time())
        d.setdefault(k, {})["ia"] = ia
        n += 1
    gravar(paths.data / "play-dna.json", d)
    return n


def pesos(paths) -> dict:
    """O que o sistema aprendeu com você (§14): preferências iniciais + avaliações + motivos. Visível e editável."""
    p = perfil(paths)
    w = dict(PESOS_INICIAIS) if not p.get("pesos_manuais") else {}
    w.update(p.get("pesos_manuais") or {})
    d = dna(paths)
    for e in U.estados(paths).values():
        t = _norm(e.get("titulo", ""))
        ia = (d.get(t) or {}).get("ia")
        fator = {"adorei": 1.0, "gostei": 0.5, "nao_gostei": -1.0}.get(e.get("avaliacao"), 0.0)
        if e.get("estado") == "sem_interesse":
            fator = min(fator, -0.3)  # sem interesse pesa pouco: não é avaliação de quem jogou
        if ia and fator:
            for tr in TRACOS:
                w[tr] = w.get(tr, 0.0) + fator * (ia[tr] - 1.5) / 3
        for m in e.get("gostei", []):
            if m in MOTIVO_TRACO:
                w[MOTIVO_TRACO[m]] = w.get(MOTIVO_TRACO[m], 0.0) + 0.5
        for m in e.get("nao_gostei", []):
            if m in MOTIVO_TRACO:
                w[MOTIVO_TRACO[m]] = w.get(MOTIVO_TRACO[m], 0.0) - 0.5
    return {k: round(max(-3.0, min(3.0, v)), 2) for k, v in w.items()}


def afinidade(ia: dict | None, w: dict) -> tuple[float, str]:
    """Quanto o jogo combina com você e por quê (só com a estimativa da IA; sem ela, 0 e nada inventado)."""
    if not ia:
        return 0.0, ""
    contrib = {t: w.get(t, 0.0) * (ia.get(t, 0) - 1.5) for t in TRACOS}
    pts = sum(contrib.values())
    bons = [TRACOS[t] for t, v in sorted(contrib.items(), key=lambda kv: -kv[1]) if v > 0.4][:2]
    ruins = [TRACOS[t] for t, v in sorted(contrib.items(), key=lambda kv: kv[1]) if v < -0.4][:1]
    txt = ", ".join(bons)
    if ruins:
        txt += ("; " if txt else "") + "mas tem " + ruins[0]
    return round(pts, 2), txt


def _fileiras_dna(paths, no_deck: list[dict]) -> list[tuple[str, str, list[dict]]]:
    d = dna(paths)

    def ia_de(i):
        return (d.get(_norm(i["titulo"])) or {}).get("ia")
    regras = [
        ("ia-linear", "Lineares e com poucos puzzles", lambda a: a["linearidade"] >= 2 and a["puzzles"] <= 1),
        ("ia-espada", "Porradaria de espada", lambda a: a["espadas"] >= 2 and a["combate"] >= 2),
        ("ia-chefes", "Chefes marcantes", lambda a: a["chefes"] >= 2),
        ("ia-curtos", "Para zerar no fim de semana", lambda a: a.get("duracao_h") and a["duracao_h"] <= 12),
    ]
    out = []
    for fid, titulo, ok in regras:
        lst = [i for i in no_deck if ia_de(i) and ok(ia_de(i)) and i["estado"] != "zerado"]
        if len(lst) >= 3:
            out.append((fid, titulo, lst))
    return out


# ------------------------------------------------------------------------------------------------- o que jogar agora (§17)
def agora_sugestoes(paths, tempo: str = "", intencao: str = "", n: int = 8) -> dict:
    """Só o que dá para começar JÁ: instalado no Deck ou streaming do PC (nada que precise baixar).
    Cada sugestão diz por quê; gênero só conta quando veio do Wikidata (nunca chutado)."""
    est = U.estados(paths)
    gids = _gid_por_rom(paths)
    d = dna(paths)
    curto = tempo in ("15", "30")
    longo = tempo in ("tarde", "fds")
    out = []
    for x in U.biblioteca(paths):
        it = _item_lib(x, gids, est)
        if not it["gid"] or it["estado"] in ("zerado", "abandonado", "sem_interesse", "arquivado"):
            continue
        pts, motivos = 0.0, []
        if it["estado"] in ("jogando", "pausado") or (it["ultima"] and time.time() - it["ultima"] < 30 * 86400):
            pts += 5 if curto else 3
            motivos.append("você está jogando")
        if it["estado"] == "proximo":
            pts += 4
            motivos.append("é o seu próximo")
        elif it["estado"] in ("quero", "rejogar"):
            pts += 3
            motivos.append("está na sua lista")
        gr = grupos_de(d.get(_norm(it["titulo"])))
        if intencao == "nostalgia":
            if it["console"] in RETRO:
                pts += 4
                motivos.append(f"clássico de {_rotulo(it['console'])}")
        elif intencao and intencao != "qualquer":
            if intencao in gr:
                pts += 4
                motivos.append(f"{INTENCOES[intencao].lower()} (gênero no Wikidata)")
            elif gr:
                pts -= 2
        if curto and it["console"] in CURTOS:
            pts += 2
            motivos.append("salva rápido (save state)")
        if curto and it["console"] == "pc":
            pts -= 2  # acordar o PC e abrir o Sunshine leva uns minutos
        if curto and "historia" in gr:
            pts -= 1
        if longo and ("historia" in gr or it["estado"] in ("quero", "proximo")):
            pts += 2
        if not it["ultima"] and not motivos:
            pts += 0.5
            motivos.append("você nunca abriu")
        if pts > 0:
            it["info"] = "; ".join(motivos[:2]).capitalize()
            it["pts"] = pts
            out.append(it)
    random.Random(f"{tempo}{intencao}{time.strftime('%Y%j%H')}").shuffle(out)
    out.sort(key=lambda i: -i["pts"])
    return {"ok": True, "itens": _com_rotulo(out[:n]), "tempos": TEMPOS, "intencoes": INTENCOES,
            "aviso": None if d else "Ainda estou juntando os gêneros dos seus jogos (Wikidata); a intenção fica mais "
                                    "precisa a cada hora."}


# ------------------------------------------------------------------------------------------------- descoberta rápida (§16)
def _tem_cache(paths, console, genero) -> bool:
    from . import descobrir as D
    consulta = D._consulta(console, genero, 30)
    return (paths.state / "descobrir-cache" / (hashlib.sha1(consulta.encode()).hexdigest()[:16] + ".json")).exists()


def descobrir(paths, abrir=None, max_consultas: int = 0) -> dict:
    """Instantâneo: usa só o que já está no cache e pede o resto ao Wikidata em segundo plano (aquecer)."""
    r = _descobrir(paths, abrir, max_consultas)
    if abrir is None:
        _aquecer_em_segundo_plano(paths)
    return r


_AQUECENDO = {"em": 0.0}


def _aquecer_em_segundo_plano(paths) -> None:
    import threading
    if time.time() - _AQUECENDO["em"] < 600:
        return
    _AQUECENDO["em"] = time.time()
    threading.Thread(target=aquecer, args=(paths,), daemon=True).start()


def aquecer(paths, abrir=None) -> None:
    """Deixa prontas as consultas lentas (Wikidata) da descoberta e das recomendações. Roda fora do pedido."""
    try:
        _descobrir(paths, abrir, max_consultas=99)
        fileira(paths, "recomendados", abrir=abrir)
        fileira(paths, "porque_jogou", abrir=abrir)
        aquecer_fichas(paths, abrir=abrir)
    except Exception:  # noqa: BLE001, S110 — aquecer é conforto; o pedido já respondeu com o que havia
        pass


def aquecer_fichas(paths, n: int = 40, abrir=None) -> int:
    """Deixa sinopse e ficha guardadas para os jogos que você provavelmente vai abrir (primeiros de cada fileira e do
    Descobrir): abrir um jogo deixa de esperar Wikipédia/Wikidata (4 s -> instantâneo)."""
    h = home(paths)
    candidatos = []
    for f in h["fileiras"]:
        candidatos += f["itens"][:8]
    candidatos += _descobrir(paths, abrir, 0)["itens"][:12]
    feitos = 0
    for x in candidatos:
        if feitos >= n:
            break
        if jogo(paths, x["ref"], x["titulo"], x.get("console"), com_rede=False)["completo"]:
            continue
        try:
            jogo(paths, x["ref"], x["titulo"], x.get("console"), abrir=abrir)
        except Exception:  # noqa: BLE001, S112 — um jogo sem ficha não impede os outros
            continue
        feitos += 1
    return feitos


def _descobrir(paths, abrir=None, max_consultas: int = 0) -> dict:
    """Pilha de jogos que você não tem e ainda não julgou, dos mais bem avaliados do seu perfil e consoles.
    Usa o cache da descoberta (7 dias); no máximo max_consultas novas ao Wikidata por chamada."""
    from . import descobrir as D
    p = perfil(paths)
    bib = U.biblioteca(paths)
    est = U.estados(paths)
    julgados = {_norm(x["titulo"]) for x in bib if est.get(x["chave"], {}).get("estado")}
    tem = {_norm(x["titulo"]) for x in bib if x["aparelhos"]}
    consultas = [(c, D.GENEROS.get(V._norm(g))) for g in p["generos"][:3] for c in ("ps2", "psp", "gc", "psx")]
    consultas += [(c, None) for c in ("ps2", "psp", "snes", "gba", "nds", "n64", "gc", "psx")]
    novas = 0
    pilha, vistos = [], set()
    for c, gen in consultas:
        em_cache = _tem_cache(paths, c, gen)
        if not em_cache and novas >= max_consultas:
            continue
        try:
            js = D.melhores(paths, c, gen, limite=30, abrir=abrir)
        except OSError:
            js = []
        if not em_cache:
            novas += 1
        for j in js:
            k = _norm(j["nome"])
            if k in vistos or k in julgados or k in tem:
                continue
            vistos.add(k)
            pilha.append({"ref": f"busca:{j['nome']} {c}", "titulo": j["nome"], "console": c,
                          "info": " · ".join(x for x in (f"Nota {j['nota']}" if j.get("nota") else "",
                                                         str(j.get("ano") or "")) if x),
                          "motivo": f"Porque você gosta de {gen[0]}" if gen else f"Entre os melhores do {_rotulo(c)}"})
    random.Random(time.strftime("%Y%j")).shuffle(pilha)
    return {"ok": True, "itens": _com_rotulo(pilha[:60])}


# ------------------------------------------------------------------------------------------------- franquia e parecidos (§18)
def relacionados(paths, titulo: str, tipo: str, abrir=None) -> dict:
    from . import descobrir as D
    nome = V.nome_bonito(titulo)
    if tipo == "franquia":
        _, js = D.franquia(paths, nome, abrir=abrir)
        itens = _de_descoberta(paths, [dict(j, nota=None) for j in js], None)
        return {"ok": True, "titulo": "Da mesma franquia (ordem de lançamento)", "itens": _com_rotulo(itens)}
    if tipo == "versoes":  # §19 comparador: em que plataformas saiu, nota de cada uma e onde roda nos seus aparelhos
        _, vs = D.versoes(paths, nome, abrir=abrir)
        linhas = [{"console": v["console"], "console_nome": _rotulo(v["console"]), "nota": v.get("nota"),
                   "roda": onde_roda(v["console"])["rotulo"]} for v in vs]
        linhas.sort(key=lambda v: -(v["nota"] or 0))
        return {"ok": True, "titulo": "Versões por plataforma", "linhas": linhas, "itens": [],
                "fonte": "Wikidata (nota do Metacritic de cada versão, quando existe)"}
    _, js = D.parecidos(paths, nome, abrir=abrir)
    return {"ok": True, "titulo": "Parecidos", "itens": _com_rotulo(_de_descoberta(paths, js, None, lambda j: j.get("motivo", "")))}


# ------------------------------------------------------------------------------------------------- trailer (§21)
def trailer(paths, titulo: str, abrir=None, agora: float | None = None) -> dict:
    """Trailer OFICIAL da loja da Steam (muitos jogos de console também saíram no PC). Só com nome quase igual; sem
    trailer oficial, nada. Nunca toca sozinho; com jogo aberto, não entrega (não pesa no jogo). Cache de 30 dias."""
    import difflib

    from .ops import game_running
    if game_running():
        return {"ok": False, "erro": "Feche o jogo para ver o trailer."}
    agora = agora or time.time()
    arq = V._cache(paths, "trailer|" + _norm(titulo))
    try:
        c = json.loads(arq.read_text("utf-8"))
        if agora - c["em"] < V.CACHE_S:
            return c["r"]
    except (OSError, ValueError, KeyError):
        pass
    r = {"ok": True, "url": None}
    try:
        busca = json.loads(V._get("https://store.steampowered.com/api/storesearch/?" + urllib.parse.urlencode(
            {"term": V.nome_bonito(titulo), "cc": "br", "l": "portuguese"}), abrir))
        alvo = _norm(titulo)
        melhor = max(busca.get("items", []), key=lambda i: difflib.SequenceMatcher(None, _norm(i["name"]), alvo).ratio(),
                     default=None)
        if melhor and difflib.SequenceMatcher(None, _norm(melhor["name"]), alvo).ratio() >= 0.8:
            det = json.loads(V._get(f"https://store.steampowered.com/api/appdetails?appids={melhor['id']}&l=portuguese", abrir))
            filmes = (det.get(str(melhor["id"]), {}).get("data") or {}).get("movies") or []
            if filmes:
                f = filmes[0]
                url = (f.get("mp4") or {}).get("480") or (f.get("webm") or {}).get("480") or f.get("hls_h264")
                if url:
                    r = {"ok": True, "url": url, "nome": f.get("name"), "fonte": f"loja da Steam ({melhor['name']})"}
    except (OSError, ValueError, KeyError):
        return {"ok": False, "erro": "A loja da Steam não respondeu agora."}
    arq.write_text(json.dumps({"em": agora, "r": r}, ensure_ascii=False), "utf-8")
    return r


# ------------------------------------------------------------------------------------------------- atalho na Steam
FIREFOX_PREFS = {  # perfil só do Commander Play: sem boas-vindas, sem telemetria, sem restaurar abas, controle ligado
    "browser.aboutwelcome.enabled": False, "browser.shell.checkDefaultBrowser": False,
    "browser.startup.homepage_override.mstone": "ignore", "startup.homepage_welcome_url": "",
    "datareporting.policy.dataSubmissionEnabled": False, "toolkit.telemetry.reportingpolicy.firstRun": False,
    "toolkit.telemetry.enabled": False, "datareporting.healthreport.uploadEnabled": False,
    "browser.sessionstore.resume_from_crash": False, "browser.sessionstore.max_resumed_crashes": 0,
    "browser.tabs.warnOnClose": False, "dom.gamepad.enabled": True, "full-screen-api.warning.timeout": 0,
    "app.update.auto": False, "signon.rememberSignons": False, "ui.systemUsesDarkTheme": 1,
    "media.autoplay.default": 1, "browser.translations.automaticallyPopup": False,
}
LANCADOR = "commander-play"
NOME_ATALHO = "Commander Play"
LAYOUT_STEAM = "controller_neptune_webbrowser.vdf"
MARCA_LAYOUT = "// Deck Commander Play Steam Input\n"


def script_lancador(raiz: Path, porta: int) -> str:
    prefs = "\n".join(f"user_pref({json.dumps(k)}, {json.dumps(v)});" for k, v in FIREFOX_PREFS.items())
    return f"""#!/bin/bash
# Commander Play: abre a vitrine em tela cheia (Firefox em quiosque, perfil só dele). Gerado por dc/play.py.
P="$HOME/.var/app/org.mozilla.firefox/dc-commander-play"
mkdir -p "$P"
cat > "$P/user.js" <<'PREFS'
{prefs}
PREFS
# a API sobe com o Deck; se acabou de ligar, espera até 20 s por ela
for i in $(seq 1 20); do curl -s -o /dev/null http://127.0.0.1:{porta}/v1/saude && break; sleep 1; done
exec /usr/bin/flatpak run org.mozilla.firefox --no-remote --profile "$P" --kiosk "http://127.0.0.1:{porta}/play/"
"""


# arte do atalho na Steam (pedido 29/11: artes feitas no ChatGPT) -> nomes que a Steam lê em userdata/<id>/config/grid
ARTE_DIR = Path(__file__).resolve().parent / "play" / "arte"
ARTE_GRID = {"capa.jpg": "{a}p.jpg", "larga.jpg": "{a}.jpg", "fundo.jpg": "{a}_hero.jpg", "logo.png": "{a}_logo.png",
             "icone.png": "{a}_icon.png"}


def aplicar_arte(paths, home: Path | None = None) -> int:
    """Copia as artes do Commander Play para a pasta de capas da Steam de cada conta do Deck. Devolve quantos
    arquivos gravou (0 se o atalho ainda não existe). A Steam mostra na próxima vez que recarregar a biblioteca."""
    from . import plugin_bridge
    home = home or Path.home()
    try:
        appid = json.loads(plugin_bridge.done_path(paths).read_text("utf-8")).get(LANCADOR, {}).get("appid")
    except (OSError, ValueError):
        appid = None
    if not appid:
        return 0
    n = 0
    for conta in (home / ".local/share/Steam/userdata").glob("*/config"):
        grid = conta / "grid"
        grid.mkdir(exist_ok=True)
        for origem, nome in ARTE_GRID.items():
            src, dst = ARTE_DIR / origem, grid / nome.format(a=appid)
            if src.is_file() and (not dst.is_file() or dst.read_bytes() != src.read_bytes()):
                dst.write_bytes(src.read_bytes())
                n += 1
    return n


def instalar_layout_controle(home: Path) -> list[str]:
    """Dá ao atalho o layout Web Browser da Steam Input.

    Sem uma entrada por jogo, o Steam Deck herdava o template FPS; Firefox
    recebia mouse/analógico em vez de setas e confirmação. O template próprio
    da Steam já fornece setas e Enter. Só criamos o layout quando ele ainda
    não existe, preservando qualquer ajuste posterior do dono.
    """
    steam = home / ".local/share/Steam"
    modelo = steam / "controller_base/templates" / LAYOUT_STEAM
    try:
        texto_modelo = modelo.read_text("utf-8-sig")
    except OSError:
        return []
    # No Play, B é voltar da página, não o botão "voltar" do histórico do Firefox.
    texto_modelo = _layout_controle(texto_modelo)
    layout_novo = MARCA_LAYOUT + texto_modelo
    contas = [p.name for p in (steam / "userdata").glob("*") if p.name.isdigit()]
    feitos = []
    for conta in contas:
        base = steam / "steamapps/common/Steam Controller Configs" / conta / "config"
        configset = base / "configset_controller_neptune.vdf"
        if not configset.exists():
            continue
        destino = base / NOME_ATALHO.lower() / "controller_neptune.vdf"
        if destino.exists():
            atual = destino.read_text("utf-8", "replace")
            if atual == layout_novo:
                continue
            # Arquivos sem a marca podem ter sido personalizados pelo dono.
            # A versão anterior criada por nós ainda não tinha a marca, mas é
            # identificável pelo B em Escape e pode receber esta migração.
            nosso_anterior = '"key_press ESCAPE, ◀️"' in atual and '"left_bumper"' in atual
            if not atual.startswith(MARCA_LAYOUT) and not nosso_anterior:
                continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(layout_novo, "utf-8")
        try:
            from . import vdf
            dados = vdf.load_text(configset.read_text("utf-8"))
            controle = dados.setdefault("controller_config", {})
            controle[NOME_ATALHO.lower()] = {"autosave": "1"}
            configset.write_text(vdf.dump_text(dados), "utf-8")
        except (OSError, ValueError):
            destino.unlink(missing_ok=True)
            continue
        feitos.append(conta)
    return feitos


def _trocar_binding_de_entrada(texto: str, entrada: str, antes: str, depois: str) -> str:
    """Troca um binding somente na entrada Steam Input indicada, não no template inteiro."""
    padrao = rf'("{re.escape(entrada)}"\s*\{{.*?"binding"\s*"?){re.escape(antes)}'
    return re.sub(padrao, lambda m: m.group(1) + depois, texto, count=1, flags=re.DOTALL)


def _trocar_binding_de_grupo(texto: str, grupo: int, antes: str, depois: str) -> str:
    padrao = rf'("id"\s*"{grupo}".*?"binding"\s*"?){re.escape(antes)}'
    return re.sub(padrao, lambda m: m.group(1) + depois, texto, count=1, flags=re.DOTALL)


def _layout_controle(texto: str) -> str:
    """Adapta o modelo Web Browser às ações declaradas pelo Commander Play."""
    # B fecha a página; L1/R1 trocam abas. O template de navegador trata os
    # três como histórico, o que deixa os ombros sem efeito dentro do Play.
    texto = _trocar_binding_de_entrada(texto, "button_b", "mouse_button BACK, ◀️", "key_press ESCAPE, ◀️")
    texto = _trocar_binding_de_entrada(texto, "left_bumper", "mouse_button BACK, ◀️", "key_press PAGE_UP")
    texto = _trocar_binding_de_entrada(texto, "right_bumper", "mouse_button FORWARD, ▶️", "key_press PAGE_DOWN")
    # L2/R2 não são ações do Play. Não devem acionar os cliques esquerdo e
    # direito que o modelo Web Browser associa aos gatilhos.
    texto = _trocar_binding_de_grupo(texto, 4, "mouse_button RIGHT", "key_press F24")
    return _trocar_binding_de_grupo(texto, 5, "mouse_button LEFT", "key_press F24")


def instalar_atalho(paths, linhas: list[str], home: Path | None = None) -> Path:
    """Escreve o lançador e pede ao plugin do Decky o atalho "Commander Play" na Steam (uma vez)."""
    from . import api, plugin_bridge
    home = home or Path.home()
    alvo = home / ".local/share/deck-commander/bin" / LANCADOR
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(script_lancador(Path(__file__).resolve().parents[1], api.PORTA), "utf-8")
    alvo.chmod(0o755)
    if instalar_layout_controle(home):
        linhas.append("Commander Play: layout Steam Input de navegação instalado")
    if LANCADOR in plugin_bridge.known(paths) or LANCADOR in plugin_bridge.pending(paths):
        linhas.append("Commander Play: lançador atualizado")
        if aplicar_arte(paths, home):
            linhas.append("Commander Play: artes aplicadas na Steam")
        return alvo
    n = plugin_bridge.enqueue(paths, [{"AppName": NOME_ATALHO, "exe": f'"{alvo}"', "StartDir": f'"{alvo.parent}/"',
                                       "LaunchOptions": LANCADOR}], with_art=False)
    linhas.append("Commander Play: atalho pedido ao plugin da Steam" if n else "Commander Play: atalho já na fila")
    return alvo


def main(argv: list[str]) -> int:
    from .paths import get_paths
    paths = get_paths().ensure()
    if argv[:1] == ["dna-pendentes"]:
        print(json.dumps(dna_pendentes(paths, int(argv[1]) if len(argv) > 1 else 12), ensure_ascii=False))
        return 0
    if argv[:1] == ["dna-receber"] and len(argv) >= 3:
        print(dna_receber(paths, json.loads(Path(argv[1]).read_text("utf-8")), argv[2]))
        return 0
    if argv[:1] == ["instalar"]:
        linhas: list[str] = []
        instalar_atalho(paths, linhas)
        print("\n".join(linhas))
        return 0
    print(json.dumps(home(paths), ensure_ascii=False)[:2000])
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
