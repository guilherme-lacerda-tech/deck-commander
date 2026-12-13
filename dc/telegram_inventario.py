"""Catálogo próprio de uma biblioteca Telegram autorizada (distribuidor com `comando_catalogo`).

O dono cadastra o bot UMA vez como distribuidor, com o comando que devolve o catálogo; esse cadastro é a
autorização da fonte (não há confirmação por jogo). O Commander manda esse comando, recebe do PRÓPRIO bot (ID numérico
conferido) um documento `dc-catalogo` e importa sozinho as edições: sem cadastro por jogo e sem digitar hashes.

Contrato do documento (JSON, até 2 MiB, enviado como arquivo pelo bot):
    {"formato": "dc-catalogo", "version": 1,
     "games": [{"id": "meu-jogo", "titulo": "Meu Jogo", "console": "gba", "filename": "Meu Jogo.gba",
                "size": 123456, "sha256": "<64 hex do arquivo do jogo>", "license": "texto da licença/permissão",
                "source_url": "https://página da obra ou da permissão", "aliases": [...], "versao": "1.0"}]}

Procedência e integridade (as mesmas do resto do download):
- documento só do bot cadastrado, na conversa cadastrada; o vínculo (bot, biblioteca, comando) fica gravado e um
  cadastro alterado invalida o inventário;
- cada edição passa pelo mesmo `_validate` do catálogo (nome seguro, extensão da plataforma, sem compactado, tamanho
  limitado, SHA-256), traz licença e página de procedência HTTPS e precisa ser da plataforma da biblioteca;
- o SHA-256 é o declarado pela fonte ANTES do download; o descritor .torrent é conferido (nome, tamanho, peças) e o
  jogo baixado só é instalado se o SHA-256 bater (telegram_catalogo.baixar).
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

from .arquivo_json import gravar, ler
from .lock import OperationLock

FORMATO = "dc-catalogo"
MAX_DOC = 2 * 1024 * 1024
MAX_ITENS = 5000
CAMPOS = {"id", "titulo", "filename", "console", "size", "sha256", "license", "source_url", "aliases", "versao"}
COMANDO_CATALOGO = re.compile(r"/[A-Za-z][A-Za-z0-9_]{0,31}")


def pasta(paths) -> Path:
    return Path(paths.data) / "telegram-inventario"


def _arq(paths, did: str) -> Path:
    return pasta(paths) / f"{did}.json"


def recebido_path(paths, did: str) -> Path:
    """Onde a sessão do Telegram grava o documento recebido (o processo principal valida antes de usar)."""
    return pasta(paths) / f"{did}.recebido.json"


def tem_catalogo(d: dict) -> bool:
    return isinstance(d, dict) and bool(d.get("comando_catalogo"))


def _vinculo(d: dict) -> dict:
    return {"distribuidor": d["id"], "biblioteca": d["biblioteca"], "conversa": d["conversa"],
            "comando_catalogo": d["comando_catalogo"]}


def validar_documento(raw: bytes, b: dict) -> tuple[list[dict], int]:
    """Documento do bot -> edições válidas (já no formato do catálogo) e quantas foram recusadas."""
    from . import catalogo_downloads as CD
    if not 0 < len(raw) <= MAX_DOC:
        raise ValueError("catálogo da fonte com tamanho inválido")
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ValueError("catálogo da fonte não é JSON válido") from None
    if not isinstance(doc, dict) or doc.get("formato") != FORMATO or doc.get("version") != 1 \
            or not isinstance(doc.get("games"), list):
        raise ValueError("catálogo da fonte fora do formato dc-catalogo v1")
    if len(doc["games"]) > MAX_ITENS:
        raise ValueError("catálogo da fonte grande demais")
    itens, ids, conteudos, recusados = [], set(), set(), 0
    for g in doc["games"]:
        try:
            if not isinstance(g, dict) or set(g) - CAMPOS:
                raise ValueError("campos desconhecidos")
            g = dict(g)
            g.setdefault("console", b.get("plataforma"))
            if g["console"] != b.get("plataforma"):
                raise ValueError("plataforma diferente da biblioteca")
            if not isinstance(g.get("source_url"), str):
                raise ValueError("sem página de procedência")
            if "aliases" in g and not (isinstance(g["aliases"], list) and all(isinstance(a, str) for a in g["aliases"])):
                raise ValueError("aliases inválidos")
            item = CD._validate(g | {"url": g["source_url"]})
            if item["id"] in ids or (item["console"], item["sha256"]) in conteudos:
                raise ValueError("edição repetida")
            ids.add(item["id"])
            conteudos.add((item["console"], item["sha256"]))
            itens.append(item | {"fonte": b.get("nome") or "Telegram", "transporte": "telegram"})
        except (ValueError, KeyError, TypeError):
            recusados += 1
    return itens, recusados


def _distribuidor(paths, did: str) -> tuple[dict, dict]:
    from . import telegram_catalogo as TC
    ds = [d for d in TC._dados(paths).get("distribuidores", []) if isinstance(d, dict) and d.get("id") == did]
    if len(ds) != 1 or not tem_catalogo(ds[0]):
        raise ValueError("distribuidor sem catálogo próprio")
    return ds[0], TC._base_distribuidor(paths, ds[0])


def importar(paths, did: str, telegram=None, agora: float | None = None) -> dict:
    """Pede o catálogo ao bot e grava o inventário. Falha da fonte mantém o inventário anterior."""
    from . import bibliotecas as B
    d, b = _distribuidor(paths, did)
    pasta(paths).mkdir(parents=True, exist_ok=True)
    rec = recebido_path(paths, did)
    anterior = len(carregar(paths, d, b))
    with OperationLock(Path(paths.state) / f"telegram-inventario-{did}.lock", "tg-inventario", "telegram", timeout=10):
        rec.unlink(missing_ok=True)
        r = (telegram or B.telegram)(paths, "catalogo_distribuidor", {"id": did}, timeout=150)
        if not r.get("ok") or not rec.is_file() or rec.is_symlink():
            _anotar(paths, did, erro=str(r.get("erro") or "catálogo não recebido")[:200])
            return {"ok": False, "erro": r.get("erro") or "o bot não enviou o catálogo", "mantidos": anterior}
        raw = rec.read_bytes()
        rec.unlink(missing_ok=True)
        try:
            itens, recusados = validar_documento(raw, b)
        except ValueError as e:
            _anotar(paths, did, erro=str(e))
            return {"ok": False, "erro": str(e), "mantidos": anterior}
        gravar(_arq(paths, did), {"version": 1, **_vinculo(d), "documento_sha256": hashlib.sha256(raw).hexdigest(),
                                  "atualizado": agora or time.time(), "recusados": recusados, "games": itens})
    return {"ok": True, "total": len(itens), "recusados": recusados}


def _anotar(paths, did: str, **campos) -> None:
    f = _arq(paths, did)
    d = ler(f, None)
    if not isinstance(d, dict) or d.get("version") != 1:
        d = {"version": 1, "games": []}
    gravar(f, d | campos | {"tentativa": time.time()})


def carregar(paths, d: dict, b: dict) -> dict[str, dict]:
    """Inventário do distribuidor, revalidado item a item; cadastro alterado ou arquivo mexido não passa."""
    from . import catalogo_downloads as CD
    if not tem_catalogo(d):
        return {}
    data = ler(_arq(paths, d["id"]), {})
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("games"), list) \
            or any(data.get(k) != v for k, v in _vinculo(d).items()):
        return {}
    out = {}
    for g in data["games"]:
        try:
            if g.get("console") != b.get("plataforma") or g.get("url") != g.get("source_url"):
                continue
            item = CD._validate({k: v for k, v in g.items() if k not in ("fonte", "transporte")})
            if not item.get("archive_member"):
                out.setdefault(item["id"], item | {"fonte": g.get("fonte"), "transporte": "telegram"})
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return out


def resumo(paths, d: dict) -> dict | None:
    if not tem_catalogo(d):
        return None
    data = ler(_arq(paths, d["id"]), {})
    if not isinstance(data, dict):
        return {"total": 0}
    return {"total": len(data.get("games") or []), "recusados": data.get("recusados", 0),
            "atualizado": data.get("atualizado"), "erro": data.get("erro") if data.get("tentativa", 0) >= (
                data.get("atualizado") or 0) else None}


def importar_se_preciso(paths, horas: float = 24, telegram=None) -> dict:
    """Manutenção diária: atualiza o catálogo de cada distribuidor que tem catálogo próprio."""
    from . import telegram_catalogo as TC
    rel = {}
    for d in TC._dados(paths).get("distribuidores", []):
        if not tem_catalogo(d):
            continue
        data = ler(_arq(paths, d["id"]), {})
        ultimo = max(float(data.get("atualizado") or 0), float(data.get("tentativa") or 0)) if isinstance(data, dict) else 0
        if time.time() - ultimo < horas * 3600:
            continue
        try:
            rel[d["id"]] = importar(paths, d["id"], telegram=telegram)
        except Exception as e:  # noqa: BLE001 - uma fonte fora do ar não trava as outras
            rel[d["id"]] = {"ok": False, "erro": type(e).__name__}
    return rel
