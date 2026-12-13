"""Fila JSON atômica, retomável e limitada para etapas de engenharia."""
from __future__ import annotations

import functools
import json
import os
import threading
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

# leitura-modificação-gravação da fila é serializada entre threads do mesmo processo (worker com slots)
_TRAVA = threading.RLock()
_LOCAL = threading.local()


# Espera pela trava entre PROCESSOS. LK_LOCK do msvcrt desiste após 10 tentativas de 1 s com
# "OSError 36: Resource deadlock avoided" (derrubou slots e o publicador em 13/12 com 6 processos
# disputando uma fila de 2,9 MB). Aqui: tentativas não bloqueantes com espera crescente, por até
# TRAVA_ESPERA_S; só então um TimeoutError explícito (nunca o falso "deadlock").
TRAVA_ESPERA_S = float(os.environ.get("DC_FILA_TRAVA_ESPERA_S", "600"))


def _travar_arquivo(f, msvcrt, espera_s: float | None = None) -> None:
    limite = time.monotonic() + (TRAVA_ESPERA_S if espera_s is None else espera_s)
    pausa = 0.02
    while True:
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            if time.monotonic() >= limite:
                raise TimeoutError(f"fila ocupada por outro processo há mais de {espera_s or TRAVA_ESPERA_S:.0f} s")
            time.sleep(pausa)
            pausa = min(pausa * 1.5, 0.5)


def _serializado(fn):
    @functools.wraps(fn)
    def envolto(*a, **k):
        with _TRAVA:
            if getattr(_LOCAL, 'dentro', False) or os.name != 'nt':
                return fn(*a, **k)
            import msvcrt
            paths = a[0] if a else k['paths']
            lock = paths.state / 'native' / 'fila.lock'
            lock.parent.mkdir(parents=True, exist_ok=True)
            with lock.open('a+b') as f:
                f.seek(0, 2)
                if f.tell() == 0:
                    f.write(b'0'); f.flush()
                _travar_arquivo(f, msvcrt)
                _LOCAL.dentro = True
                try:
                    return fn(*a, **k)
                finally:
                    _LOCAL.dentro = False
                    f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    return envolto


def _arquivo(paths) -> Path:
    return paths.state / "native/fila.json"


def _ler(paths) -> list[dict]:
    """Fila inexistente = vazia. Fila existente mas ilegível naquele instante (troca atômica em curso no
    Windows) NUNCA vira lista vazia: isso apagaria a fila inteira na gravação seguinte. Tenta de novo."""
    p = _arquivo(paths)
    limite = time.monotonic() + 30
    while True:
        if not p.exists():
            return []
        try:
            dados = json.loads(p.read_text("utf-8"))
            if isinstance(dados, list):
                return dados
            raise ValueError("fila não é uma lista")
        except (OSError, ValueError):
            if time.monotonic() >= limite:
                raise
            time.sleep(0.1)


def _gravar(paths, tarefas: list[dict]) -> None:
    gravar(_arquivo(paths), tarefas)


@_serializado
def pedir(paths, projeto: str, edicao: str, etapa: str, *, prioridade: int = 0, max_tentativas: int = 3,
          comando: list[str] | None = None, dependencias: list[str] | None = None,
          entradas: list[str] | None = None, saidas: list[str] | None = None,
          criterios_aceite: list[str] | None = None, orcamento: dict | None = None,
          recurso_preferido: str | None = None, frente: str | None = None, extras: dict | None = None) -> dict:
    """Inclui uma unidade idempotente por jogo/edição/etapa, ou retorna a pendente existente."""
    if max_tentativas < 1:
        raise ValueError("max_tentativas deve ser ao menos 1")
    tarefas = _ler(paths)
    dependencias = list(dict.fromkeys(dependencias or []))
    entradas = list(dict.fromkeys(entradas or []))
    saidas = list(dict.fromkeys(saidas or []))
    criterios_aceite = list(dict.fromkeys(criterios_aceite or []))
    if orcamento is not None and not isinstance(orcamento, dict):
        raise ValueError("orçamento deve ser um objeto")
    if recurso_preferido is not None and not recurso_preferido.strip():
        raise ValueError("recurso preferido inválido")
    ids = {tarefa["id"] for tarefa in tarefas}
    desconhecidas = set(dependencias) - ids
    if desconhecidas:
        raise ValueError("dependência nativa desconhecida")
    chave = (projeto, edicao, etapa)
    for tarefa in tarefas:
        if tuple(tarefa[parte] for parte in ("projeto", "edicao", "etapa")) == chave and tarefa["estado"] not in (CANCELADA, CONCLUIDA):
            # Uma solicitação anterior pode ter sido criada para planejar a
            # etapa; completar o comando depois deve permitir que ela rode.
            atualizacoes = {}
            if comando and not tarefa.get("comando"):
                atualizacoes["comando"] = comando
            for chave, valor in (("entradas", entradas), ("saidas", saidas),
                                 ("criterios_aceite", criterios_aceite),
                                 ("orcamento", orcamento),
                                 ("recurso_preferido", recurso_preferido)):
                if valor and not tarefa.get(chave):
                    atualizacoes[chave] = valor
            if atualizacoes:
                tarefa.update(**atualizacoes, atualizado_em=time.time())
                _gravar(paths, tarefas)
            return tarefa
    agora = time.time()
    tarefa = {"id": uuid.uuid4().hex, "projeto": projeto, "edicao": edicao, "etapa": etapa, "prioridade": prioridade,
              "estado": PENDENTE, "tentativas": 0, "max_tentativas": max_tentativas, "criado_em": agora,
              "atualizado_em": agora, "lease_ate": None, "worker": None, "ultimo_progresso": agora, "checkpoint": None,
              "erro": None, "comando": comando, "dependencias": dependencias,
              "entradas": entradas, "saidas": saidas,
              "criterios_aceite": criterios_aceite, "orcamento": orcamento or {},
              "recurso_preferido": recurso_preferido}
    if frente is not None:
        from . import projetos
        if frente not in projetos.FRENTES:
            raise ValueError(f"frente desconhecida: {frente}")
        tarefa["frente"] = frente
    if extras:  # repositório, worktree, recursos, testes, origem (delegação do Codex etc.)
        tarefa["extras"] = {k: v for k, v in extras.items() if k in ("repositorio", "worktree", "recursos", "testes",
                                                                     "origem", "solicitante", "descricao")}
    tarefas.append(tarefa)
    _gravar(paths, tarefas)
    return tarefa


def listar(paths) -> list[dict]:
    # sem trava entre processos: a gravação é atômica (temporário + os.replace), quem lê sempre vê uma
    # fila inteira. Leitores eram a maior parte da disputa pela trava (painel, vigia, planejador, slots).
    return _ler(paths)


@_serializado
def atualizar(paths, fn) -> object:
    """Leitura-modificação-gravação sob a trava da fila, para ferramentas externas (integrador, recuperação):
    `fn(tarefas)` altera a lista no lugar e devolve o resultado. Antes elas usavam _ler/_gravar sem trava
    e podiam desfazer, em silêncio, a reserva ou a conclusão feita por um slot no mesmo instante."""
    tarefas = _ler(paths)
    r = fn(tarefas)
    _gravar(paths, tarefas)
    return r


def _tarefa(tarefas: list[dict], tarefa_id: str) -> dict:
    for tarefa in tarefas:
        if tarefa["id"] == tarefa_id:
            return tarefa
    raise ValueError(f"tarefa nativa desconhecida: {tarefa_id}")


@_serializado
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


@_serializado
def reservar(paths, worker: str, *, lease_segundos: int = 300, agora: float | None = None,
             recursos: set[str] | None = None) -> dict | None:
    """recursos: só tarefas cujo recurso_preferido esteja no conjunto (None = qualquer)."""
    if lease_segundos <= 0:
        raise ValueError("lease_segundos deve ser positivo")
    agora = time.time() if agora is None else agora
    recuperar_leases(paths, agora=agora)
    tarefas = _ler(paths)
    concluidas = {t["id"] for t in tarefas if t["estado"] == CONCLUIDA}
    candidatas = [t for t in tarefas if t["estado"] == PENDENTE and t["tentativas"] < t["max_tentativas"]
                  and set(t.get("dependencias", [])).issubset(concluidas)
                  and (recursos is None or t.get("recurso_preferido") in recursos)]
    if not candidatas:
        return None
    from . import projetos  # multiprojeto: cota dinâmica por empresa (Deck Commander x GL Games)
    tarefa = projetos.escolher(paths.state, candidatas, agora)
    projetos.registrar_uso(paths.state, tarefa, worker, agora)
    tarefa.update(estado=EM_EXECUCAO, worker=worker, lease_ate=agora + lease_segundos, atualizado_em=agora, ultimo_progresso=agora)
    _gravar(paths, tarefas)
    return tarefa


@_serializado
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


@_serializado
def concluir(paths, tarefa_id: str, worker: str) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] != EM_EXECUCAO or tarefa["worker"] != worker:
        raise ValueError("conclusão recusada: worker não possui a lease")
    tarefa.update(estado=CONCLUIDA, worker=None, lease_ate=None, atualizado_em=time.time())
    _gravar(paths, tarefas)
    return tarefa


@_serializado
def falhar(paths, tarefa_id: str, worker: str, erro: str) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] != EM_EXECUCAO or tarefa["worker"] != worker:
        raise ValueError("falha recusada: worker não possui a lease")
    tentativas = tarefa["tentativas"] + 1
    estado = PENDENTE if tentativas < tarefa["max_tentativas"] else FALHOU
    tarefa.update(estado=estado, tentativas=tentativas, worker=None, lease_ate=None, atualizado_em=time.time(), erro=erro)
    _gravar(paths, tarefas)
    return tarefa


@_serializado
def pausar(paths, tarefa_id: str) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] in (CONCLUIDA, CANCELADA):
        raise ValueError("não é possível pausar tarefa terminal")
    tarefa.update(estado=PAUSADA, worker=None, lease_ate=None, atualizado_em=time.time())
    _gravar(paths, tarefas); return tarefa


@_serializado
def retomar(paths, tarefa_id: str) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] != PAUSADA:
        raise ValueError("só uma tarefa pausada pode ser retomada")
    tarefa.update(estado=PENDENTE, atualizado_em=time.time())
    _gravar(paths, tarefas); return tarefa


@_serializado
def priorizar(paths, tarefa_id: str, prioridade: int) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] in (CONCLUIDA, CANCELADA):
        raise ValueError("tarefa terminal não muda de prioridade")
    tarefa.update(prioridade=int(prioridade), atualizado_em=time.time())
    _gravar(paths, tarefas); return tarefa


@_serializado
def cancelar(paths, tarefa_id: str, motivo: str | None = None) -> dict:
    tarefas = _ler(paths); tarefa = _tarefa(tarefas, tarefa_id)
    if tarefa["estado"] == CONCLUIDA:
        raise ValueError("não é possível cancelar tarefa concluída")
    tarefa.update(estado=CANCELADA, worker=None, lease_ate=None, atualizado_em=time.time())
    if motivo:
        tarefa["erro"] = motivo
    _gravar(paths, tarefas); return tarefa


def sem_progresso(paths, *, limite_segundos: int, agora: float | None = None) -> list[dict]:
    agora = time.time() if agora is None else agora
    return [t for t in _ler(paths) if t["estado"] == EM_EXECUCAO and agora - t["ultimo_progresso"] > limite_segundos]
