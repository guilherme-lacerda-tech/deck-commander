"""Cliente MTProto (Telethon) das bibliotecas do Telegram — roda no venv, chamado por dc.bibliotecas.telegram().

Regras (pedido 12/12, itens 7 e 8):
- O dono autentica pelo painel (API ID/Hash, código, senha de duas etapas). Nada disso passa pelo chat do Claude.
- Sessão e credenciais em secrets/ (0600). Revogar = log_out no Telegram + apaga a sessão.
- Só fala com conversas CADASTRADAS em data/bibliotecas.json (conferido aqui também). Nunca lista diálogos,
  nunca lê outras conversas, nunca encaminha nada a IA externa.
- Uma operação por chamada; FloodWait respeitado (espera curta ou devolve erro com o tempo pedido).

    echo '{"conversa": "...", "termo": "god"}' | venv/bin/python -m dc.telegram_fontes pesquisar
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

from .arquivo_json import gravar, ler
from .paths import get_paths


def _arqs(paths):
    return paths.secrets / "telegram-mtproto.json", paths.secrets / "telegram-mtproto"


def _cfg(paths) -> dict:
    return ler(_arqs(paths)[0], {})


def _salvar_cfg(paths, c: dict) -> None:
    arq = _arqs(paths)[0]
    gravar(arq, c)
    os.chmod(arq, 0o600)


def _cadastradas(paths) -> set[str]:
    return {str(b.get("conversa")).lower() for b in ler(paths.data / "bibliotecas.json", {}).get("bibliotecas", [])
            if b.get("tipo") == "telegram" and b.get("conversa")}


def _cliente(paths):
    from telethon import TelegramClient
    c = _cfg(paths)
    if not c.get("api_id") or not c.get("api_hash"):
        raise ValueError("informe API ID e API Hash (my.telegram.org) no painel")
    sess = _arqs(paths)[1]
    cli = TelegramClient(str(sess), int(c["api_id"]), c["api_hash"], device_model="Deck Commander",
                         system_version="SteamOS", app_version="bibliotecas", flood_sleep_threshold=30)
    return cli


def _protege(paths):
    for f in paths.secrets.glob("telegram-mtproto*"):
        try:
            os.chmod(f, 0o600)
        except OSError:
            pass


def _peer(conversa: str):
    c = str(conversa)
    return int(c) if re.fullmatch(r"-?\d+", c) else c


def _msg(m, pasta_fotos: Path | None = None) -> dict:
    botoes = []
    for linha in (m.buttons or []):
        for b in linha:
            botoes.append({"texto": b.text})
    d = {"id": m.id, "texto": m.message or "", "botoes": botoes, "editada": bool(m.edit_date),
         "data": m.date.timestamp() if m.date else None, "foto": None}
    if m.photo and pasta_fotos is not None:
        pasta_fotos.mkdir(parents=True, exist_ok=True)
        d["foto"] = str(pasta_fotos / f"{m.chat_id}_{m.id}.jpg")
    elif m.photo:
        d["foto"] = True
    return d


# ---- janela de conversa no Commander: lê, envia e toca em botões, só nas conversas cadastradas -----------------
CONVERSA_FOTOS = "telegram-conversa"


def foto_conversa(paths, conversa: str, msg_id: int) -> Path:
    nome = re.sub(r"[^A-Za-z0-9_-]", "_", str(conversa))[:64]
    return paths.state / CONVERSA_FOTOS / f"{nome}_{int(msg_id)}.jpg"


def _tipo_botao(b) -> str:
    """Pelo nome do tipo, que vale nas duas gerações do Telethon: até 1.4x (KeyboardButtonUrl/Callback/KeyboardButton)
    e 1.46+ (button.type = InlineButtonTypeUrl/InlineButtonTypeCallback/ButtonTypeDefault). Real: Deck, 13/12."""
    bt = getattr(b, "button", None)
    nome = type(getattr(bt, "type", None) or bt).__name__
    if "Url" in nome or getattr(b, "url", None):
        return "url"
    if "Callback" in nome:
        return "callback"
    if nome in ("KeyboardButton", "ButtonTypeDefault"):  # teclado de resposta: tocar manda o texto do botão
        return "texto"
    return "outro"  # telefone, localização, pagamento, jogo, inline...: não é acionado pelo Commander


def _msg_conversa(m) -> dict:
    from telethon.tl import types as T
    links = []
    for ent, txt in (m.get_entities_text() if m.message else []):
        if isinstance(ent, T.MessageEntityTextUrl):
            links.append({"texto": txt, "url": ent.url})
    linhas = [[{"texto": b.text, "tipo": _tipo_botao(b), "url": getattr(b, "url", None)} for b in linha]
              for linha in (m.buttons or [])]
    arq = None
    if m.document and not m.photo:
        arq = {"nome": getattr(m.file, "name", None) or "arquivo", "bytes": m.file.size or 0}
    return {"id": m.id, "out": bool(m.out), "texto": m.message or "", "links": links, "botoes": linhas,
            "foto": bool(m.photo), "arquivo": arq, "data": m.date.timestamp() if m.date else None,
            "editada": bool(m.edit_date)}


async def _conversa(cli, paths, conversa, d) -> dict:
    peer = _peer(conversa)
    op = d["_op"]
    if op == "conversa_enviar":
        texto = str(d.get("texto") or "").strip()
        if not texto or len(texto) > 4096:
            return {"ok": False, "erro": "mensagem vazia ou longa demais"}
        m = await cli.send_message(peer, texto)
        return {"ok": True, "id": m.id}
    if op == "conversa_clicar":
        m = await cli.get_messages(peer, ids=int(d.get("msg_id") or 0))
        i, j = int(d.get("linha", -1)), int(d.get("coluna", -1))
        if not m or not m.buttons or not (0 <= i < len(m.buttons)) or not (0 <= j < len(m.buttons[i])):
            return {"ok": False, "erro": "botão não encontrado (a mensagem mudou?)"}
        if _tipo_botao(m.buttons[i][j]) not in ("callback", "texto"):
            return {"ok": False, "erro": "esse tipo de botão não é acionado pelo Commander"}
        r = await _tocar(m, i, j)
        return {"ok": True, "resposta": getattr(r, "message", None) if r is not None else None}
    # conversa: as últimas mensagens (as nossas e as do bot), na ordem em que chegaram
    limite = max(1, min(int(d.get("limite") or 40), 100))
    out = []
    for m in reversed(await cli.get_messages(peer, limit=limite)):
        x = _msg_conversa(m)
        if m.photo:
            f = foto_conversa(paths, conversa, m.id)
            if not f.exists():
                f.parent.mkdir(parents=True, exist_ok=True)
                await cli.download_media(m, file=str(f), thumb=-1)
        out.append(x)
    return {"ok": True, "mensagens": out}


async def _tocar(m, i, j, espera_s: float = 4):
    """Toca no botão sem ficar preso: bots como as Library editam a mensagem mas não respondem ao callback, e o
    Telethon esperaria o tempo-limite inteiro (real, 13/12). O toque já foi enviado quando o prazo acaba."""
    try:
        return await asyncio.wait_for(m.click(i, j), espera_s)
    except asyncio.TimeoutError:
        return None


_PAGINA = re.compile(r"^\s*-?\s*(\d{1,3})\s*-?\s*$")


async def _ler_paginas(cli, peer, msg_id: int, desde: int = 1, quantas: int = 5, prazo_s: float = 14):
    """Lista paginada que o bot edita na mesma mensagem (botões "-1- 2 3 4"): navega até a página `desde` e junta o
    texto de até `quantas` páginas. Devolve ([(página, texto)], total de páginas visto nos botões)."""
    fim = time.monotonic() + prazo_s
    textos, total = [], 1
    m = await cli.get_messages(peer, ids=msg_id)
    for _ in range(60):
        if not m:
            break
        bts = [(int(g.group(1)), i, j, "-" in b.text) for i, ln in enumerate(m.buttons or [])
               for j, b in enumerate(ln) if (g := _PAGINA.match(b.text or ""))]
        atual = next((n for n, _, _, marcada in bts if marcada), 1)
        total = max([total, atual] + [n for n, *_ in bts])
        if desde <= atual < desde + quantas and all(pg != atual for pg, _ in textos):
            textos.append((atual, m.message or ""))
        if len(textos) >= quantas or time.monotonic() > fim:
            break
        alvo = atual + 1 if atual >= desde else desde
        cands = [x for x in bts if x[0] != atual]
        if not cands or (atual >= desde and all(x[0] != alvo for x in cands)):
            break  # acabou (a próxima página não existe)
        n, i, j, _ = min(cands, key=lambda x: (abs(x[0] - alvo), x[0]))
        antes = m.message
        toque = asyncio.ensure_future(_tocar(m, i, j))
        try:
            m2 = None
            while time.monotonic() < fim:  # espera o bot editar a mensagem com a página nova
                await asyncio.sleep(1)
                m2 = await cli.get_messages(peer, ids=msg_id)
                if m2 and m2.message != antes:
                    break
            else:
                break
        finally:
            toque.cancel()
        m = m2
    return textos, total


async def _paginas(cli, peer, msgs: list, max_paginas: int = 5, prazo_s: float = 14) -> list:
    """Pesquisa: lê as primeiras páginas da lista (até `max_paginas`) e registra quantas existem, para o resto ser
    pedido sob demanda (op "paginas") em vez de sumir em silêncio."""
    for d in msgs:
        if not re.search(r"(?i)encontrad|found", d.get("texto") or ""):
            continue
        textos, total = await _ler_paginas(cli, peer, d["id"], 1, max_paginas, prazo_s)
        if textos:
            d["texto"] = "\n\n".join(t for _, t in textos)
            d["paginas"] = textos[-1][0]
        d["paginas_total"] = total
    return msgs


async def _coletar(cli, peer, depois_de: int, espera_s: float, silencio_s: float, pasta=None) -> list:
    """Respostas da conversa após a nossa mensagem; edições reaproveitam o id (a última versão vence)."""
    fim, ultima_mudanca, vistos = time.monotonic() + espera_s, time.monotonic(), {}
    while time.monotonic() < fim:
        await asyncio.sleep(1.5)
        novas = await cli.get_messages(peer, min_id=depois_de, limit=60)
        mudou = False
        for m in novas:
            if m.out:
                continue
            assinatura = (m.message, m.edit_date)
            if vistos.get(m.id, (None, None))[0] != assinatura:
                vistos[m.id] = (assinatura, m)
                mudou = True
        if mudou:
            ultima_mudanca = time.monotonic()
        elif vistos and time.monotonic() - ultima_mudanca >= silencio_s:
            break
    out = []
    for _, m in sorted(vistos.values(), key=lambda x: x[1].id):
        d = _msg(m, pasta)
        if pasta is not None and m.photo:
            await cli.download_media(m, file=d["foto"])
        out.append(d)
    return out


async def _guardar_descritor(cli, msg, target, fonte, item):
    """Só grava depois da validação independente do descritor."""
    from . import telegram_catalogo as TC
    import tempfile
    if not msg or not msg.document or not 0 < (msg.file.size or 0) <= TC.MAX_TORRENT:
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() or target.parent.is_symlink():
        raise ValueError("cache inseguro")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        local = Path(tmp) / "descriptor.torrent"
        await cli.download_media(msg, file=str(local))
        if not local.is_file() or local.stat().st_size > TC.MAX_TORRENT:
            return False
        try:
            TC.validar_descritor(local.read_bytes(), fonte, item)
        except ValueError:
            return False
        local.replace(target)
    return True


async def _guardar_arquivo(cli, msg, fonte, item, paths):
    """O distribuidor mandou o próprio arquivo: aceito só com o tamanho e o SHA-256 do catálogo autorizado."""
    from . import telegram_catalogo as TC
    import tempfile
    if paths is None or not msg.document or (msg.file.size or 0) != item["size"]:
        return False
    alvo = TC.payload_path(paths, fonte, item)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    if alvo.is_symlink() or alvo.parent.is_symlink():
        raise ValueError("cache inseguro")
    with tempfile.TemporaryDirectory(dir=alvo.parent) as tmp:
        local = Path(tmp) / "payload"
        await cli.download_media(msg, file=str(local))
        if not local.is_file() or local.stat().st_size != item["size"]:
            return False
        h = hashlib.sha256()
        with local.open("rb") as f:
            for bloco in iter(lambda: f.read(1 << 20), b""):
                h.update(bloco)
        if h.hexdigest() != item["sha256"]:
            return False
        local.replace(alvo)
    return True


async def _entrega_dinamica(cli, entity, fonte, item, target, espera_s=45, paths=None):
    """Envia apenas comando preconfigurado para conteúdo distribuível verificado."""
    if not getattr(entity, "bot", False) or str(getattr(entity, "id", "")) != fonte["conversa"]:
        raise ValueError("fonte dinâmica não é o bot cadastrado")
    enviada = await cli.send_message(entity, fonte["comando"])
    fim = time.monotonic() + espera_s
    vistos = set()
    candidatos = 0
    while time.monotonic() < fim:
        for msg in await cli.get_messages(entity, min_id=enviada.id, limit=20):
            if (msg.id <= enviada.id or msg.id in vistos or msg.out
                    or getattr(msg, "sender_id", None) != entity.id):
                continue
            vistos.add(msg.id)
            if not msg.document:
                continue
            candidatos += 1
            if await _guardar_descritor(cli, msg, target, fonte, item):
                return True
            if await _guardar_arquivo(cli, msg, fonte, item, paths):
                return True
            if candidatos >= 8:
                return False
        await asyncio.sleep(1)
    return False


async def _catalogo_dinamico(cli, entity, d, target, espera_s=60):
    """Pede o catálogo próprio ao bot cadastrado e grava o primeiro documento JSON dele (validado depois)."""
    from . import telegram_inventario as TI
    import tempfile
    if not getattr(entity, "bot", False) or str(getattr(entity, "id", "")) != d["conversa"]:
        raise ValueError("fonte do catálogo não é o bot cadastrado")
    enviada = await cli.send_message(entity, d["comando_catalogo"])
    fim = time.monotonic() + espera_s
    vistos = set()
    while time.monotonic() < fim:
        for msg in await cli.get_messages(entity, min_id=enviada.id, limit=20):
            if (msg.id <= enviada.id or msg.id in vistos or msg.out
                    or getattr(msg, "sender_id", None) != entity.id):
                continue
            vistos.add(msg.id)
            if not msg.document or not 0 < (msg.file.size or 0) <= TI.MAX_DOC:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
                local = Path(tmp) / "catalogo.json"
                await cli.download_media(msg, file=str(local))
                if local.is_file() and 0 < local.stat().st_size <= TI.MAX_DOC:
                    local.replace(target)
                    return True
        await asyncio.sleep(1)
    return False


async def _executar(paths, op: str, d: dict) -> dict:
    from telethon import errors
    if op == "configurar":
        if not re.fullmatch(r"\d{3,12}", str(d.get("api_id", ""))) or not re.fullmatch(r"[0-9a-f]{32}", str(d.get("api_hash", ""))):
            return {"ok": False, "erro": "API ID (números) e API Hash (32 caracteres hexadecimais) de my.telegram.org"}
        _salvar_cfg(paths, {**_cfg(paths), "api_id": int(d["api_id"]), "api_hash": d["api_hash"]})
        return {"ok": True}
    if op == "estado" and not _cfg(paths).get("api_id"):
        return {"ok": True, "configurada": False, "autenticada": False}
    cli = _cliente(paths)
    await cli.connect()
    try:
        return await _operar(cli, paths, op, d)
    finally:
        await cli.disconnect()
        _protege(paths)


# Operações que mexem na autenticação: só no processo dedicado (o serviço persistente recusa).
ADMIN = {"configurar", "enviar_codigo", "confirmar", "senha", "revogar"}
ENVIAM = {"pesquisar", "cover", "baixar", "conversa_enviar", "conversa_clicar", "testar", "paginas"}
_TRAVAS_CONV: dict = {}


def _trava_conv(conversa) -> "asyncio.Lock":
    """Uma operação que envia por vez em cada conversa (pesquisa, toque, envio manual): as respostas de um bot não
    se misturam entre pedidos. Leitura não usa. Conversas diferentes seguem em paralelo."""
    return _TRAVAS_CONV.setdefault(str(conversa).lstrip("@").lower(), asyncio.Lock())


async def _operar(cli, paths, op: str, d: dict) -> dict:
    """Operações com um cliente já conectado (processo dedicado ou serviço persistente)."""
    from telethon import errors
    try:
        if op in ENVIAM and d.get("conversa"):
            async with _trava_conv(d["conversa"]):
                return await _operar_corpo(cli, paths, op, d)
        return await _operar_corpo(cli, paths, op, d)
    except errors.FloodWaitError as e:
        return {"ok": False, "erro": f"o Telegram pediu para esperar {e.seconds} s (limite de uso)",
                "espera_s": e.seconds}
    except (errors.RPCError, ValueError) as e:
        return {"ok": False, "erro": str(e)[:300]}


async def _operar_corpo(cli, paths, op: str, d: dict) -> dict:
    from telethon import errors
    if op == "estado":
        auth = await cli.is_user_authorized()
        return {"ok": True, "configurada": True, "autenticada": auth,
                "aguardando_codigo": bool(_cfg(paths).get("phone_code_hash")) and not auth}
    if op == "enviar_codigo":
        tel = re.sub(r"[^\d+]", "", str(d.get("telefone", "")))
        if len(tel) < 10:
            return {"ok": False, "erro": "telefone com DDI, ex.: +55 11 9…"}
        r = await cli.send_code_request(tel)
        _salvar_cfg(paths, {**_cfg(paths), "telefone": tel, "phone_code_hash": r.phone_code_hash})
        return {"ok": True, "texto": "Código enviado pelo Telegram. Digite no painel."}
    if op == "confirmar":
        c = _cfg(paths)
        try:
            await cli.sign_in(c.get("telefone"), str(d.get("codigo", "")).strip(), phone_code_hash=c.get("phone_code_hash"))
        except errors.SessionPasswordNeededError:
            return {"ok": True, "precisa_senha": True}
        _salvar_cfg(paths, {k: v for k, v in c.items() if k != "phone_code_hash"})
        return {"ok": True, "autenticada": True}
    if op == "senha":
        await cli.sign_in(password=str(d.get("senha", "")))
        _salvar_cfg(paths, {k: v for k, v in _cfg(paths).items() if k != "phone_code_hash"})
        return {"ok": True, "autenticada": True}
    if op == "revogar":
        if await cli.is_user_authorized():
            await cli.log_out()
        return {"ok": True, "texto": "Sessão revogada no Telegram e apagada daqui."}
    if not await cli.is_user_authorized():
        return {"ok": False, "erro": "Telegram não autenticado: faça a autenticação no painel"}
    if op == "conversas":
        # pedido do dono (12/12): escolher da lista em vez de digitar. Só bots e canais: pessoas e grupos nunca
        # aparecem, e nenhuma mensagem é lida aqui (só nome e @ de cada diálogo).
        out = []
        async for dg in cli.iter_dialogs(limit=400):
            e = dg.entity
            bot = bool(getattr(e, "bot", False))
            canal = bool(getattr(e, "broadcast", False))
            if not (bot or canal):
                continue
            out.append({"id": str(dg.id), "username": getattr(e, "username", None) or "",
                        "titulo": dg.name or "", "tipo": "bot" if bot else "canal"})
        return {"ok": True, "conversas": out}
    if op == "amostras":  # só as conversas que o dono vai aprovar (bots/canais com nome de plataforma)
        out = {}
        for c in [str(x) for x in (d.get("conversas") or [])][:40]:
            try:
                e = await cli.get_entity(_peer(c))
                if not (getattr(e, "bot", False) or getattr(e, "broadcast", False)):
                    continue
                out[c] = [_msg(m) for m in await cli.get_messages(e, limit=15) if not m.out]
            except (errors.RPCError, ValueError):
                out[c] = []
        return {"ok": True, "amostras": out}
    if op == "documento_verificado":
        from . import telegram_catalogo as TC
        fonte, item = TC.resolver(paths, d.get("id"))
        if fonte["conversa"].lower() not in _cadastradas(paths):
            return {"ok": False, "erro": "conversa não cadastrada"}
        entity = await cli.get_entity(_peer(fonte["conversa"]))
        if not (getattr(entity, "bot", False) or getattr(entity, "broadcast", False)):
            return {"ok": False, "erro": "fonte não é bot ou canal"}
        target = TC.descritor_path(paths, fonte)
        if fonte.get("modo", "mensagem") == "bot":
            ok = await _entrega_dinamica(cli, entity, fonte, item, target, espera_s=90, paths=paths)
        else:
            msg = await cli.get_messages(entity, ids=fonte["mensagem"])
            ok = await _guardar_descritor(cli, msg, target, fonte, item)
        if not ok:
            return {"ok": False, "erro": "nem torrent nem arquivo verificado recebido"}
        return {"ok": True}
    if op == "catalogo_distribuidor":
        from . import telegram_inventario as TI
        dist, _b = TI._distribuidor(paths, str(d.get("id") or ""))
        if dist["conversa"].lower() not in _cadastradas(paths):
            return {"ok": False, "erro": "conversa não cadastrada"}
        entity = await cli.get_entity(_peer(dist["conversa"]))
        if not await _catalogo_dinamico(cli, entity, dist, TI.recebido_path(paths, dist["id"])):
            return {"ok": False, "erro": "o bot não enviou o catálogo (documento JSON)"}
        return {"ok": True}
    if op == "paginas":  # "carregar mais" de uma lista paginada da pesquisa
        conversa = str(d.get("conversa") or "").lstrip("@")
        if conversa.lower() not in _cadastradas(paths):
            return {"ok": False, "erro": "conversa não cadastrada"}
        desde = max(1, int(d.get("desde") or 2))
        textos, total = await _ler_paginas(cli, _peer(conversa), int(d.get("msg_id") or 0), desde,
                                           max(1, min(int(d.get("quantas") or 5), 10)), 25)
        return {"ok": True, "mensagens": [{"id": int(d.get("msg_id") or 0), "texto": "\n\n".join(t for _, t in textos),
                                           "paginas": textos[-1][0] if textos else desde - 1,
                                           "paginas_total": total, "botoes": []}]}
    if op == "pesquisar_varias":  # um cliente, todos os bots ao mesmo tempo (a sessão é uma só)
        cad = _cadastradas(paths)

        async def uma(p):
            c = str(p.get("conversa") or "").lstrip("@")
            if c.lower() not in cad:
                return c, {"ok": False, "erro": "conversa não cadastrada"}
            try:
                peer = _peer(c)
                texto = str(p.get("comando") or "{q}").replace("{q}", str(p.get("termo", "")).strip())[:200]
                async with _trava_conv(c):
                    enviada = await cli.send_message(peer, texto)
                    msgs = await _coletar(cli, peer, enviada.id, float(p.get("espera_s", 20)),
                                          float(p.get("silencio_s", 4)))
                    msgs = await _paginas(cli, peer, msgs)
                return c, {"ok": True, "mensagens": msgs}
            except Exception as e:  # noqa: BLE001 - um bot fora do ar não derruba os outros
                return c, {"ok": False, "erro": f"{type(e).__name__}: {e}"[:200]}
        pares = await asyncio.gather(*(uma(p) for p in (d.get("pedidos") or [])[:30]))
        return {"ok": True, "resultados": dict(pares)}
    conversa = str(d.get("conversa") or "").lstrip("@")
    if op in ("conversa", "conversa_enviar", "conversa_clicar"):
        if conversa.lower() not in _cadastradas(paths):
            return {"ok": False, "erro": "conversa não cadastrada: só falo com as que você cadastrou"}
        return await _conversa(cli, paths, conversa, d | {"_op": op})
    if op == "sugerir":
        e = await cli.get_entity(_peer(conversa))
        if not (getattr(e, "bot", False) or getattr(e, "broadcast", False)):
            return {"ok": False, "erro": "só bots e canais podem virar biblioteca"}
        ms = await cli.get_messages(e, limit=40)
        return {"ok": True, "titulo": getattr(e, "title", None) or getattr(e, "first_name", "") or conversa,
                "username": getattr(e, "username", None) or "", "bot": bool(getattr(e, "bot", False)),
                "mensagens": [_msg(m) for m in ms if not m.out]}
    if conversa.lower() not in _cadastradas(paths):
        return {"ok": False, "erro": "conversa não cadastrada: só falo com as que você cadastrou"}
    peer = _peer(conversa)
    if op == "testar":
        e = await cli.get_entity(peer)
        return {"ok": True, "nome": getattr(e, "title", None) or getattr(e, "first_name", "") or conversa,
                "bot": bool(getattr(e, "bot", False))}
    if op == "pesquisar":
        texto = str(d.get("comando") or "{q}").replace("{q}", str(d.get("termo", "")).strip())[:200]
        enviada = await cli.send_message(peer, texto)
        msgs = await _coletar(cli, peer, enviada.id, float(d.get("espera_s", 20)), float(d.get("silencio_s", 4)))
        return {"ok": True, "mensagens": await _paginas(cli, peer, msgs)}
    if op == "cover":
        pasta = Path(d["pasta_fotos"]) if d.get("pasta_fotos") else None
        if d.get("comando"):
            enviada = await cli.send_message(peer, str(d["comando"])[:200])
            ref = enviada.id
        else:
            m = await cli.get_messages(peer, ids=int(d.get("msg_id") or 0))
            if not m or d.get("botao") is None:
                return {"ok": False, "erro": "mensagem/botão de cover não encontrado"}
            ref = max(m.id, (await cli.get_messages(peer, limit=1))[0].id)
            await m.click(int(d["botao"]))
        msgs = await _coletar(cli, peer, ref, 25, 4, pasta)
        return {"ok": True, "mensagens": msgs}
    if op == "baixar":
        alvo = Path(d["destino"]).expanduser()
        if not str(alvo.resolve()).startswith(str(Path.home().resolve())):
            return {"ok": False, "erro": "destino fora de /home/deck"}
        if d.get("comando"):
            ref = (await cli.send_message(peer, str(d["comando"])[:200])).id
        else:
            m = await cli.get_messages(peer, ids=int(d.get("msg_id") or 0))
            if not m or d.get("botao") is None:
                return {"ok": False, "erro": "mensagem/botão de download não encontrado"}
            ref = (await cli.get_messages(peer, limit=1))[0].id
            await m.click(int(d["botao"]))
        fim = time.monotonic() + float(d.get("espera_s", 180))
        doc = None
        while time.monotonic() < fim and doc is None:
            await asyncio.sleep(3)
            for m in await cli.get_messages(peer, min_id=ref, limit=30):
                if not m.out and m.document:
                    doc = m
                    break
        if doc is None:
            return {"ok": False, "erro": "a fonte não enviou arquivo (pode ter pedido outra etapa: veja a conversa)"}
        alvo.mkdir(parents=True, exist_ok=True)
        nome = re.sub(r"[/\\]", "_", doc.file.name or f"arquivo_{doc.id}{doc.file.ext or ''}")
        tmp = alvo / (nome + ".dc-parcial")
        await cli.download_media(doc, file=str(tmp))
        import hashlib
        h = hashlib.sha256()
        with tmp.open("rb") as f:
            for bloco in iter(lambda: f.read(1 << 20), b""):
                h.update(bloco)
        final = alvo / nome
        tmp.rename(final)
        return {"ok": True, "arquivo": str(final), "bytes": final.stat().st_size, "sha256": h.hexdigest()}
    if op == "recentes":
        ms = await cli.get_messages(peer, limit=min(int(d.get("limite", 40)), 100))
        return {"ok": True, "mensagens": [_msg(m) for m in ms if not m.out]}
    return {"ok": False, "erro": "operação desconhecida"}


def main(argv: list[str]) -> int:
    paths = get_paths().ensure()
    op = argv[0] if argv else "estado"
    try:
        d = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        d = {}
    if op == "revogar":
        r = asyncio.run(_executar(paths, op, d)) if _cfg(paths).get("api_id") else {"ok": True}
        for f in paths.secrets.glob("telegram-mtproto*"):
            if f.suffix != ".json":
                f.unlink(missing_ok=True)
        c = _cfg(paths)
        _salvar_cfg(paths, {k: v for k, v in c.items() if k in ("api_id", "api_hash")}) if c else None
    else:
        try:
            r = asyncio.run(_executar(paths, op, d))
        except ModuleNotFoundError:
            r = {"ok": False, "erro": "Telethon não instalado no venv do Commander"}
        except ValueError as e:
            r = {"ok": False, "erro": str(e)}
    print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
