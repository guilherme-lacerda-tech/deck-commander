"""Executor de tarefas documentadas; por projeto de segurança, não inicia jogos."""
from __future__ import annotations

import subprocess

from . import evidencias, fila, recursos

COMANDOS = {
    ("soh-oot", "build"): "cmake --build <build-soh>",
    ("gow-ps2-comunidade", "build"): "python3 scripts/build_linux.py --elf <SCUS_973.99> --jobs 12",
    ("gow-ps2-automatico", "portar"): "bash scripts/port.sh gow1 <iso-autorizada> --native-only",
    ("dmc-ps2-automatico", "portar"): "bash scripts/port.sh dmc1 <iso-autorizada> --native-only",
}


def rodada(paths, worker_id: str, *, run=subprocess.run, leitura: dict | None = None) -> dict | None:
    decisao = recursos.decidir(paths, leitura)
    if not decisao["pode_rodar"]:
        return {"estado": "adiado", **decisao}
    tarefa = fila.reservar(paths, worker_id)
    if not tarefa:
        return None
    comando = COMANDOS.get((tarefa["projeto"], tarefa["etapa"]))
    if not comando:
        fila.falhar(paths, tarefa["id"], worker_id, "etapa sem comando determinístico documentado")
        return {"estado": "falhou", "tarefa": tarefa["id"]}
    fila.heartbeat(paths, tarefa["id"], worker_id, checkpoint="comando iniciado")
    resultado = run(comando, shell=True, capture_output=True, text=True, timeout=3600, check=False)
    saida = (resultado.stdout or "") + (resultado.stderr or "")
    evidencias.registrar(paths, tarefa["projeto"], "worker_build", comando, saida, metadados={"codigo": resultado.returncode})
    if resultado.returncode:
        fila.falhar(paths, tarefa["id"], worker_id, f"comando terminou com {resultado.returncode}")
        return {"estado": "falhou", "tarefa": tarefa["id"]}
    fila.concluir(paths, tarefa["id"], worker_id)
    return {"estado": "concluida", "tarefa": tarefa["id"]}
