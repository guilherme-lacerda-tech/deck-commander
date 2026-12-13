"""Transporte de títulos distribuíveis por bibliotecas Telegram cadastradas.
Edições do catálogo autorizado do Commander ou do catálogo próprio da fonte (telegram_inventario), sempre em
conversa cadastrada e com o conteúdo conferido pelo SHA-256 antes de instalar.
O modo padrão lê mensagem fixa; o modo bot usa comando local previamente revisado
para a entrada exata do catálogo. Nunca usa comandos vindos de resultados de busca.
Não utiliza URLs, caminhos ou permissões enviados pelo cliente.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

from .lock import OperationLock

TAG = "dc-telegram-verificado"
MAX_TORRENT = 1024 * 1024


def _dados(paths):
    f = paths.config / "telegram-catalog-transport.json"
    if not f.exists():
        return {"version": 1, "entregas": []}
    data = json.loads(f.read_text("utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("entregas"), list) \
            or not isinstance(data.get("distribuidores", []), list):
        raise ValueError("configuração de transporte inválida")
    return data


def _config(paths):
    return _dados(paths)["entregas"]


MODELO = re.compile(r"/[A-Za-z][A-Za-z0-9_]{0,31}( \{catalogo_id\})?")
COMANDO = re.compile(r"/[A-Za-z][A-Za-z0-9_]{0,31}( [a-z0-9-]{1,100})?")


def _base_distribuidor(paths, d):
    """Verificações do cadastro do distribuidor (bot numérico, comandos revisados, biblioteca ativa da mesma conversa)."""
    from . import bibliotecas as B, telegram_inventario as TI
    if not isinstance(d.get("conversa"), str) or not re.fullmatch(r"\d{5,20}", d["conversa"]):
        raise ValueError("distribuidor exige ID numérico de bot")
    if not isinstance(d.get("comando_modelo"), str) or not MODELO.fullmatch(d["comando_modelo"]):
        raise ValueError("comando-modelo inválido")
    if "comando_catalogo" in d:
        if not isinstance(d["comando_catalogo"], str) or not TI.COMANDO_CATALOGO.fullmatch(d["comando_catalogo"]):
            raise ValueError("comando do catálogo inválido")
    b = B.obter(paths, d.get("biblioteca", ""))
    if not b or b.get("tipo") != "telegram" or not b.get("ativa", True) or b.get("conversa") != d["conversa"]:
        raise ValueError("biblioteca não cadastrada ou alterada")
    return b


def _distribuidor(paths, ident, dists=None):
    """Distribuidor = biblioteca Telegram cadastrada UMA vez com um comando-modelo revisado pelo dono, sem hashes do
    torrent por jogo: a âncora é o SHA-256 do conteúdo, conferido antes de instalar. Com `comando_catalogo` vale o
    catálogo próprio da fonte (telegram_inventario); sem ele, as edições autorizadas do Commander (incorporado +
    fontes autorizadas importadas) da plataforma da biblioteca."""
    from . import catalogo_downloads as CD, telegram_inventario as TI
    did, cat_id = ident.split(".", 1)
    ds = [d for d in (_dados(paths).get("distribuidores", []) if dists is None else dists)
          if isinstance(d, dict) and d.get("id") == did]
    if len(ds) != 1:
        raise ValueError("distribuidor inexistente ou duplicado")
    d = ds[0]
    b = _base_distribuidor(paths, d)
    comando = d["comando_modelo"].replace("{catalogo_id}", cat_id)
    if not COMANDO.fullmatch(comando):
        raise ValueError("comando de entrega inválido")
    if TI.tem_catalogo(d):
        item = TI.carregar(paths, d, b).get(cat_id)
        if not item:
            raise ValueError("título não consta do catálogo da fonte")
    else:
        item = CD.item_por_id(paths, cat_id)
        if not item:
            raise ValueError("título não consta de fonte autorizada")
    item = CD._validate(item)
    if item.get("archive_member") or (b.get("plataforma") and b.get("plataforma") != item["console"]):
        raise ValueError("formato ou plataforma não suportado pelo transporte")
    fonte = {"id": ident, "biblioteca": d["biblioteca"], "conversa": d["conversa"], "modo": "bot", "comando": comando,
             "catalogo_id": cat_id, "torrent_sha256": None, "info_sha1": None, "distribuidor": did,
             "biblioteca_nome": b["nome"]}
    return fonte, {k: v for k, v in item.items() if k not in ("fonte_id", "fonte", "transporte")}


def inventario_da_biblioteca(paths, biblioteca):
    """Edições dos catálogos próprios dos distribuidores desta biblioteca: [(id do distribuidor, item)]."""
    from . import telegram_inventario as TI
    out = []
    try:
        for d in _dados(paths).get("distribuidores", []):
            if isinstance(d, dict) and d.get("biblioteca") == biblioteca["id"] and TI.tem_catalogo(d):
                try:
                    b = _base_distribuidor(paths, d)
                except (ValueError, KeyError, TypeError):
                    continue
                out += [(d["id"], item) for item in TI.carregar(paths, d, b).values()]
    except (ValueError, OSError):
        pass
    return out


def resolver(paths, ident, *, _entries=None):
    from . import bibliotecas as B, catalogo_downloads as CD
    if not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9-]{1,80}(\.[a-z0-9-]{1,100})?", ident):
        raise ValueError("identificador inválido")
    if "." in ident:
        return _distribuidor(paths, ident)
    entries = [x for x in (_config(paths) if _entries is None else _entries) if isinstance(x, dict) and x.get("id") == ident]
    if len(entries) != 1:
        raise ValueError("entrega inexistente ou duplicada")
    x = dict(entries[0])
    if not isinstance(x.get("conversa"), str) or not re.fullmatch(r"-?\d{5,20}", x["conversa"]):
        raise ValueError("exige identificador numérico da conversa")
    modo = x.get("modo", "mensagem")
    if modo == "mensagem":
        if type(x.get("mensagem")) is not int or x["mensagem"] <= 0 or "comando" in x:
            raise ValueError("mensagem inválida")
    elif modo == "bot":
        # Um comando aprovado localmente para um único item distribuível.
        # Não usa identificadores/comandos sugeridos por resultados remotos.
        if "mensagem" in x or not isinstance(x.get("comando"), str) or not re.fullmatch(
                r"/[A-Za-z][A-Za-z0-9_]{0,31}", x["comando"]):
            raise ValueError("comando de entrega inválido")
        if not x["conversa"].isdigit():
            raise ValueError("entrega dinâmica exige ID numérico de bot")
    else:
        raise ValueError("modo de entrega desconhecido")
    if not isinstance(x.get("torrent_sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", x["torrent_sha256"]):
        raise ValueError("SHA-256 do descritor inválido")
    if not isinstance(x.get("info_sha1"), str) or not re.fullmatch(r"[a-f0-9]{40}", x["info_sha1"]):
        raise ValueError("infohash inválido")
    b = B.obter(paths, x.get("biblioteca", ""))
    if not b or b.get("tipo") != "telegram" or not b.get("ativa", True) or b.get("conversa") != x["conversa"]:
        raise ValueError("biblioteca não cadastrada ou alterada")
    # Não aceita a sobreposição de catálogo feita pelo usuário nem o título da mensagem
    # como prova: apenas entradas distribuíveis incorporadas e revisão explícita do descritor.
    found = CD.item_por_id(paths, x.get("catalogo_id")) if isinstance(x.get("catalogo_id"), str) else None
    if not found:
        raise ValueError("título não consta do catálogo distribuível incorporado")
    item = CD._validate({k: v for k, v in found.items() if k not in ("fonte_id", "fonte")})
    if item.get("archive_member") or (b.get("plataforma") and b.get("plataforma") != item["console"]):
        raise ValueError("formato ou plataforma não suportado pelo transporte")
    x["biblioteca_nome"] = b["nome"]
    return x, item


def fingerprint(fonte):
    keys = ("id", "biblioteca", "conversa", "torrent_sha256", "info_sha1", "catalogo_id")
    if fonte.get("distribuidor"):
        keys += ("distribuidor",)
    # Mantém o fingerprint legado das entregas por mensagem.
    if fonte.get("modo", "mensagem") == "bot":
        keys += ("modo", "comando")
    else:
        keys += ("mensagem",)
    return hashlib.sha256(json.dumps({k: fonte[k] for k in keys}, sort_keys=True).encode()).hexdigest()


def ofertas(paths, biblioteca, oferta):
    from . import catalogo_downloads as CD
    out = []
    try:
        for x in _config(paths):
            if not isinstance(x, dict) or x.get("biblioteca") != biblioteca["id"]:
                continue
            try:
                fonte, item = resolver(paths, x["id"])
                if oferta.get("plataforma") == item["console"] and CD._key(oferta.get("titulo") or "") in {
                    CD._key(t) for t in [item["titulo"], *item.get("aliases", [])]
                }:
                    out.append({"id": fonte["id"], "titulo": item["titulo"], "plataforma": item["console"],
                                "fingerprint": fingerprint(fonte)})
            except (ValueError, OSError, KeyError, TypeError):
                continue
        chave = CD._key(oferta.get("titulo") or "")
        proprios = [(did, it) for did, it in inventario_da_biblioteca(paths, biblioteca)
                    if oferta.get("plataforma") == it["console"]
                    and chave in {CD._key(t) for t in [it["titulo"], *it.get("aliases", [])]}]
        for did, it in proprios:
            try:
                fonte, item = resolver(paths, f"{did}.{it['id']}")
            except (ValueError, OSError, KeyError, TypeError):
                continue
            if all(o["id"] != fonte["id"] for o in out):
                out.append({"id": fonte["id"], "titulo": item["titulo"], "plataforma": item["console"],
                            "fingerprint": fingerprint(fonte)})
        from . import telegram_inventario as TI
        for d in _dados(paths).get("distribuidores", []):
            if not isinstance(d, dict) or d.get("biblioteca") != biblioteca["id"] or TI.tem_catalogo(d):
                continue
            for item in CD.pesquisar(paths, oferta.get("titulo") or "", oferta.get("plataforma")):
                try:
                    fonte, item = resolver(paths, f"{d['id']}.{item['id']}")
                except (ValueError, OSError, KeyError, TypeError):
                    continue
                if all(o["id"] != fonte["id"] for o in out):
                    out.append({"id": fonte["id"], "titulo": item["titulo"], "plataforma": item["console"],
                                "fingerprint": fingerprint(fonte)})
    except (ValueError, OSError, KeyError, TypeError):
        pass
    return out


def agendar(paths, ident, expected_fingerprint=None):
    from . import catalogo_downloads as CD
    from .store import Store
    try:
        fonte, item = resolver(paths, ident)
        if expected_fingerprint is not None and fingerprint(fonte) != expected_fingerprint:
            raise ValueError("entrega alterada após a confirmação")
        store = Store(paths.db)
        try:
            op = CD.agendar(paths, store, item, telegram_id=fonte["id"], expected_fingerprint=fingerprint(fonte))
            state = store.get(op).state
        finally:
            store.close()
        return {"ok": True, "operacao": op, "estado": state,
                "texto": f"{item['titulo']}: operação {op} ({state}), origem Telegram verificada."}
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        return {"ok": False, "erro": "Não foi possível agendar a entrega Telegram verificada."}


def descritor_path(paths, fonte):
    nome = fonte["torrent_sha256"] or ("d-" + fingerprint(fonte))
    return paths.data / "telegram-verificado" / (nome + ".torrent")


def payload_path(paths, fonte, item):
    """Arquivo recebido direto pelo Telegram (sem torrent): só existe depois de conferido pelo SHA-256."""
    return paths.data / "telegram-verificado" / ("p-" + fingerprint(fonte)) / item["filename"]


def _payload_ok(paths, fonte, item):
    from . import catalogo_downloads as CD
    f = payload_path(paths, fonte, item)
    if f.is_symlink() or f.parent.is_symlink() or not f.is_file():
        return None
    if f.stat().st_size != item["size"] or CD._digest(f) != item["sha256"]:
        f.unlink()  # corrompido: pede de novo
        return None
    return f


def validar_descritor(raw, fonte, item):
    # Bencode estrito, v1, um único arquivo. Limites evitam consumo excessivo.
    if not 0 < len(raw) <= MAX_TORRENT:
        raise ValueError("descritor de tamanho inválido")
    if fonte["torrent_sha256"] is not None and hashlib.sha256(raw).hexdigest() != fonte["torrent_sha256"]:
        raise ValueError("descritor não corresponde ao SHA-256 aprovado")
    info_range = None
    def parse(pos, depth=0):
        nonlocal info_range
        if depth > 20 or pos >= len(raw):
            raise ValueError("bencode inválido")
        token = raw[pos:pos+1]
        if token == b"i":
            end = raw.index(b"e", pos+1)
            v = raw[pos+1:end]
            if not re.fullmatch(rb"0|-?[1-9][0-9]{0,18}", v):
                raise ValueError("inteiro inválido")
            return int(v), end+1
        if token.isdigit():
            end = raw.index(b":", pos)
            size = raw[pos:end]
            if not re.fullmatch(rb"0|[1-9][0-9]{0,6}", size):
                raise ValueError("comprimento inválido")
            n = int(size)
            finish = end+1+n
            if finish > len(raw):
                raise ValueError("string truncada")
            return raw[end+1:finish], finish
        if token not in (b"d", b"l"):
            raise ValueError("bencode inválido")
        out = {} if token == b"d" else []
        pos += 1
        previous = None
        while pos < len(raw) and raw[pos:pos+1] != b"e":
            if token == b"d":
                key, pos = parse(pos, depth+1)
                if not isinstance(key, bytes) or (previous is not None and key <= previous):
                    raise ValueError("chave inválida/duplicada")
                previous = key
                start = pos
                value, pos = parse(pos, depth+1)
                out[key] = value
                if depth == 0 and key == b"info":
                    info_range = (start, pos)
            else:
                value, pos = parse(pos, depth+1)
                out.append(value)
        if pos >= len(raw):
            raise ValueError("bencode truncado")
        return out, pos+1
    meta, end = parse(0)
    if end != len(raw) or not isinstance(meta, dict) or info_range is None:
        raise ValueError("descritor inválido")
    info = meta.get(b"info")
    if not isinstance(info, dict) or any(k in info for k in (b"files", b"file tree", b"meta version")):
        raise ValueError("somente torrent v1 de arquivo único")
    if info.get(b"name") != item["filename"].encode() or info.get(b"length") != item["size"]:
        raise ValueError("nome ou tamanho não corresponde ao catálogo")
    if b"name.utf-8" in info and info[b"name.utf-8"] != info[b"name"]:
        raise ValueError("nome alternativo divergente")
    plen, pieces = info.get(b"piece length"), info.get(b"pieces")
    if type(plen) is not int or plen <= 0 or not isinstance(pieces, bytes) or len(pieces) != 20 * ((item["size"]+plen-1)//plen):
        raise ValueError("peças inválidas")
    start, finish = info_range
    infohash = hashlib.sha1(raw[start:finish]).hexdigest()
    if fonte["info_sha1"] is not None and infohash != fonte["info_sha1"]:
        raise ValueError("infohash divergente")
    return infohash


def baixar(paths, ident, expected, expected_fingerprint):
    from . import bibliotecas as B, catalogo_downloads as CD, syncer
    from .qbt import Qbt
    fonte, item = resolver(paths, ident)
    if item != expected or fingerprint(fonte) != expected_fingerprint:
        raise ValueError("catálogo mudou desde a aprovação")
    descriptor = descritor_path(paths, fonte)
    descriptor.parent.mkdir(parents=True, exist_ok=True)
    if descriptor.is_symlink() or descriptor.parent.is_symlink():
        raise ValueError("cache inseguro")
    direto = _payload_ok(paths, fonte, item)
    if direto:  # o bot mandou o próprio arquivo, já conferido: não passa pelo qBittorrent
        return direto
    if not descriptor.exists():
        with OperationLock(paths.state / "telegram-verified.lock", "tg-verified", "telegram", timeout=10):
            if not descriptor.exists():
                reply = B.telegram(paths, "documento_verificado", {"id": ident}, timeout=150)
                direto = _payload_ok(paths, fonte, item)
                if direto:
                    return direto
                if not reply.get("ok") or not descriptor.is_file():
                    raise OSError("documento Telegram indisponível")
    if descriptor.stat().st_size > MAX_TORRENT:
        raise ValueError("descritor excede limite")
    raw = descriptor.read_bytes()
    infohash = validar_descritor(raw, fonte, item)
    fonte = dict(fonte, info_sha1=infohash)
    root = Path(syncer._cfg(paths)["downloads_root"]).expanduser().resolve()
    stage = root / TAG / fonte["info_sha1"]
    stage.mkdir(parents=True, exist_ok=True)
    if stage.is_symlink() or stage.parent.is_symlink():
        raise ValueError("diretório de quarentena inseguro")
    target = stage / item["filename"]
    if target.is_symlink():
        raise ValueError("arquivo de quarentena inseguro")
    q = Qbt.from_paths(paths)
    matches = [t for t in q.torrents(tag=TAG) if t.get("hash") == fonte["info_sha1"]]
    if not matches:
        if any(t.get("hash") == fonte["info_sha1"] for t in q.torrents()):
            raise ValueError("torrent já existe no fluxo normal; não será reutilizado")
        if shutil.disk_usage(stage).free < item["size"]:
            raise OSError("espaço insuficiente")
        # Tag independente: o syncer normal NÃO importa antes de conferirmos o payload.
        q.add_file(raw, "verificado.torrent", "", str(stage), extra_tags=TAG, managed=False)
        return None
    t = matches[0]
    if "deck-commander" in {tag.strip() for tag in (t.get("tags") or "").split(",")}:
        raise ValueError("torrent já pertence ao fluxo normal")
    if t.get("state") in {"error", "missingFiles", "unknown"}:
        raise OSError("qBittorrent não conseguiu baixar")
    if float(t.get("progress", 0)) < 1:
        return None
    if not target.is_file() or Path(t.get("content_path") or "").resolve() != target.resolve():
        raise ValueError("destino divergente")
    if target.stat().st_size != item["size"] or CD._digest(target) != item["sha256"]:
        q.pause([fonte["info_sha1"]])
        raise ValueError("payload diverge do catálogo; não instalado")
    return target
