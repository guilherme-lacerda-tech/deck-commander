"""Estado seguro para a retomada do Codex exclusiva do Deck Commander.

Não lê sessões internas nem tenta descobrir cotas.  Um operador vincula uma
sessão *CLI* explicitamente e informa a próxima renovação que recebeu pelos
mecanismos oficiais.  No momento devido o chamador pode usar o argv devolvido
por :func:`decidir`; ele enfileira uma única mensagem com ``codex queue
--resume``.  A sessão do aplicativo desktop não é tratada como uma sessão CLI.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

from .arquivo_json import gravar, ler

VERSAO = 1
PARADA_MANUAL = "PARADA_MANUAL"
AGUARDANDO_COTA = "AGUARDANDO_COTA"
ENFILEIRADO = "ENFILEIRADO"
APROVACAO_HUMANA = "APROVACAO_HUMANA"
CONCLUIDA = "CONCLUIDA"
INDETERMINADO = "INDETERMINADO"
_SESSAO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,127}$")


def arquivo(paths) -> Path:
    return paths.state / "desenvolvimento/codex-retomada.json"


def padrao(projeto: str = "Deck Commander") -> dict:
    return {
        "versao": VERSAO, "projeto": projeto, "habilitado": False,
        "estado": PARADA_MANUAL, "sessao_cli": None, "proxima_tentativa_em": None,
        "mensagem": "Retome a próxima tarefa autorizada do Deck Commander usando o checkpoint e a fila local.",
        "tentativas": 0, "ultimo_evento": "não configurado", "atualizado_em": time.time(),
    }


def obter(paths) -> dict:
    estado = ler(arquivo(paths), padrao())
    if not isinstance(estado, dict) or estado.get("versao") != VERSAO:
        return padrao()
    return {**padrao(), **estado}


def _gravar(paths, estado: dict) -> dict:
    estado["atualizado_em"] = time.time()
    gravar(arquivo(paths), estado)
    return estado


def vincular(paths, sessao_cli: str, *, mensagem: str | None = None) -> dict:
    if not _SESSAO.fullmatch(sessao_cli):
        raise ValueError("identificador de sessão CLI inválido")
    estado = obter(paths)
    estado.update(sessao_cli=sessao_cli, habilitado=False, estado=PARADA_MANUAL,
                  proxima_tentativa_em=None, tentativas=0,
                  ultimo_evento="sessão CLI vinculada; aguardando ativação explícita")
    if mensagem:
        estado["mensagem"] = mensagem.strip()
    return _gravar(paths, estado)


def aguardar_cota(paths, proxima_tentativa_em: float, *, motivo: str) -> dict:
    estado = obter(paths)
    if not estado.get("sessao_cli"):
        raise ValueError("vincule uma sessão CLI antes de ativar a retomada")
    if proxima_tentativa_em <= time.time():
        raise ValueError("a próxima renovação precisa estar no futuro")
    estado.update(habilitado=True, estado=AGUARDANDO_COTA,
                  proxima_tentativa_em=proxima_tentativa_em, ultimo_evento=motivo)
    return _gravar(paths, estado)


def parar(paths, *, motivo: str = "parada manual") -> dict:
    estado = obter(paths)
    estado.update(habilitado=False, estado=PARADA_MANUAL, proxima_tentativa_em=None,
                  ultimo_evento=motivo)
    return _gravar(paths, estado)


def desvincular(paths, *, motivo: str = "sessão CLI desvinculada manualmente") -> dict:
    """Remove o alvo de retomada; exige nova vinculação explícita para reativar."""
    estado = obter(paths)
    estado.update(habilitado=False, estado=PARADA_MANUAL, sessao_cli=None,
                  proxima_tentativa_em=None, tentativas=0, ultimo_evento=motivo)
    return _gravar(paths, estado)


def decidir(paths, *, agora: float | None = None, processo_ativo: bool = False) -> dict:
    """Decide sem efeitos colaterais se uma única continuação pode ser enfileirada."""
    agora = time.time() if agora is None else agora
    estado = obter(paths)
    if not estado["habilitado"] or estado["estado"] != AGUARDANDO_COTA:
        return {"acao": "nao_retornar", "motivo": estado["estado"], "estado": estado}
    if processo_ativo:
        return {"acao": "nao_retornar", "motivo": "processo Codex já ativo", "estado": estado}
    if not estado["sessao_cli"] or not estado["proxima_tentativa_em"]:
        return {"acao": "nao_retornar", "motivo": "vínculo ou horário ausente", "estado": estado}
    if agora < estado["proxima_tentativa_em"]:
        return {"acao": "aguardar", "motivo": "renovação ainda não chegou", "estado": estado}
    return {"acao": "enfileirar", "sessao_cli": estado["sessao_cli"],
            "mensagem": estado["mensagem"], "estado": estado}


def registrar_enfileiramento(paths, *, sucesso: bool, detalhe: str) -> dict:
    """Registra uma tentativa e impede repetição automática ambígua."""
    estado = obter(paths)
    estado["tentativas"] += 1
    if sucesso:
        estado.update(estado=ENFILEIRADO, proxima_tentativa_em=None,
                      ultimo_evento=f"continuação enfileirada: {detalhe}")
    else:
        estado.update(estado=INDETERMINADO, habilitado=False, proxima_tentativa_em=None,
                      ultimo_evento=f"falha ao enfileirar: {detalhe}")
    return _gravar(paths, estado)
