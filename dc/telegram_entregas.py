"""Painel administrativo de entregas Telegram verificadas.
Usar somente através das rotas autenticadas do Commander.
"""
from __future__ import annotations

import json
import re

from . import telegram_catalogo as TC
from .arquivo_json import gravar
from .lock import OperationLock


def _arq(paths):
    return paths.config / "telegram-catalog-transport.json"


def _ler(paths):
    arq = _arq(paths)
    if not arq.exists():
        return {"version": 1, "entregas": [], "distribuidores": []}
    data = json.loads(arq.read_text("utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("entregas"), list):
        raise ValueError("configuração de transporte inválida")
    ids = set()
    for x in data["entregas"]:
        if not isinstance(x, dict) or not isinstance(x.get("id"), str) or x["id"] in ids:
            raise ValueError("configuração contém entrega inválida ou duplicada")
        ids.add(x["id"])
    dist = data.setdefault("distribuidores", [])
    if not isinstance(dist, list):
        raise ValueError("configuração de transporte inválida")
    dids = set()
    for x in dist:
        if not isinstance(x, dict) or not isinstance(x.get("id"), str) or x["id"] in dids:
            raise ValueError("configuração contém distribuidor inválido ou duplicado")
        dids.add(x["id"])
    return data


def get_entregas(paths):
    try:
        d = _ler(paths)
        return {"ok": True, "entregas": d["entregas"], "distribuidores": _com_resumo(paths, d["distribuidores"])}
    except (OSError, ValueError, TypeError):
        return {"ok": False, "erro": "Configuração de entregas ilegível ou inválida."}


def _com_resumo(paths, dists):
    from . import telegram_inventario as TI
    return [dict(d, catalogo=TI.resumo(paths, d)) if TI.tem_catalogo(d) else d for d in dists]


def post_entregas(paths, corpo):
    if not isinstance(corpo, dict):
        return {"ok": False, "erro": "Pedido inválido."}
    importar = None
    try:
        with OperationLock(paths.state / "telegram-entregas.lock", "tg-config", "telegram", timeout=10):
            data = _ler(paths)
            entries = data["entregas"]
            acao = corpo.get("acao")
            if acao == "salvar":
                raw = corpo.get("entrega")
                if not isinstance(raw, dict) or "id_original" not in corpo:
                    raise ValueError("Informe a entrega e o modo de criação/edição.")
                ident = raw.get("id")
                original = corpo["id_original"]
                if original is not None and (not isinstance(original, str) or original != ident):
                    raise ValueError("O ID não pode ser alterado.")
                existing = [x for x in entries if x["id"] == ident]
                if original is None and existing:
                    raise ValueError("Já existe uma entrega com esse ID.")
                if original is not None and not existing:
                    raise ValueError("Entrega não encontrada.")
                allowed = {"id", "biblioteca", "conversa", "modo", "mensagem", "comando",
                           "catalogo_id", "torrent_sha256", "info_sha1"}
                if set(raw) - allowed:
                    raise ValueError("Campos desconhecidos na entrega.")
                candidate = dict(raw)
                candidate.setdefault("modo", "mensagem")
                # Mesma validação da execução, aplicada à configuração candidata,
                # sem escrever no disco nem confiar no catálogo do cliente.
                TC.resolver(paths, ident, _entries=[candidate])
                data["entregas"] = [x for x in entries if x["id"] != ident] + [candidate]
            elif acao == "salvar_distribuidor":
                raw = corpo.get("distribuidor")
                if not isinstance(raw, dict) or set(raw) - {"id", "biblioteca", "conversa", "comando_modelo",
                                                            "comando_catalogo"}:
                    raise ValueError("Distribuidor inválido.")
                raw = {k: v for k, v in raw.items() if not (k == "comando_catalogo" and not v)}
                ident = raw.get("id")
                if not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9-]{1,40}", ident):
                    raise ValueError("ID do distribuidor inválido.")
                TC._base_distribuidor(paths, raw)  # mesma validação da execução
                if not raw.get("comando_catalogo"):
                    # sem catálogo próprio: precisa haver edição autorizada do Commander na plataforma
                    from . import bibliotecas as B, catalogo_downloads as CD
                    b = B.obter(paths, raw.get("biblioteca", "")) or {}
                    amostra = next((i for i in CD.autorizados(paths).values()
                                    if i["console"] == b.get("plataforma") and not i.get("archive_member")), None)
                    if not amostra:
                        raise ValueError("Nenhuma edição autorizada da plataforma desta biblioteca: informe o "
                                         "comando do catálogo do bot.")
                    TC._distribuidor(paths, f"{ident}.{amostra['id']}", dists=[raw])
                data["distribuidores"] = [x for x in data["distribuidores"] if x["id"] != ident] + [dict(raw)]
                importar = ident if raw.get("comando_catalogo") else None
            elif acao == "importar_catalogo":
                ident = corpo.get("id")
                if not any(x["id"] == ident and x.get("comando_catalogo") for x in data["distribuidores"]):
                    raise ValueError("Distribuidor sem catálogo próprio.")
                importar = ident
            elif acao == "remover_distribuidor":
                ident = corpo.get("id")
                if not any(x["id"] == ident for x in data["distribuidores"]):
                    raise ValueError("Distribuidor não encontrado.")
                data["distribuidores"] = [x for x in data["distribuidores"] if x["id"] != ident]
            elif acao == "remover":
                ident = corpo.get("id")
                if not isinstance(ident, str) or not any(x["id"] == ident for x in entries):
                    raise ValueError("Entrega não encontrada.")
                data["entregas"] = [x for x in entries if x["id"] != ident]
            else:
                raise ValueError("Ação desconhecida.")
            if acao != "importar_catalogo":
                gravar(_arq(paths), data)
        r = {"ok": True, "entregas": data["entregas"], "distribuidores": _com_resumo(paths, data["distribuidores"])}
        if importar:  # importa já o catálogo da fonte (fora da trava da configuração; demora o tempo do bot)
            from . import telegram_inventario as TI
            try:
                r["importacao"] = TI.importar(paths, importar)
            except (ValueError, OSError) as e:
                r["importacao"] = {"ok": False, "erro": str(e)[:200] if type(e) is ValueError else "falha ao importar"}
            r["distribuidores"] = _com_resumo(paths, data["distribuidores"])
        return r
    except (ValueError, TypeError, KeyError, OSError) as exc:
        # Não devolver caminhos locais ou dados de exceções de sistema.
        return {"ok": False, "erro": str(exc)[:240] if type(exc) is ValueError else "Não foi possível atualizar as entregas."}
