"""Fila JSON atômica, retomável e limitada para etapas de engenharia."""
from __future__ import annotations

import time
import uuid
from pathlib import Path

from ..arquivo_json import gravar, ler

PENDENTE = "PENDENTE"
EM_EXECUCAO = "EM_EXECUCAO"
PAUSADA = "PAUSADA"
CANCELADA = "CANCELADA"
CONCLUIDA = "CONCLUIDA"
FALHOU = "FALHOU"


def _arquivo(paths) -> Path:
    return paths.state / "native/fila.json"


def _ler(paths) -> list[dict]:
    return ler(_arquivo(paths), [])


def _gravar(paths, tarefas: list[dict]) -> None:
    gravar(_arquivo(paths), tarefas)


def pedir(paths, projeto: str, edicao: str, etapa: str, *, prioridade: int = 0, max_tentativas: int = 3,
          comando: list[str] | None = None, dependencias: list[str] | None = None) -> dict:
    """Inclui uma unidade idempotente por jogo/edição/etapa, ou retorna a pendente existente."""
    if max_tentativas < 1:
        raise ValueError("max_tentativas deve ser ao menos 1")
    tarefas = _ler(paths)
    dependencias = list(dict.fromkeys(dependencias or []))
    ids = {tarefa["id"] for tarefa in tarefas}
    desconhecidas = set(dependencias) - ids
    if desconhecidas:
        raise ValueError("dependência nativa desconhecida")
    chave = (projeto, edicao, etapa)
    for tarefa in tarefas:
        if tuple(tarefa[parte] for parte in ("projeto", "edicao", "etapa")) == chave and tarefa["estado"] not in (CANCELADA, CONCLUIDA):
            # Uma solicitação anterior pode ter sido criada para planejar a
            # etapa; completar o comando depois deve permitir que ela rode.
            if comando and not tarefa.get("comando"):
                tarefa.update(comando=comando, atualizado_em=time.time())
                _gravar(paths, tarefas)
            return tarefa
    agora = time.time()
    tarefa = {"id": uuid.uuid4().hex, "projeto": projeto, "edicao": edicao, "etapa": etapa, "prioridade": prioridade,
              "estado": PENDENTE, "tentativas": 0, "max_tentativas": max_tentativas, "criado_em": agora,
              "atualizado_em": agora, "lease_ate": None, "worker": None, "ultimo_progresso": agora, "checkpoint": None,
              "erro": None, "comando": comando, "dependencias": dependencias}
    tarefas.append(tarefa)
    _gravar(paths, tarefas)
    return tarefa


def listar(paths) -> list[dict]:
    return _ler(paths)


def _tarefa(tarefas: list[dict], tarefa_id: str) -> dict:
    for tarefa in tarefas:
        if tarefa["id"] == tarefa_id:
            return tarefa
    raise ValueError(f"tarefa nativa desconhecida: {tarefa_id}")


def recuperar_leases(paths, *, agora: float | None = None) -> list[str]:
    agora = time.time() if agora is None else agora
    tarefas = _ler(paths)
    recuperadas = []
    for tarefa in tarefas:
        if tarefa["estado"] == EM_EXECUCAO and tarefa.get("lease_ate", 0) <= agora:
            tarefa.update(estado=PENDENTE, worker=None, lease_ate=None, atualizado_em=agora, erro="lease expirado; retomável")
            recuperadas.append(tarefa["id"])
    if recuperadas:
        _gravar(paths, tarefas)
    return recuperadas


def reservar(paths, worker: str, *, lease_segundos: int = 300, agora: float | None = None) -> dict | None:
    if lease_segundos <= 0:
        raise ValueError("lease_segundos deve ser positivo")
    agora = time.time() if agora is None else agora
    recuperar_leases(paths, agora=agora)
    tarefas = _ler(paths)
    concluidas = {t["id"] for t in tarefas if t["estado"] == CONCLUIDA}
    candidatas = [t for t in tarefas if t["estado"] == PENDENTE and t["tentativas"] < t["max_tentativas"]
                  and set(t.get("dependencias", [])).issubset(concluidas)]
    if not candidatas:
        return None
    tarefa = min(candidatas, key=lambda t: (-t["prioridade"], t["criado_em"]))
    tarefa.update(estado=EM_EXECUCAO, worker=worker, lease_ate=agora + lease_segundos, atualizado_em=agora, ultimo_progresso=agora)
    _gravar(paths, tarefas)
    return tarefa


def heartbeat(paths, tarefa_id: str, worker: str, *, lease_segundos: int = 300, checkpoint: str | None = None, agora: float | None = None) -> dict:
    agora = time.time() if agora is None else agora
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] != EM_EXECUCAO or tarefa["worker"] != worker:
        raise ValueError("heartbeat recusado: worker não possui a lease")
    tarefa.update(lease_ate=agora + lease_segundos, atualizado_em=agora, ultimo_progresso=agora)
    if checkpoint is not None:
        tarefa["checkpoint"] = checkpoint
    _gravar(paths, tarefas)
    return tarefa


def concluir(paths, tarefa_id: str, worker: str) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] != EM_EXECUCAO or tarefa["worker"] != worker:
        raise ValueError("conclusão recusada: worker não possui a lease")
    tarefa.update(estado=CONCLUIDA, worker=None, lease_ate=None, atualizado_em=time.time())
    _gravar(paths, tarefas)
    return tarefa


def falhar(paths, tarefa_id: str, worker: str, erro: str) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] != EM_EXECUCAO or tarefa["worker"] != worker:
        raise ValueError("falha recusada: worker não possui a lease")
    tentativas = tarefa["tentativas"] + 1
    estado = PENDENTE if tentativas < tarefa["max_tentativas"] else FALHOU
    tarefa.update(estado=estado, tentativas=tentativas, worker=None, lease_ate=None, atualizado_em=time.time(), erro=erro)
    _gravar(paths, tarefas)
    return tarefa


def pausar(paths, tarefa_id: str) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] in (CONCLUIDA, CANCELADA):
        raise ValueError("não é possível pausar tarefa terminal")
    tarefa.update(estado=PAUSADA, worker=None, lease_ate=None, atualizado_em=time.time())
    _gravar(paths, tarefas); return tarefa


def retomar(paths, tarefa_id: str) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] != PAUSADA:
        raise ValueError("só uma tarefa pausada pode ser retomada")
    tarefa.update(estado=PENDENTE, atualizado_em=time.time())
    _gravar(paths, tarefas); return tarefa


def cancelar(paths, tarefa_id: str) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] == CONCLUIDA:
        raise ValueError("não é possível cancelar tarefa concluída")
    tarefa.update(estado=CANCELADA, worker=None, lease_ate=None, atualizado_em=time.time())
    _gravar(paths, tarefas); return tarefa


def sem_progresso(paths, *, limite_segundos: int, agora: float | None = None) -> list[dict]:
    agora = time.time() if agora is None else agora
    return [t for t in _ler(paths) if t["estado"] == EM_EXECUCAO and agora - t["ultimo_progresso"] > limite_segundos]
