"""COMMANDER — BIBLIOTECAS E FONTES (pedido 12/12, itens 3, 6, 9, 10 e 12).

Cada biblioteca é cadastrada pelo dono no painel (data/bibliotecas.json). Nada de lista fixa de fontes no código: aqui
só existem os TIPOS de adaptador e o que cada um realmente sabe fazer (capacidades).

Telegram: só conversas cadastradas; o processo dc.telegram_fontes (venv, Telethon/MTProto) nunca lista diálogos.
Interpretação das respostas: regras do formato da biblioteca (regex/rótulos), deterministas, com prévia antes de salvar.
Popularidade (rankings) fica separada da disponibilidade de arquivo: ranking não é fonte de download.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path

from .arquivo_json import gravar, ler

# tipo -> capacidades reais (o painel mostra; a pesquisa só usa o que existe)
TIPOS = {
    "telegram": {"nome": "Conversa do Telegram", "pesquisa": True, "metadados": True, "capas": True, "rankings": True,
                 "disponibilidade": True, "idiomas": False, "transferencia": False, "instalacao": False},
    "pasta": {"nome": "Pasta local do Deck", "pesquisa": True, "metadados": False, "capas": False, "rankings": False,
              "disponibilidade": True, "idiomas": False, "transferencia": True, "instalacao": True},
    "pc": {"nome": "Pasta do PC (agente)", "pesquisa": True, "metadados": False, "capas": False, "rankings": False,
           "disponibilidade": True, "idiomas": False, "transferencia": True, "instalacao": True},
    "equipamento": {"nome": "Equipamento (SSH/SFTP/ADB, NAS, servidor)", "pesquisa": True, "metadados": False,
                    "capas": False, "rankings": False, "disponibilidade": True, "idiomas": False, "transferencia": True,
                    "instalacao": True},
    "catalogo_json": {"nome": "Catálogo JSON/CSV/XML (arquivo ou URL)", "pesquisa": True, "metadados": True,
                      "capas": True, "rankings": False, "disponibilidade": True, "idiomas": True, "transferencia": False,
                      "instalacao": False},
    "homebrew": {"nome": "Catálogo verificado do Commander (homebrew/livre)", "pesquisa": True, "metadados": False,
                 "capas": False, "rankings": False, "disponibilidade": True, "idiomas": False, "transferencia": True,
                 "instalacao": True},
    "loja": {"nome": "Loja oficial (Steam, GOG, Epic, itch.io)", "pesquisa": True, "metadados": False, "capas": False,
             "rankings": False, "disponibilidade": False, "idiomas": False, "transferencia": False, "instalacao": False},
}
LOJAS = {"steam": "https://store.steampowered.com/search/?term={q}", "gog": "https://www.gog.com/en/games?query={q}",
         "epic": "https://store.epicgames.com/pt-BR/browse?q={q}", "itch": "https://itch.io/search?q={q}"}
CAMPOS = ("nome", "icone", "plataforma", "plataformas", "tipo", "conversa", "link", "metodo", "comando_pesquisa",
          "comando_cover", "formato", "rankings", "idiomas", "prioridade", "ativa", "caminho", "dispositivo", "url", "loja")
FORMATO_PADRAO = {  # o assistente mostra a prévia com isto; o dono ajusta
    "um_por_mensagem": True,          # cada mensagem = um jogo (senão: uma linha por jogo)
    "titulo": r"^\s*(?:🎮\s*)?(?P<titulo>[^\n]+)",  # primeira linha
    "ignorar": r"(?i)nenhum resultado|not found|aguarde|searching",
    "campos": {"tamanho": r"(?i)(?:tamanho|size)\s*[:=]\s*(?P<v>[\d.,]+\s*[KMGT]?B)",
               "regiao": r"(?i)(?:regi[aã]o|region)\s*[:=]\s*(?P<v>[^\n]+)",
               "idioma": r"(?i)(?:idioma|language)s?\s*[:=]\s*(?P<v>[^\n]+)",
               "versao": r"(?i)(?:vers[aã]o|version)\s*[:=]\s*(?P<v>[^\n]+)"},
    "botao_download": r"(?i)download|baixar",
    "botao_cover": r"(?i)cover|capa|info",
    "cover_campos": {"sinopse": r"(?is)(?:sinopse|descri[cç][aã]o|description|about)\s*[:\n]\s*(?P<v>.+)",
                     "ano": r"(?P<v>\b(?:19[7-9]\d|20[0-4]\d)\b)",
                     "genero": r"(?i)(?:g[eê]nero|genre)s?\s*[:=]\s*(?P<v>[^\n]+)",
                     "desenvolvedora": r"(?i)(?:desenvolvedora|developer)\s*[:=]\s*(?P<v>[^\n]+)",
                     "publicadora": r"(?i)(?:publicadora|publisher)\s*[:=]\s*(?P<v>[^\n]+)"},
    "ranking_mensagem": r"(?i)\btop\s*15\b|mais baixados|most downloaded",
    "ranking_linha": r"^\s*(?P<pos>\d{1,2})\s*[.)\-–]\s*(?P<titulo>.+?)\s*$",
    "espera_s": 20, "silencio_s": 4,
    # Formato "lista com comandos" (bibliotecas Torrent Library, 12/12): várias entradas por mensagem,
    #   "Título, edição [7.95 GB]\n/download1728 /cover1728". Quando a entrada casa, vale ela (sem IA, sem chute).
    #   Variação real (NDS/3DS Library, 13/12): sem "[tamanho]" e com "/rate150" no lugar do /cover.
    #   Variação real (NSW Torrent Library, 13/12): "Título\nTamanho: 2.66 GB\nDownload: /download411 /cover411".
    "entrada": r"(?m)^(?:(?P<pos>\d{1,2})\.\s+)?(?P<titulo>[^\n]+?)\s*(?:\[(?P<tamanho>[\d.,]+\s*[KMGT]?B)\])?[ \t]*\n"
               r"(?:[ \t]*(?:Tamanho|Size)[ \t]*:[ \t]*(?P<tamanho2>[\d.,]+\s*[KMGT]?B)[ \t]*\n)?"
               r"\s*(?:Download[ \t]*:[ \t]*)?(?P<cmd_download>/download\d+)(?:\s+(?P<cmd_cover>/cover\d+)|[ \t]+/[a-z]+\d+)?",
    "total": r"(?i)(?:encontrados|found)(?: para voc[eê]| for you)?\D{0,4}(?P<v>\d+)",
    "cover_idiomas": r"(?i)(?:idiomas?|languages?|tradu[cç][aãõo]+e?s?)\s*[:\-]\s*(?P<v>[^\n]+)",
    "cover_avaliacao": r"(?i)(?:avalia[cç][aã]o|rating|nota)\s*[:\-]?\s*(?P<v>[\d.,]+(?:\s*/\s*\d+)?)",
}
_ENTRADA_12_12 = (r"(?m)^(?:(?P<pos>\d{1,2})\.\s+)?(?P<titulo>[^\n]+?)\s*\[(?P<tamanho>[\d.,]+\s*[KMGT]?B)\]\s*\n"
                  r"\s*(?P<cmd_download>/download\d+)\s+(?P<cmd_cover>/cover\d+)")
_ENTRADA_13_12 = (r"(?m)^(?:(?P<pos>\d{1,2})\.\s+)?(?P<titulo>[^\n]+?)\s*(?:\[(?P<tamanho>[\d.,]+\s*[KMGT]?B)\])?[ \t]*\n"
                  r"\s*(?P<cmd_download>/download\d+)(?:\s+(?P<cmd_cover>/cover\d+)|[ \t]+/[a-z]+\d+)?")
_TOTAIS_ANTIGOS = {r"(?i)(?:encontrados|found)\D{0,4}(?P<v>\d+)"}
_ENTRADAS_ANTIGAS = {_ENTRADA_12_12, _ENTRADA_13_12,
                     _ENTRADA_12_12.replace(r"(?P<titulo>[^\n]+?)", r"(?P<titulo>[^\n\[]+?)", 1)}


def _formato_efetivo(formato: dict | None) -> dict:
    f = {**FORMATO_PADRAO, **(formato or {})}
    if f.get("entrada") in _ENTRADAS_ANTIGAS:  # bibliotecas salvas com um padrão anterior ganham o atual
        f["entrada"] = FORMATO_PADRAO["entrada"]
    if f.get("total") in _TOTAIS_ANTIGOS:
        f["total"] = FORMATO_PADRAO["total"]
    return f


_TRAVAS: dict[str, threading.Lock] = {}  # uma pesquisa por conversa por vez: respostas não se misturam


def _arq(paths) -> Path:
    return paths.data / "bibliotecas.json"


def _hist(paths) -> Path:
    return paths.data / "bibliotecas-historico.jsonl"


def listar(paths) -> list[dict]:
    libs = ler(_arq(paths), {}).get("bibliotecas", [])
    for b in libs:
        b["capacidades"] = TIPOS.get(b.get("tipo"), {})
    return sorted(libs, key=lambda b: (-int(b.get("prioridade") or 0), b.get("nome", "")))


def obter(paths, bid: str) -> dict | None:
    return next((b for b in listar(paths) if b["id"] == bid), None)


def _registrar(paths, bid: str, evento: str, **extra) -> None:
    linha = {"ts": time.time(), "biblioteca": bid, "evento": evento, **extra}
    with _hist(paths).open("a", encoding="utf-8") as f:
        f.write(json.dumps(linha, ensure_ascii=False) + "\n")


def historico(paths, bid: str | None = None, n: int = 60) -> list[dict]:
    try:
        linhas = _hist(paths).read_text("utf-8").splitlines()[-2000:]
    except OSError:
        return []
    out = [json.loads(x) for x in linhas if x.strip()]
    return [x for x in out if not bid or x.get("biblioteca") == bid][-n:][::-1]


def _limpar(dados: dict) -> dict:
    out = {k: dados[k] for k in CAMPOS if k in dados}
    if "tipo" in out and out["tipo"] not in TIPOS:
        raise ValueError("tipo de biblioteca desconhecido: " + ", ".join(TIPOS))
    if "conversa" in out:
        c = str(out["conversa"] or "").strip()
        c = re.sub(r"^(https?://)?t\.me/", "", c).lstrip("@")
        if c and not re.fullmatch(r"[A-Za-z0-9_]{4,64}|-?\d{5,20}", c):
            raise ValueError("conversa: @username ou id numérico (não listo suas conversas: você informa)")
        out["conversa"] = c
    if "formato" in out:
        f = out["formato"] if isinstance(out["formato"], dict) else json.loads(out["formato"] or "{}")
        for k, v in list(f.items()) + [(f"{k}.{kk}", vv) for k, v in f.items() if isinstance(v, dict) for kk, vv in v.items()]:
            if isinstance(v, str) and k not in ("titulo_fixo",):
                try:
                    re.compile(v)
                except re.error as e:
                    raise ValueError(f"regra {k}: expressão inválida ({e})")
        out["formato"] = f
    for k in ("plataformas", "idiomas"):
        if k in out and isinstance(out[k], str):
            out[k] = [x.strip() for x in out[k].split(",") if x.strip()]
    if "prioridade" in out:
        out["prioridade"] = int(out["prioridade"] or 0)
    if "ativa" in out:
        out["ativa"] = bool(out["ativa"])
    for k in ("nome", "icone", "link", "metodo", "comando_pesquisa", "comando_cover", "caminho", "url", "loja", "plataforma"):
        if k in out:
            out[k] = str(out[k] or "").strip()[:300]
    return out


def salvar(paths, dados: dict, bid: str | None = None) -> dict:
    reg = ler(_arq(paths), {"bibliotecas": []})
    libs = reg.setdefault("bibliotecas", [])
    limpo = _limpar(dados)
    atual = next((b for b in libs if b["id"] == bid), None) if bid else None
    if atual is None:
        if not limpo.get("nome") or not limpo.get("tipo"):
            raise ValueError("informe nome e tipo da biblioteca")
        atual = {"id": uuid.uuid4().hex[:10], "criada": time.time(), "ativa": True, "prioridade": 0,
                 "estado": "não testada", "formato": dict(FORMATO_PADRAO) if limpo["tipo"] == "telegram" else {}}
        libs.append(atual)
    if limpo.get("plataforma"):
        from . import plataformas as P
        if not P.obter(paths, limpo["plataforma"]):
            raise ValueError("plataforma não cadastrada: crie em ADICIONAR PLATAFORMA")
    if "formato" in limpo:
        limpo["formato"] = {**FORMATO_PADRAO, **limpo["formato"]} if (limpo.get("tipo") or atual.get("tipo")) == "telegram" \
            else limpo["formato"]
    atual.update(limpo, atualizada=time.time())
    gravar(_arq(paths), reg)
    _registrar(paths, atual["id"], "salva")
    return obter(paths, atual["id"])


def remover(paths, bid: str) -> bool:
    reg = ler(_arq(paths), {"bibliotecas": []})
    antes = len(reg["bibliotecas"])
    reg["bibliotecas"] = [b for b in reg["bibliotecas"] if b["id"] != bid]
    gravar(_arq(paths), reg)
    if antes != len(reg["bibliotecas"]):
        _registrar(paths, bid, "removida")
    return antes != len(reg["bibliotecas"])


def exportar(paths) -> dict:
    """Sem credenciais: a sessão/API do Telegram ficam em secrets/ e nunca entram aqui."""
    from . import plataformas as P
    return {"versao": 1, "exportado": time.time(), "bibliotecas": [{k: b.get(k) for k in CAMPOS if k in b}
                                                                    for b in listar(paths)],
            "plataformas": ler(P._arq(paths), {})}


def importar(paths, dados: dict) -> dict:
    from . import plataformas as P
    n_b = n_p = 0
    for cid, p in (dados.get("plataformas") or {}).items():
        if not p.get("removida"):
            P.salvar(paths, cid, p)
            n_p += 1
    existentes = {(b.get("tipo"), b.get("conversa") or b.get("caminho") or b.get("url"), b.get("nome")) for b in listar(paths)}
    for b in dados.get("bibliotecas") or []:
        if (b.get("tipo"), b.get("conversa") or b.get("caminho") or b.get("url"), b.get("nome")) in existentes:
            continue
        salvar(paths, b)
        n_b += 1
    return {"bibliotecas": n_b, "plataformas": n_p}


# ------------------------------------------------------------------------------- interpretação (determinista)
def _texto_msg(m: dict) -> str:
    return str(m.get("texto") or "")


def interpretar(msgs: list[dict], formato: dict, plataforma: str | None = None) -> list[dict]:
    """Mensagens da conversa (texto, botões, foto, id, editada) -> jogos. Mesmo resultado para a mesma entrada."""
    f = _formato_efetivo(formato)
    ign = re.compile(f["ignorar"]) if f.get("ignorar") else None
    rt = re.compile(f["titulo"], re.M)
    bd = re.compile(f["botao_download"]) if f.get("botao_download") else None
    bc = re.compile(f["botao_cover"]) if f.get("botao_cover") else None
    por_id = {}
    for m in msgs:  # mensagem editada substitui a original (mesmo id)
        por_id[m.get("id")] = m
    out = []
    ent = re.compile(f["entrada"]) if f.get("entrada") else None
    for m in sorted(por_id.values(), key=lambda m: m.get("id") or 0):
        texto = _texto_msg(m)
        if not texto.strip() or (ign and ign.search(texto)):
            continue
        achados = list(ent.finditer(texto)) if ent else []
        if achados:  # lista estruturada: cada entrada carrega seus próprios comandos (associação nunca se perde)
            for a in achados:
                g = a.groupdict()
                titulo = (g.get("titulo") or "").strip(" *_`-•")
                base, _, edicao = titulo.partition(", ")
                out.append({k: v for k, v in {"titulo": titulo[:200], "titulo_base": base.strip()[:200], "edicao": edicao.strip()[:120] or None,
                            "tamanho": g.get("tamanho") or g.get("tamanho2"), "cmd_download": g.get("cmd_download"), "cmd_cover": g.get("cmd_cover"),
                            "id_fonte": re.sub(r"\D", "", g.get("cmd_download") or "") or None,
                            "plataforma": g.get("plataforma") or plataforma,  # acervo de várias plataformas: vem na linha
                            "msg_id": m.get("id"), "foto": False}.items() if v is not None or k == "plataforma"})
            continue
        if ent and re.search(r"(?i)(?:(?:torrents?|jogos)\s+encontrados|(?:torrents?|games)\s+found)", texto):
            continue  # cabeçalho sem entradas reconhecidas não é um jogo
        blocos = [texto] if f.get("um_por_mensagem", True) else [ln for ln in texto.splitlines() if ln.strip()]
        for bloco in blocos:
            mt = rt.search(bloco)
            if not mt:
                continue
            titulo = (mt.groupdict().get("titulo") or mt.group(0)).strip(" *_`-•")
            if not titulo:
                continue
            item = {"titulo": titulo[:200], "plataforma": plataforma, "msg_id": m.get("id"), "foto": bool(m.get("foto"))}
            for campo, rx in (f.get("campos") or {}).items():
                mc = re.search(rx, bloco)
                if mc:
                    item[campo] = (mc.groupdict().get("v") or mc.group(0)).strip()[:120]
            botoes = m.get("botoes") or []
            for i, b in enumerate(botoes):
                rot = str(b.get("texto") or "")
                if bd and bd.search(rot) and "botao_download" not in item:
                    item["botao_download"] = i
                if bc and bc.search(rot) and "botao_cover" not in item:
                    item["botao_cover"] = i
            for cmd in re.findall(r"(/\w+)", bloco):  # comandos textuais (/download_123, /cover_123)
                if bd and bd.search(cmd) and "cmd_download" not in item:
                    item["cmd_download"] = cmd
                if bc and bc.search(cmd) and "cmd_cover" not in item:
                    item["cmd_cover"] = cmd
            out.append(item)
    return out


def interpretar_cover(msgs: list[dict], formato: dict) -> dict:
    f = _formato_efetivo(formato)
    texto = "\n".join(_texto_msg(m) for m in msgs)
    out = {"texto_bruto": texto[:3000], "foto": next((m.get("foto") for m in msgs if m.get("foto")), None)}
    for campo, rx in list((f.get("cover_campos") or {}).items()) + [("idiomas", f.get("cover_idiomas")), ("avaliacao", f.get("cover_avaliacao"))]:
        mc = re.search(rx, texto) if rx else None
        if mc:
            out[campo] = (mc.groupdict().get("v") or mc.group(0)).strip()[:1500]
    if out.get("idiomas"):
        il = out["idiomas"].lower()
        out["pt_br"] = bool(re.search(r"portugu[eê]s\s*\(?bra|pt[-_ ]?br|brazil|brasil", il))
        out["pt_pt"] = bool(re.search(r"portugu[eê]s|portuguese|\bpt\b", il)) and not out["pt_br"]
    return out


def interpretar_ranking(texto: str, formato: dict) -> list[dict]:
    f = _formato_efetivo(formato)
    if not re.search(f["ranking_mensagem"], texto or ""):
        return []
    if f.get("entrada"):
        ach = [a.groupdict() for a in re.finditer(f["entrada"], texto) if a.group("pos")]
        if ach:
            periodo = "mes" if re.search(r"(?i)\bm[eê]s\b|month", texto) else "semana"
            return [{"pos": int(a["pos"]), "titulo": a["titulo"].strip()[:200], "tamanho": a.get("tamanho"),
                     "id_fonte": re.sub(r"\D", "", a.get("cmd_download") or "") or None, "periodo": periodo} for a in ach][:50]
    rl = re.compile(f["ranking_linha"])
    out = []
    for ln in (texto or "").splitlines():
        m = rl.match(ln)
        if m:
            out.append({"pos": int(m.group("pos")), "titulo": m.group("titulo").strip(" *_`")[:200]})
    return sorted(out, key=lambda x: x["pos"])[:50]


def previa(paths, dados: dict) -> dict:
    """Assistente: testa o formato contra mensagens coladas/recebidas antes de salvar."""
    f = {**FORMATO_PADRAO, **(dados.get("formato") or {})}
    msgs = dados.get("mensagens")
    if not msgs and dados.get("texto"):
        msgs = [{"id": i + 1, "texto": t} for i, t in enumerate(re.split(r"\n-{3,}\n", dados["texto"]))]
    return {"jogos": interpretar(msgs or [], f, dados.get("plataforma")),
            "cover": interpretar_cover(msgs or [], f) if dados.get("cover") else None,
            "ranking": interpretar_ranking("\n".join(_texto_msg(m) for m in msgs or []), f)}


# ------------------------------------------------------------------------------- Telegram (processo separado)
VENV_PY = Path.home() / ".local/share/deck-commander/venv/bin/python"


def telegram(paths, op: str, dados: dict | None = None, timeout: int = 90, espera_sessao: float = 90) -> dict:
    """Roda dc.telegram_fontes no venv (Telethon). JSON entra pelo stdin e sai pelo stdout; credenciais ficam em secrets.

    A sessão do Telegram é um arquivo SQLite: dois processos ao mesmo tempo davam "database is locked" (13/12, 7 de 10
    bots falhando numa pesquisa). Uma trava entre processos (bot, API, painel) deixa um usar a sessão por vez; a
    pesquisa em várias bibliotecas vai num lote só (pesquisar_varias)."""
    from .lock import LockTimeout, OperationLock
    from . import telegram_servico as TS
    servico = _usar_servico()
    if servico and op not in TS._admin():  # caminho normal: sessão persistente (dc/telegram_servico.py)
        r = TS.pedir(paths, op, dados, timeout)
        if r is not None:
            return r
    elif servico:
        TS.parar(paths)  # autenticação: libera a sessão para o processo dedicado
    try:
        with OperationLock(Path(paths.state) / "telegram-sessao.lock", "tg-sessao", "telegram", timeout=espera_sessao):
            return _telegram_processo(op, dados, timeout)
    except LockTimeout:
        if servico and op not in TS._admin():
            r = TS.pedir(paths, op, dados, timeout)  # o serviço pegou a sessão enquanto esperávamos
            if r is not None:
                return r
        return {"ok": False, "ocupado": True, "erro": "o Telegram está ocupado com outra consulta; tente de novo"}


def _usar_servico() -> bool:
    import os
    return (os.name == "posix" and VENV_PY.exists() and os.environ.get("DC_TELEGRAM_SERVICO", "1") != "0"
            and not os.environ.get("DC_TEST_SANDBOX"))


def _telegram_processo(op: str, dados: dict | None, timeout: int) -> dict:
    py = VENV_PY if VENV_PY.exists() else Path("python3")
    try:
        r = subprocess.run([str(py), "-m", "dc.telegram_fontes", op], input=json.dumps(dados or {}), text=True,
                           capture_output=True, timeout=timeout, cwd=str(Path(__file__).resolve().parents[1]))
    except subprocess.TimeoutExpired:
        return {"ok": False, "erro": "o Telegram não respondeu a tempo"}
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"ok": False, "erro": (r.stderr or "falha no módulo do Telegram").strip().splitlines()[-1][:300]}


def _trava(chave: str) -> threading.Lock:
    return _TRAVAS.setdefault(chave, threading.Lock())


# ------------------------------------------------------------------------------- adaptadores
def _norm(t: str) -> str:
    from .vitrine import _norm as n
    return n(t)


def _pesq_pasta(paths, b: dict, termo: str) -> list[dict]:
    raiz = Path(b.get("caminho") or "").expanduser()
    home = Path.home().resolve()
    if not raiz.is_dir() or not str(raiz.resolve()).startswith(str(home)):
        raise ValueError("pasta inexistente ou fora de /home/deck")
    q = [w for w in _norm(termo).split() if w]
    out = []
    for p in raiz.rglob("*"):
        if len(out) >= 40:
            break
        if p.is_file() and all(w in _norm(p.stem) for w in q):
            out.append({"titulo": p.stem, "plataforma": b.get("plataforma"), "caminho": str(p), "bytes": p.stat().st_size})
    return out


def _carregar_catalogo(b: dict) -> list[dict]:
    fonte = b.get("url") or b.get("caminho") or ""
    if fonte.startswith(("http://", "https://")):
        from .vitrine import _get
        bruto = _get(fonte).decode("utf-8", "replace")
    else:
        bruto = Path(fonte).expanduser().read_text("utf-8")
    if fonte.lower().endswith(".csv") or (not bruto.lstrip().startswith(("{", "[", "<"))):
        return list(csv.DictReader(io.StringIO(bruto)))
    if bruto.lstrip().startswith("<"):
        import xml.etree.ElementTree as ET
        raiz = ET.fromstring(bruto)
        return [{(c.tag or "").lower(): (c.text or "").strip() for c in g} | dict(g.attrib) for g in raiz.iter("game")]
    d = json.loads(bruto)
    return d if isinstance(d, list) else d.get("games") or d.get("jogos") or d.get("itens") or []


def _pesq_catalogo(paths, b: dict, termo: str) -> list[dict]:
    q = [w for w in _norm(termo).split() if w]
    out = []
    for g in _carregar_catalogo(b):
        nome = str(g.get("titulo") or g.get("title") or g.get("name") or g.get("nome") or "")
        apel = " ".join(map(str, g.get("aliases") or [])) if isinstance(g.get("aliases"), list) else ""
        if nome and all(w in _norm(nome + " " + apel) for w in q):
            out.append({"titulo": nome, "plataforma": g.get("console") or g.get("platform") or b.get("plataforma"),
                        "ano": g.get("ano") or g.get("year"), "sinopse": g.get("sinopse") or g.get("description"),
                        "capa": g.get("capa") or g.get("cover"), "idioma": g.get("idioma") or g.get("language"),
                        "licenca": g.get("license") or g.get("licenca")})
    return out[:40]


def _pesq_homebrew(paths, b: dict, termo: str) -> list[dict]:
    from . import catalogo_downloads as CD
    return [{"titulo": x["titulo"], "plataforma": x["console"], "bytes": x.get("size"), "licenca": x.get("license"),
             "autorizada": True, "catalogo_id": x["id"]} for x in CD.pesquisar(paths, termo)]


def _pesq_loja(paths, b: dict, termo: str) -> list[dict]:
    import urllib.parse
    url = LOJAS.get(b.get("loja") or "", "").format(q=urllib.parse.quote_plus(termo))
    return [{"titulo": termo, "plataforma": "pc", "link": url, "aviso": "abre a loja oficial; compra é com você"}] if url else []


def _pesq_pc(paths, b: dict, termo: str) -> list[dict]:
    from . import commander_web as W
    fonte = "pc:" + (b.get("caminho") or "jogos_pc")
    q = [w for w in _norm(termo).split() if w]
    itens = W.arquivos_todos(paths, {"fonte": fonte, "caminho": ""}).get("itens", [])
    return [{"titulo": x["nome"], "plataforma": b.get("plataforma"), "caminho": x.get("caminho"), "fonte": fonte,
             "bytes": x.get("bytes")} for x in itens if all(w in _norm(x["nome"]) for w in q)][:40]


def _pesq_equipamento(paths, b: dict, termo: str) -> list[dict]:
    from . import commander_web as W
    fonte = f"eq:{b.get('dispositivo')}:{b.get('caminho') or ''}"
    q = [w for w in _norm(termo).split() if w]
    itens = W.arquivos_todos(paths, {"fonte": fonte, "caminho": ""}).get("itens", [])
    return [{"titulo": x["nome"], "plataforma": b.get("plataforma"), "caminho": x.get("caminho"), "fonte": fonte,
             "bytes": x.get("bytes")} for x in itens if all(w in _norm(x["nome"]) for w in q)][:40]


def _pesq_telegram(paths, b: dict, termo: str) -> list[dict]:
    from . import catalogo_downloads as CD, telegram_catalogo as TC
    proprios = TC.inventario_da_biblioteca(paths, b)
    if proprios:  # a fonte tem catálogo próprio importado: pesquisa nele, sem mandar mensagem ao bot
        k = CD._key(termo or "")
        return [{"titulo": it["titulo"], "plataforma": it["console"], "bytes": it["size"]}
                for _, it in proprios if k in CD._key(it["titulo"]) or any(k in CD._key(a) for a in it.get("aliases", []))]
    if not b.get("conversa"):
        raise ValueError("conversa não informada")
    with _trava("tg:" + b["conversa"]):
        _respeitar_intervalo(b["conversa"])
        r = telegram(paths, "pesquisar", {"conversa": b["conversa"], "comando": b.get("comando_pesquisa") or "{q}",
                                         "termo": termo, "espera_s": (b.get("formato") or {}).get("espera_s", 20),
                                         "silencio_s": (b.get("formato") or {}).get("silencio_s", 4)})
    if not r.get("ok"):
        raise RuntimeError(r.get("erro") or "falha no Telegram")
    itens = _Itens(interpretar(r.get("mensagens", []), b.get("formato") or {}, b.get("plataforma")))
    itens.meta = meta_telegram(r.get("mensagens", []), b.get("formato") or {})
    return itens


class _Itens(list):
    """Lista de itens com os metadados da resposta da fonte (total anunciado, páginas lidas e existentes)."""
    meta: dict = {}


def meta_telegram(msgs: list[dict], formato: dict) -> dict:
    """Total anunciado pelo bot ("Jogos encontrados: 42") e paginação: o que falta fica pedível ("mais")."""
    f = _formato_efetivo(formato)
    out = {}
    for m in msgs:
        t = m.get("texto") or ""
        mt = re.search(f["total"], t) if f.get("total") else None
        if mt:
            out["total"] = max(out.get("total", 0), int(mt.group("v")))
        if m.get("paginas_total"):
            out.update(paginas=m.get("paginas") or 1, paginas_total=m["paginas_total"], msg_id=m.get("id"))
    if out.get("paginas_total", 0) > out.get("paginas", 1):
        out["mais"] = {"msg_id": out["msg_id"], "desde": out["paginas"] + 1}
    return out


_ULTIMA_PESQ: dict = {}
INTERVALO_BOT_S = 3.0  # respeito ao bot: não dispara duas pesquisas seguidas no mesmo bot


def _respeitar_intervalo(conversa: str) -> None:
    k = str(conversa).lower()
    falta = _ULTIMA_PESQ.get(k, 0) + INTERVALO_BOT_S - time.monotonic()
    if falta > 0:
        time.sleep(falta)
    _ULTIMA_PESQ[k] = time.monotonic()


# --------------------------------------------------- metadados que vêm no próprio título ("(USA) (En,Fr,Es)")
_REGIOES = {"usa": "EUA", "us": "EUA", "u": "EUA", "europe": "Europa", "eu": "Europa", "e": "Europa", "eur": "Europa",
            "japan": "Japão", "jp": "Japão", "j": "Japão", "jpn": "Japão", "brazil": "Brasil", "br": "Brasil",
            "world": "Mundo", "asia": "Ásia", "korea": "Coreia", "china": "China", "france": "França",
            "germany": "Alemanha", "italy": "Itália", "spain": "Espanha", "uk": "Reino Unido", "australia": "Austrália",
            "russia": "Rússia", "canada": "Canadá", "netherlands": "Holanda", "sweden": "Suécia", "scandinavia": "Escandinávia"}
_IDIOMAS = {"en": "Inglês", "fr": "Francês", "de": "Alemão", "es": "Espanhol", "it": "Italiano", "pt": "Português",
            "pt-br": "Português (BR)", "ptbr": "Português (BR)", "ja": "Japonês", "nl": "Holandês", "sv": "Sueco",
            "no": "Norueguês", "da": "Dinamarquês", "fi": "Finlandês", "ru": "Russo", "zh": "Chinês", "ko": "Coreano",
            "pl": "Polonês", "ca": "Catalão", "el": "Grego", "tr": "Turco"}
_TIPOS_ED = {"demo": "demo", "kiosk": "demo", "beta": "beta", "proto": "protótipo", "prototype": "protótipo",
             "sample": "demo", "trial": "demo", "hack": "hack", "unl": "não licenciado", "pirate": "pirata"}


def metadados_titulo(titulo: str) -> dict:
    """Região, idiomas, versão e tipo de edição escritos no título (padrão No-Intro e afins). Só o que está escrito."""
    out: dict = {}
    for grupo in re.findall(r"[(\[]([^)\]]{1,60})[)\]]", titulo or ""):
        if re.search(r"(?i)🇧🇷|\bpt-?br\b", grupo) and not re.fullmatch(r"(?i)\s*pt-?br\s*", grupo):
            out.setdefault("idiomas", [])  # "[🇧🇷MOD]": tradução PT-BR de fãs indicada pela própria fonte
            if "Português (BR)" not in out["idiomas"]:
                out["idiomas"].append("Português (BR)")
            out["traducao_fas"] = True
            continue
        partes = [x.strip() for x in grupo.split(",") if x.strip()]
        baixo = [x.lower() for x in partes]
        if partes and all(x.replace("+", "").lower() in _IDIOMAS for x in partes):
            out.setdefault("idiomas", [])
            out["idiomas"] += [_IDIOMAS[x.replace("+", "").lower()] for x in partes if _IDIOMAS[x.replace("+", "").lower()]
                               not in out["idiomas"]]
        elif partes and all(x in _REGIOES for x in baixo):
            out["regiao"] = ", ".join(dict.fromkeys(_REGIOES[x] for x in baixo))
        elif re.fullmatch(r"(?i)(rev(ision)?\s*\w+|v\s?\d+(\.\d+)*\w*)", grupo.strip()):
            out["versao"] = grupo.strip()
        else:
            for x in baixo:
                for k, v in _TIPOS_ED.items():
                    if re.fullmatch(k + r"\b.*", x):
                        out["tipo_edicao"] = v
    m = re.search(r"(?i)\bv\.?\s?(\d+(?:\.\d+)+)\b", titulo or "")
    if m and "versao" not in out:
        out["versao"] = "v" + m.group(1)
    return out


# ---- janela de conversa (pedido do dono 13/12): a mesma sessão do Telegram, só nas conversas cadastradas -------
def conversa(paths, op: str, corpo: dict) -> dict:
    """Ler (op "conversa"), enviar ("conversa_enviar"), tocar em botão ("conversa_clicar") ou pegar a foto
    ("conversa_foto") de uma biblioteca Telegram cadastrada. Mostra as mensagens como vieram; não interpreta."""
    import base64
    b = obter(paths, str(corpo.get("biblioteca") or ""))
    if not b or b.get("tipo") != "telegram" or not b.get("conversa"):
        return {"ok": False, "erro": "escolha uma biblioteca do Telegram cadastrada"}
    if op == "conversa_foto":
        from .telegram_fontes import foto_conversa
        try:
            f = foto_conversa(paths, b["conversa"], int(corpo.get("msg_id")))
        except (TypeError, ValueError):
            return {"ok": False, "erro": "mensagem inválida"}
        if not f.is_file() or f.stat().st_size > 8 * 1024 * 1024:
            return {"ok": False, "erro": "foto indisponível"}
        return {"ok": True, "dados": "data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode()}
    dados = {k: corpo[k] for k in ("texto", "msg_id", "linha", "coluna", "limite") if k in corpo}
    if op == "conversa":  # ler não entra em fila de ninguém (com o serviço persistente, nem da sessão)
        r = telegram(paths, op, {"conversa": b["conversa"], **dados}, timeout=60, espera_sessao=2)
    else:  # enviar e tocar: um por vez nesta conversa (o serviço também enfileira entre processos)
        trava = _trava("tg:" + b["conversa"])
        if not trava.acquire(timeout=30):
            return {"ok": False, "ocupado": True, "erro": "o bot ainda está respondendo a outro pedido; tente de novo"}
        try:
            r = telegram(paths, op, {"conversa": b["conversa"], **dados}, timeout=60, espera_sessao=45)
        finally:
            trava.release()
    if op == "conversa" and r.get("ocupado"):
        return {"ok": True, "ocupado": True, "mensagens": None}
    if op != "conversa":
        _registrar(paths, b["id"], "conversa", ok=bool(r.get("ok")), erro=r.get("erro"))
    return r


# Separação descoberta x aquisição (pedido 12/12, item 9): estar numa conversa ou num ranking NÃO comprova direito
# ao arquivo. Bibliotecas do Telegram servem para descobrir (pesquisa, Cover, idiomas, rankings); arquivo só vem de
# fonte com procedência: suas pastas/PC/equipamentos, catálogo verificado com hash e homebrew.
AQUISICAO_AUTORIZADA = {"pasta", "pc", "equipamento", "homebrew"}
MOTIVO_SEM_AQUISICAO = ("Esta biblioteca é de descoberta: o Commander mostra informações, idiomas e popularidade, "
                        "mas não baixa arquivos dela, porque estar na conversa não comprova o direito ao jogo. "
                        "Para baixar, use uma fonte sua (pasta, PC, equipamento) ou o catálogo verificado.")

def pode_adquirir(b: dict | None) -> bool:
    """Mesma regra do download, usada pela confirmação do Play (fonte sua, PC, equipamento, catálogo verificado)."""
    return bool(b) and b.get("ativa", True) and b["tipo"] in AQUISICAO_AUTORIZADA


ADAPTADORES = {"telegram": _pesq_telegram, "pasta": _pesq_pasta, "catalogo_json": _pesq_catalogo,
               "homebrew": _pesq_homebrew, "loja": _pesq_loja, "pc": _pesq_pc, "equipamento": _pesq_equipamento}


def _cache_arq(paths, chave: str) -> Path:
    p = paths.state / "bibliotecas-cache"
    p.mkdir(parents=True, exist_ok=True)
    return p / (hashlib.sha1(chave.encode()).hexdigest()[:24] + ".json")


def _ofertas_verificadas(paths, item: dict) -> list[dict]:
    """Alternativas independentes do catálogo já verificado; nunca usa comandos/URLs da conversa."""
    from . import catalogo_downloads as CD
    titulo, plataforma = item.get("titulo"), item.get("plataforma")
    if not isinstance(titulo, str) or not isinstance(plataforma, str) or not plataforma:
        return []
    try:
        return [{"id": c["id"], "titulo": c["titulo"], "plataforma": c["console"],
                 "licenca": c["license"], "bytes": c["size"]}
                for c in CD.pesquisar(paths, titulo, plataforma)]
    except (OSError, ValueError, KeyError):
        return []


def _atualizar_disponibilidade(paths, b: dict, itens: list[dict]) -> None:
    for x in itens:
        x["aquisicao"] = b["tipo"] in AQUISICAO_AUTORIZADA and b.get("ativa", True)
        if b["tipo"] == "telegram":
            x["catalogo_verificado"] = _ofertas_verificadas(paths, x)
            from . import telegram_catalogo as TC
            x["telegram_verificado"] = TC.ofertas(paths, b, x)
        else:
            x.pop("catalogo_verificado", None)
            x.pop("telegram_verificado", None)


def agendar_catalogo_verificado(paths, catalogo_id: str, titulo: str, plataforma: str) -> dict:
    """Resolve ID, título e plataforma exclusivamente no catálogo local confiável.
    A oferta enviada pelo cliente não fornece URL, hash, licença nem caminho.
    """
    from . import catalogo_downloads as CD
    from .store import Store
    if not all(isinstance(v, str) and v.strip() for v in (catalogo_id, titulo, plataforma)):
        return {"ok": False, "erro": "Selecione uma edição do catálogo verificado."}
    try:
        item = next((c for c in CD.pesquisar(paths, titulo, plataforma) if c["id"] == catalogo_id), None)
        if item is None:
            return {"ok": False, "erro": "Edição não encontrada no catálogo verificado."}
        store = Store(paths.db)
        try:
            op_id = CD.agendar(paths, store, item)
            estado = store.get(op_id).state
        finally:
            store.close()
        return {"ok": True, "operacao": op_id, "estado": estado,
                "texto": f"{item['titulo']}: operação {op_id} ({estado}). Acompanhe a fila do catálogo."}
    except (OSError, ValueError, RuntimeError):
        return {"ok": False, "erro": "Não foi possível agendar o catálogo. Consulte os diagnósticos."}


def plataforma_no_termo(paths, termo: str) -> tuple[str, str | None]:
    """Última palavra do termo que é uma plataforma cadastrada (id ou nome curto: "PSP", "PS2", "3DS")."""
    from . import plataformas as P
    partes = termo.strip().split()
    if len(partes) < 2:
        return termo, None
    nomes = {}
    for x in P.todas(paths):
        for n in (x.get("id"), x.get("curto")):
            if n:
                nomes[_norm(str(n)).replace(" ", "")] = x["id"]
    pid = nomes.get(_norm(partes[-1]).replace(" ", ""))
    return (" ".join(partes[:-1]), pid) if pid else (termo, None)


def _do_cache(paths, b: dict, termo: str, cache_s: int = 6 * 3600) -> bool:
    try:
        c = json.loads(_cache_arq(paths, f"{b['id']}|{b.get('atualizada')}|{_norm(termo)}").read_text("utf-8"))
        return time.time() - c["em"] < cache_s
    except (OSError, ValueError, KeyError):
        return False


def _pesq_telegram_lote(paths, libs: list[dict], termo: str, timeout: float = 40) -> dict:
    """Uma chamada à sessão para todas as bibliotecas do Telegram: {conversa: {"ok", "mensagens"|"erro"}}."""
    pedidos = [{"conversa": b["conversa"], "comando": b.get("comando_pesquisa") or "{q}", "termo": termo,
                "espera_s": (b.get("formato") or {}).get("espera_s", 20),
                "silencio_s": (b.get("formato") or {}).get("silencio_s", 4)} for b in libs if b.get("conversa")]
    r = telegram(paths, "pesquisar_varias", {"pedidos": pedidos}, timeout=int(timeout) + 30, espera_sessao=timeout)
    if not r.get("ok"):
        return {p["conversa"]: {"ok": False, "erro": r.get("erro") or "falha no Telegram"} for p in pedidos}
    return r.get("resultados") or {}


FRESCO_S = 2 * 3600  # cache mais velho que isto (e mais novo que cache_s) é usado na hora e renovado em segundo plano
_RENOVANDO: set = set()


def _renovar(paths, b: dict, termo: str) -> None:
    import threading
    k = (b["id"], _norm(termo))
    if k in _RENOVANDO:
        return
    _RENOVANDO.add(k)

    def rodar():
        try:
            pesquisar_em(paths, b, termo, usar_cache=False)
        finally:
            _RENOVANDO.discard(k)
    threading.Thread(target=rodar, name="biblio-renova", daemon=True).start()


def _preparar_itens(b: dict, itens: list) -> None:
    for x in itens:
        x.update(biblioteca=b["id"], biblioteca_nome=b.get("nome"), icone=b.get("icone") or "",
                 aquisicao=b["tipo"] in AQUISICAO_AUTORIZADA)
        for k, v in metadados_titulo(x.get("titulo") or "").items():
            x.setdefault(k, v)


def pesquisar_em(paths, b: dict, termo: str, usar_cache: bool = True, cache_s: int = 6 * 3600,
                 _resposta: dict | None = None) -> dict:
    """_resposta: o que o lote do Telegram já trouxe para esta biblioteca (não consulta de novo)."""
    arq = _cache_arq(paths, f"{b['id']}|{b.get('atualizada')}|{_norm(termo)}")
    if usar_cache:
        try:
            c = json.loads(arq.read_text("utf-8"))
            idade = time.time() - c["em"]
            if idade < cache_s:
                _atualizar_disponibilidade(paths, b, c["r"]["itens"])
                if (idade > FRESCO_S or "meta" not in c["r"]) and b.get("tipo") == "telegram":
                    _renovar(paths, b, termo)  # mostra já e atualiza sozinho para a próxima
                return {**c["r"], "cache": True, "idade_s": int(idade)}
        except (OSError, ValueError, KeyError):
            pass
    ini = time.time()
    try:
        meta = {}
        if _resposta is not None:
            if not _resposta.get("ok"):
                raise RuntimeError(_resposta.get("erro") or "falha no Telegram")
            itens = interpretar(_resposta.get("mensagens", []), b.get("formato") or {}, b.get("plataforma"))
            meta = meta_telegram(_resposta.get("mensagens", []), b.get("formato") or {})
        else:
            itens = ADAPTADORES[b["tipo"]](paths, b, termo)
            meta = dict(getattr(itens, "meta", {}) or {})
            itens = list(itens)
        _preparar_itens(b, itens)
        _atualizar_disponibilidade(paths, b, itens)
        r = {"ok": True, "itens": itens, "ms": int((time.time() - ini) * 1000), "meta": meta}
        arq.write_text(json.dumps({"em": time.time(), "r": r}, ensure_ascii=False), "utf-8")
    except Exception as e:  # noqa: BLE001 — uma fonte nunca derruba a pesquisa das outras
        r = {"ok": False, "erro": str(e)[:300], "itens": []}
    _marcar_estado(paths, b["id"], "ok" if r["ok"] else "erro: " + r["erro"][:120])
    _registrar(paths, b["id"], "pesquisa", termo=termo[:80], ok=r["ok"], n=len(r["itens"]), erro=r.get("erro"))
    return r


def _marcar_estado(paths, bid: str, estado: str) -> None:
    reg = ler(_arq(paths), {"bibliotecas": []})
    for b in reg["bibliotecas"]:
        if b["id"] == bid:
            b["estado"], b["estado_em"] = estado, time.time()
    gravar(_arq(paths), reg)


def pesquisar(paths, termo: str, plataformas: list[str] | None = None, bibliotecas: list[str] | None = None,
              timeout: float = 45, filtros: dict | None = None, ao_progredir=None, cancelado=None) -> dict:
    """Uma consulta, todas as bibliotecas ativas em paralelo (fila própria por fonte); resultado consolidado.
    ao_progredir(resultado parcial) a cada fonte que responde; cancelado() interrompe a espera (o que já chegou fica)."""
    from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
    detectada = None
    if not plataformas:  # "God of War PSP" -> "God of War" só nas bibliotecas de PSP
        termo, detectada = plataforma_no_termo(paths, termo)
        plataformas = [detectada] if detectada else None
    alvo = [b for b in listar(paths) if b.get("ativa", True) and TIPOS.get(b.get("tipo"), {}).get("pesquisa")
            and (not bibliotecas or b["id"] in bibliotecas)
            and (not plataformas or not b.get("plataforma") or b.get("plataforma") in plataformas)]
    # Sem o serviço persistente, as do Telegram fora do cache vão num lote só (um processo, todos os bots juntos);
    # com o serviço, cada bot responde quando termina (resultado progressivo, um cliente só).
    tg = [b for b in alvo if b.get("tipo") == "telegram" and not _do_cache(paths, b, termo)]
    lote = {}
    if len(tg) > 1 and not _usar_servico():
        lote = _pesq_telegram_lote(paths, tg, termo, timeout=max(timeout - 3, 10))
    ex = ThreadPoolExecutor(max_workers=max(1, min(12, len(alvo))), thread_name_prefix="biblio")
    fut = {ex.submit(pesquisar_em, paths, b, termo, True, 6 * 3600,
                     (lote.get(b["conversa"]) or {"ok": False, "erro": "o Telegram não respondeu por esta conversa"})
                     if lote and b in tg else None): b for b in alvo}
    fontes = {b["id"]: {"nome": b.get("nome"), "ok": None, "n": 0, "pendente": True} for b in alvo}
    itens: list = []
    fim, falta = time.monotonic() + timeout, set(fut)
    while falta and time.monotonic() < fim and not (cancelado and cancelado()):
        prontos, falta = wait(falta, timeout=min(0.5, max(0.01, fim - time.monotonic())), return_when=FIRST_COMPLETED)
        for f in prontos:
            b = fut[f]
            r = f.result()
            fontes[b["id"]] = {"nome": b.get("nome"), "ok": r["ok"], "n": len(r["itens"]), "erro": r.get("erro"),
                               "cache": r.get("cache", False), "idade_s": r.get("idade_s"),
                               **{k: v for k, v in (r.get("meta") or {}).items() if k in ("total", "paginas",
                                                                                          "paginas_total", "mais")}}
            itens += r["itens"]
            if ao_progredir:
                ao_progredir(montar(termo, detectada, fontes, itens, filtros))
    ex.shutdown(wait=False, cancel_futures=True)
    motivo = "pesquisa cancelada" if cancelado and cancelado() else "sem resposta no tempo"
    for bid, f in fontes.items():
        if f.get("pendente"):
            fontes[bid] = {"nome": f["nome"], "ok": False, "n": 0, "erro": motivo}
    return montar(termo, detectada, fontes, itens, filtros)


def _chave_oferta(o: dict) -> tuple:
    return (o.get("biblioteca"), o.get("plataforma"), o.get("cmd_download") or o.get("caminho") or o.get("link")
            or f"{o.get('msg_id')}|{_norm(o.get('titulo') or '')}|{o.get('tamanho') or o.get('bytes') or ''}")


def _passa(o: dict, filtros: dict) -> bool:
    if filtros.get("regiao") and filtros["regiao"] not in (o.get("regiao") or ""):
        return False
    if filtros.get("idioma") and filtros["idioma"] not in (o.get("idiomas") or []) \
            and filtros["idioma"] not in str(o.get("idioma") or ""):
        return False
    if filtros.get("sem_demo") and o.get("tipo_edicao") in ("demo", "beta", "protótipo"):
        return False
    if filtros.get("plataforma") and o.get("plataforma") != filtros["plataforma"]:
        return False
    if filtros.get("so_autorizadas") and not (o.get("aquisicao") or o.get("telegram_verificado")
                                              or o.get("catalogo_verificado")):
        return False
    return True


def montar(termo: str, detectada, fontes: dict, itens: list, filtros: dict | None = None) -> dict:
    """Consolida (mesmo jogo + plataforma = um cartão), tira ofertas repetidas, calcula facetas e aplica filtros."""
    filtros = {k: v for k, v in (filtros or {}).items() if v}
    vistos, unicos = set(), []
    for o in itens:
        k = _chave_oferta(o)
        if k not in vistos:
            vistos.add(k)
            unicos.append(o)
    facetas = {"regioes": {}, "idiomas": {}, "plataformas": {}, "edicoes": {}}
    for o in unicos:
        for r in filter(None, (o.get("regiao") or "").split(", ")):
            facetas["regioes"][r] = facetas["regioes"].get(r, 0) + 1
        for i in o.get("idiomas") or []:
            facetas["idiomas"][i] = facetas["idiomas"].get(i, 0) + 1
        if o.get("plataforma"):
            facetas["plataformas"][o["plataforma"]] = facetas["plataformas"].get(o["plataforma"], 0) + 1
        if o.get("tipo_edicao"):
            facetas["edicoes"][o["tipo_edicao"]] = facetas["edicoes"].get(o["tipo_edicao"], 0) + 1
    jogos = consolidar([o for o in unicos if _passa(o, filtros)])
    for g in jogos:
        g["relevancia"] = relevancia(termo, g["titulo"])
        g["ofertas"].sort(key=lambda o: (not (o.get("aquisicao") or o.get("telegram_verificado")
                                              or o.get("catalogo_verificado")), o.get("tipo_edicao") is not None))
    jogos.sort(key=lambda g: (-g["relevancia"], -len(g["ofertas"]), g["titulo"]))
    # O bot devolve a franquia inteira ("god of war ascension" -> GoW II, God Hand...). O pedido vem primeiro;
    # o resto fica em "relacionados", separado, nunca misturado com o resultado.
    melhor = jogos[0]["relevancia"] if jogos else 0
    corte = 0.9 if melhor >= 0.9 else 0.6
    pend = [f["nome"] for f in fontes.values() if f.get("pendente")]
    return {"termo": termo, "plataforma": detectada, "fontes": fontes, "pendentes": pend, "filtros": filtros,
            "facetas": facetas, "jogos": [g for g in jogos if g["relevancia"] >= corte],
            "relacionados": [g for g in jogos if g["relevancia"] < corte][:30],
            "duplicadas": len(itens) - len(unicos)}


def mais(paths, bid: str, termo: str, msg_id: int, desde: int, quantas: int = 5) -> dict:
    """Próximas páginas de uma lista paginada (sob demanda): entram no cache da pesquisa e voltam como itens."""
    b = obter(paths, bid)
    if not b or b.get("tipo") != "telegram" or not b.get("conversa"):
        return {"ok": False, "erro": "biblioteca do Telegram não encontrada"}
    with _trava("tg:" + b["conversa"]):
        _respeitar_intervalo(b["conversa"])
        r = telegram(paths, "paginas", {"conversa": b["conversa"], "msg_id": int(msg_id), "desde": int(desde),
                                        "quantas": int(quantas)}, timeout=60)
    if not r.get("ok"):
        return r
    msgs = r.get("mensagens", [])
    novos = interpretar(msgs, b.get("formato") or {}, b.get("plataforma"))
    _preparar_itens(b, novos)
    _atualizar_disponibilidade(paths, b, novos)
    m = msgs[0] if msgs else {}
    meta = {"paginas": m.get("paginas"), "paginas_total": m.get("paginas_total"), "msg_id": int(msg_id)}
    if (m.get("paginas_total") or 0) > (m.get("paginas") or 0):
        meta["mais"] = {"msg_id": int(msg_id), "desde": m["paginas"] + 1}
    arq = _cache_arq(paths, f"{b['id']}|{b.get('atualizada')}|{_norm(termo)}")
    try:
        c = json.loads(arq.read_text("utf-8"))
        vistos = {_chave_oferta(o) for o in c["r"]["itens"]}
        c["r"]["itens"] += [o for o in novos if _chave_oferta(o) not in vistos]
        c["r"].setdefault("meta", {}).update(meta)
        if "mais" not in meta:
            c["r"]["meta"].pop("mais", None)
        arq.write_text(json.dumps(c, ensure_ascii=False), "utf-8")
    except (OSError, ValueError, KeyError):
        pass
    return {"ok": True, "itens": novos, "meta": meta}


# ---- pesquisa progressiva (o painel mostra cada fonte quando responde; pode cancelar) ----
_PESQUISAS: dict = {}


def iniciar_pesquisa(paths, termo: str, plataformas=None, bibliotecas=None, filtros=None, timeout: float = 60) -> dict:
    import threading
    import uuid as _uuid
    agora = time.time()
    for k in [k for k, v in _PESQUISAS.items() if agora - v["inicio"] > 600]:
        _PESQUISAS.pop(k, None)
    jid = _uuid.uuid4().hex[:12]
    job = {"id": jid, "inicio": agora, "fim": None, "cancelado": False, "resultado": None}
    _PESQUISAS[jid] = job

    def rodar():
        try:
            job["resultado"] = pesquisar(paths, termo, plataformas, bibliotecas, timeout, filtros,
                                         ao_progredir=lambda r: job.__setitem__("resultado", r),
                                         cancelado=lambda: job["cancelado"])
        except Exception as e:  # noqa: BLE001 - o painel mostra o erro em vez de esperar para sempre
            job["erro"] = str(e)[:300]
        job["fim"] = time.time()
    threading.Thread(target=rodar, name="pesquisa-" + jid, daemon=True).start()
    return {"ok": True, "id": jid}


def estado_pesquisa(jid: str) -> dict:
    job = _PESQUISAS.get(jid)
    if not job:
        return {"ok": False, "erro": "pesquisa não encontrada (expirou?)"}
    r = job["resultado"] or {"fontes": {}, "jogos": [], "relacionados": [], "pendentes": []}
    return {"ok": True, "id": jid, "terminada": job["fim"] is not None, "cancelada": job["cancelado"],
            "erro": job.get("erro"), **r}


def cancelar_pesquisa(jid: str) -> dict:
    job = _PESQUISAS.get(jid)
    if not job:
        return {"ok": False, "erro": "pesquisa não encontrada"}
    job["cancelado"] = True
    return {"ok": True}


_ROM = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9", "x": "10"}


def _tokens(t: str) -> list[str]:
    out = []
    for w in re.split(r"[^0-9a-z]+", _norm(t)):
        if not w or w in ("the", "of", "a", "o", "de", "do", "da", "and", "e"):
            continue
        w = _ROM.get(w, w)
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)  # singular/plural
    return out


def relevancia(termo: str, titulo: str) -> float:
    """0..1: quanto o título responde ao que foi pedido. Cada palavra pedida precisa aparecer (igual, parecida
    ou como começo de palavra); palavras extras no título custam pouco (edições, subtítulos)."""
    import difflib
    from .vitrine import expandir
    q, t = _tokens(expandir(termo)), _tokens(titulo)
    if not q or not t:
        return 0.0
    if q == t:
        return 1.0
    def casa(w):
        return max((1.0 if w == x else 0.9 if (len(w) >= 3 and x.startswith(w)) else difflib.SequenceMatcher(None, w, x).ratio())
                   for x in t)
    notas = [casa(w) for w in q]
    cobre = sum(n for n in notas if n >= 0.8) / len(q)
    extra = max(0, len(t) - len(q)) * 0.03
    return round(max(0.0, cobre - extra), 3)


def consolidar(itens: list[dict]) -> list[dict]:
    """Mesmo jogo + mesma plataforma = um cartão com várias ofertas; mesmo nome em outra plataforma fica separado."""
    from .vitrine import nome_bonito
    grupos: dict[tuple, dict] = {}
    for x in itens:
        k = (_norm(nome_bonito(x["titulo"])), x.get("plataforma") or "")
        g = grupos.setdefault(k, {"titulo": nome_bonito(x["titulo"]), "plataforma": x.get("plataforma"), "ofertas": []})
        g["ofertas"].append(x)
    return sorted(grupos.values(), key=lambda g: (-len(g["ofertas"]), g["titulo"]))


# ------------------------------------------------------------------------------- cover e rankings
def cover(paths, bid: str, item: dict) -> dict:
    b = obter(paths, bid)
    if not b or b.get("tipo") != "telegram":
        return {"ok": False, "erro": "cover só existe em bibliotecas do Telegram"}
    arq = _cache_arq(paths, f"cover|{bid}|{item.get('msg_id')}|{item.get('cmd_cover')}")
    try:
        return {**json.loads(arq.read_text("utf-8")), "cache": True}
    except (OSError, ValueError):
        pass
    with _trava("tg:" + b["conversa"]):
        r = telegram(paths, "cover", {"conversa": b["conversa"], "msg_id": item.get("msg_id"),
                                     "botao": item.get("botao_cover"), "comando": item.get("cmd_cover") or (
                                         (b.get("comando_cover") or "").format(q=item.get("titulo", "")) or None),
                                     "pasta_fotos": str(paths.state / "bibliotecas-capas")})
    if not r.get("ok"):
        _registrar(paths, bid, "cover", ok=False, erro=r.get("erro"))
        return r
    out = {"ok": True, **interpretar_cover(r.get("mensagens", []), b.get("formato") or {})}
    arq.write_text(json.dumps(out, ensure_ascii=False), "utf-8")
    _registrar(paths, bid, "cover", ok=True)
    return out


def _rank_arq(paths) -> Path:
    return paths.data / "rankings.jsonl"


def coletar_rankings(paths) -> int:
    """Lê as últimas mensagens das conversas cadastradas com ranking ligado (sem enviar nada)."""
    n = 0
    vistos = {(x["biblioteca"], x["msg_id"]) for x in _rankings_brutos(paths)}
    for b in listar(paths):
        if b.get("tipo") != "telegram" or not b.get("ativa", True) or not b.get("rankings"):
            continue
        r = telegram(paths, "recentes", {"conversa": b["conversa"], "limite": 40})
        if not r.get("ok"):
            _registrar(paths, b["id"], "ranking", ok=False, erro=r.get("erro"))
            continue
        for m in r.get("mensagens", []):
            if (b["id"], m.get("id")) in vistos:
                continue
            lista = interpretar_ranking(m.get("texto") or "", b.get("formato") or {})
            if lista:
                with _rank_arq(paths).open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"biblioteca": b["id"], "plataforma": b.get("plataforma"), "msg_id": m.get("id"),
                                        "data": m.get("data"), "coletado": time.time(), "itens": lista},
                                       ensure_ascii=False) + "\n")
                n += 1
    return n


def _rankings_brutos(paths) -> list[dict]:
    try:
        return [json.loads(x) for x in _rank_arq(paths).read_text("utf-8").splitlines() if x.strip()]
    except OSError:
        return []


def rankings(paths, plataforma: str | None = None, biblioteca: str | None = None) -> dict:
    """Downloads da comunidade (não é número de jogadores). Em alta = subiu ou entrou na última lista."""
    from .vitrine import nome_bonito
    listas = [x for x in _rankings_brutos(paths) if (not plataforma or x.get("plataforma") == plataforma)
              and (not biblioteca or x["biblioteca"] == biblioteca)]
    listas.sort(key=lambda x: x.get("data") or x["coletado"])
    por_fonte: dict[str, list] = {}
    for x in listas:
        por_fonte.setdefault(x["biblioteca"], []).append(x)
    atual, subindo, novos, recorrentes = {}, [], [], {}
    for bid, hist in por_fonte.items():
        ult = hist[-1]
        ant = {_norm(i["titulo"]): i["pos"] for i in hist[-2]["itens"]} if len(hist) > 1 else {}
        atual[bid] = ult
        for i in ult["itens"]:
            k = _norm(i["titulo"])
            if ant and k not in ant:
                novos.append({**i, "biblioteca": bid, "plataforma": ult.get("plataforma")})
            elif k in ant and ant[k] > i["pos"]:
                subindo.append({**i, "biblioteca": bid, "subiu": ant[k] - i["pos"], "plataforma": ult.get("plataforma")})
        for h in hist[-8:]:
            for i in h["itens"]:
                recorrentes.setdefault(_norm(i["titulo"]), {"titulo": nome_bonito(i["titulo"]), "vezes": 0,
                                                             "plataforma": h.get("plataforma")})["vezes"] += 1
    rec = sorted((v for v in recorrentes.values() if v["vezes"] >= 3), key=lambda v: -v["vezes"])[:20]
    return {"atual": atual, "em_alta": sorted(subindo, key=lambda x: -x["subiu"])[:20], "novidades": novos[:20],
            "recorrentes": rec, "listas": len(listas), "aviso": "posição em downloads da fonte, não jogadores ativos"}


# ------------------------------------------------------------------------------- aquisição (reaproveita o caminho existente)
def _pasta_roms(paths, console: str | None) -> Path:
    from . import syncer
    from .emulators import CONSOLES
    if not console or console not in CONSOLES or CONSOLES[console].get("remoto"):
        raise ValueError("plataforma sem pasta de jogos no Deck: escolha a plataforma da biblioteca")
    return Path(syncer._cfg(paths)["roms_root"]).expanduser() / console


def _sincronizar() -> None:
    """Mesmo passo de depois do qBittorrent: a biblioteca acha o arquivo novo, cria o atalho e dispara a tradução."""
    subprocess.run(["python3", "-m", "dc", "library", "--apply"], cwd=str(Path(__file__).resolve().parents[1]),
                   capture_output=True, timeout=900)


def adquirir(paths, oferta: dict, aviso=None) -> str:
    """Oferta de uma biblioteca -> arquivo na pasta de jogos do console no Deck. Só por pedido explícito do dono
    (nunca fallback automático); procedência gravada em data/procedencia-bibliotecas.jsonl."""
    b = obter(paths, oferta.get("biblioteca") or "")
    if not b:
        return "Biblioteca não encontrada (foi removida?)."
    if not b.get("ativa", True):
        return "Biblioteca desativada."
    if b["tipo"] not in AQUISICAO_AUTORIZADA:
        return MOTIVO_SEM_AQUISICAO
    if b["tipo"] == "homebrew":
        r = agendar_catalogo_verificado(paths, oferta.get("catalogo_id"), oferta.get("titulo"),
                                      oferta.get("plataforma") or b.get("plataforma"))
        return r.get("texto") if r["ok"] else r["erro"]
    try:
        destino = _pasta_roms(paths, oferta.get("plataforma") or b.get("plataforma"))
    except ValueError as e:
        return str(e)
    nome = re.sub(r"[^\w .,()\[\]+&'-]", "_", oferta.get("titulo") or "jogo")[:120].strip() or "jogo"

    def proc(evento: str, **extra):
        with (paths.data / "procedencia-bibliotecas.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), "evento": evento, "biblioteca": b["id"], "biblioteca_nome": b.get("nome"),
                                "tipo": b["tipo"], "titulo": oferta.get("titulo"), **extra}, ensure_ascii=False) + "\n")

    def avisar(t: str):
        try:  # mesmo histórico de avisos de Web/app/Telegram (Avisos)
            with (Path(paths.state) / "fabrica_avisos.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": time.time(), "tipo": "biblioteca", "texto": t, "urgente": t.startswith("❌")},
                                   ensure_ascii=False) + "\n")
        except OSError:
            pass
        if aviso:
            aviso(t)

    if b["tipo"] == "telegram":
        alvo = destino / nome

        def rodar():
            with _trava("tg:" + b["conversa"]):
                r = telegram(paths, "baixar", {"conversa": b["conversa"], "msg_id": oferta.get("msg_id"),
                                              "botao": oferta.get("botao_download"), "comando": oferta.get("cmd_download"),
                                              "destino": str(alvo)}, timeout=4 * 3600)
            if not r.get("ok"):
                proc("falha", erro=r.get("erro"))
                _registrar(paths, b["id"], "download", ok=False, erro=r.get("erro"))
                return avisar(f"❌ {oferta.get('titulo')} ({b.get('nome')}): {r.get('erro')}")
            proc("baixado", arquivo=r.get("arquivo"), sha256=r.get("sha256"), bytes=r.get("bytes"))
            _registrar(paths, b["id"], "download", ok=True, n=1)
            _sincronizar()
            avisar(f"✅ {oferta.get('titulo')} chegou de {b.get('nome')} e já está na biblioteca do Deck "
                   f"(SHA-256 {str(r.get('sha256'))[:12]}…). A tradução PT-BR é procurada automaticamente.")
        threading.Thread(target=rodar, daemon=True, name="tg-download").start()
        proc("pedido")
        return f"Pedido a {b.get('nome')}: baixo pelo Telegram para {destino.name}/ e aviso quando instalar."
    if b["tipo"] == "pasta":
        origem = Path(oferta["caminho"])
        home = Path.home().resolve()
        if not str(origem.resolve()).startswith(str(home)) or not origem.is_file():
            return "Arquivo da pasta não encontrado."
        alvo = destino / nome / origem.name
        if alvo.exists():
            return "Esse arquivo já está na pasta de jogos."

        def copiar():
            import shutil
            alvo.parent.mkdir(parents=True, exist_ok=True)
            tmp = alvo.with_name(alvo.name + ".dc-parcial")
            shutil.copyfile(origem, tmp)
            tmp.rename(alvo)
            proc("copiado", origem=str(origem), arquivo=str(alvo))
            _sincronizar()
            avisar(f"✅ {oferta.get('titulo')} copiado de {b.get('nome')} e instalado no Deck.")
        threading.Thread(target=copiar, daemon=True, name="biblio-copia").start()
        return f"Copiando de {b.get('nome')} (o original fica onde está)."
    if b["tipo"] in ("pc", "equipamento"):
        from . import commander_web as W
        fonte = oferta.get("fonte") or ""
        if fonte.startswith("pc:"):
            item = {"dispositivo": "pc", "fonte": fonte[3:], "caminho": oferta.get("caminho")}
        else:
            _, dev, raiz = (fonte.split(":", 2) + ["", ""])[:3]
            item = {"dispositivo": dev, "fonte": raiz, "caminho": oferta.get("caminho")}
        destino.mkdir(parents=True, exist_ok=True)
        r = W._pc(paths, "POST", "/transferencias", {"itens": [item], "destino": {"dispositivo": "deck", "absoluto": str(destino)},
                                                     "apos": None, "prioridade": 0, "pedido_por": "play"})
        proc("transferencia", id=r.get("id"))
        return f"Transferência criada ({b.get('nome')} → Deck). Acompanhe em Transferir; ao chegar, a biblioteca atualiza."
    return "Essa biblioteca não oferece download."


# ------------------------------------------------------------------------------- cadastro por seleção (12/12)
# Abreviações usadas nos nomes de bots e canais (13/12: "NSW Torrent Library" ficava fora da descoberta porque só
# "Switch"/"Nintendo Switch" eram reconhecidos). Mesmo vocabulário que dc/bot.py e dc/content.py já usam.
ABREVIACOES = {"switch": ["nsw", "ns"], "switch2": ["nsw2", "ns2"], "psx": ["ps1", "psone"],
               "genesis": ["md", "mega drive", "megadrive"], "gba": ["gameboy advance"], "x360": ["xbox 360"]}


def adivinhar_plataforma(paths, texto: str) -> str | None:
    """Nome da conversa -> plataforma ("PS2 Brasil Bot" -> ps2). O mais longo que casar vence; nada casou = None."""
    from . import plataformas as P
    alvo = " " + re.sub(r"[^a-z0-9]+", " ", _norm(texto)) + " "
    melhor, tam = None, 0
    for p in P.todas(paths):
        for nome in {p["id"], p.get("nome") or "", p.get("curto") or "", *(p.get("apelidos") or []),
                     *ABREVIACOES.get(p["id"], [])}:
            n = re.sub(r"[^a-z0-9]+", " ", _norm(nome)).strip()
            if len(n) >= 2 and (" " + n + " ") in alvo and len(n) > tam:
                melhor, tam = p["id"], len(n)
            n2 = n.replace(" ", "")  # "ps 2" / "ps2"
            if len(n2) >= 3 and (" " + n2 + " ") in alvo.replace(" ", "  ") and len(n2) > tam:
                melhor, tam = p["id"], len(n2)
    return melhor


def sugerir(paths, conversa: str) -> dict:
    """Preenche o cadastro pela conversa escolhida: nome, plataforma, comando, rankings e prévia do formato com as
    últimas mensagens (lidas só desta conversa, só no Deck, nada vai para IA externa). O dono revisa e aprova."""
    r = telegram(paths, "sugerir", {"conversa": conversa})
    if not r.get("ok"):
        return r
    msgs = r.get("mensagens", [])
    tem_rank = any(interpretar_ranking(m.get("texto") or "", {}) for m in msgs)
    cmds = [m.get("texto", "").split()[0] for m in msgs if (m.get("texto") or "").startswith("/")]
    jogos = interpretar(msgs, FORMATO_PADRAO, None)
    plat = adivinhar_plataforma(paths, r.get("titulo") or "") or adivinhar_plataforma(paths, r.get("username") or "")
    dados = {"nome": r.get("titulo") or conversa, "tipo": "telegram", "conversa": r.get("username") or conversa,
             "link": f"https://t.me/{r['username']}" if r.get("username") else "", "plataforma": plat or "",
             "comando_pesquisa": "{q}", "rankings": tem_rank, "formato": dict(FORMATO_PADRAO),
             "icone": "🎮"}
    return {"ok": True, "dados": dados, "bot": r.get("bot"),
            "previa": {"jogos": jogos[:10], "ranking": next((interpretar_ranking(m.get("texto") or "", {})
                                                            for m in msgs if interpretar_ranking(m.get("texto") or "", {})), [])},
            "amostra": "\n---\n".join((m.get("texto") or "") for m in msgs[:8] if m.get("texto"))[:6000],
            "observacoes": [x for x in (
                None if plat else "Não reconheci a plataforma pelo nome da conversa: escolha na lista.",
                None if jogos else "Não achei jogos nas últimas mensagens: faça uma pesquisa de teste depois de salvar.",
                "Ranking (top 15) encontrado nas mensagens." if tem_rank else None,
                f"Comandos vistos: {', '.join(sorted(set(cmds))[:6])}" if cmds else None) if x]}


def descobrir(paths) -> dict:
    """Busca automática (pedido 12/12): bots e canais cujo nome indica uma plataforma viram candidatos já preenchidos.
    Nada é salvo: o dono marca e aprova. Pessoas e grupos nunca entram; só as candidatas têm mensagens lidas."""
    r = telegram(paths, "conversas", {})
    if not r.get("ok"):
        return r
    ja = {str(b.get("conversa") or "").lower() for b in listar(paths) if b.get("tipo") == "telegram"}
    cands, outras = [], []
    for c in r["conversas"]:
        ident = c.get("username") or c["id"]
        plat = adivinhar_plataforma(paths, c.get("titulo") or "")
        item = {"conversa": ident, "titulo": c.get("titulo"), "tipo": c.get("tipo"), "plataforma": plat or "",
                "cadastrada": ident.lower() in ja}
        (cands if plat else outras).append(item)
    am = telegram(paths, "amostras", {"conversas": [c["conversa"] for c in cands if not c["cadastrada"]]}).get("amostras", {})
    for c in cands:
        msgs = am.get(c["conversa"], [])
        c["rankings"] = any(interpretar_ranking(m.get("texto") or "", {}) for m in msgs)
        c["dados"] = {"nome": c["titulo"], "tipo": "telegram", "conversa": c["conversa"], "plataforma": c["plataforma"],
                      "comando_pesquisa": "{q}", "rankings": c["rankings"], "icone": "🎮",
                      "link": f"https://t.me/{c['conversa']}" if not c["conversa"].lstrip("-").isdigit() else ""}
    return {"ok": True, "candidatas": cands, "outras": outras}


def aprovar(paths, lista: list[dict]) -> dict:
    feitas = []
    for d in lista:
        if any(str(b.get("conversa") or "").lower() == str(d.get("conversa") or "").lower() for b in listar(paths)):
            continue
        feitas.append(salvar(paths, d)["id"])
    return {"ok": True, "salvas": len(feitas), "ids": feitas}
