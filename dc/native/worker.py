"""Executor de tarefas documentadas; por projeto de segurança, não inicia jogos."""
from __future__ import annotations

import subprocess

from . import evidencias, fila, recursos

ETAPAS_DOCUMENTADAS = {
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
    documentado = ETAPAS_DOCUMENTADAS.get((tarefa["projeto"], tarefa["etapa"]))
    comando = tarefa.get("comando")
    if not documentado or not isinstance(comando, list) or not comando or comando[0] not in {"cmake", "python3", "bash"}:
        fila.falhar(paths, tarefa["id"], worker_id, "etapa exige argv autorizado e caminho fornecido pelo dono")
        return {"estado": "falhou", "tarefa": tarefa["id"]}
    fila.heartbeat(paths, tarefa["id"], worker_id, checkpoint="comando iniciado")
    try:
        resultado = run(comando, capture_output=True, text=True, timeout=3600, check=False)
    except (OSError, subprocess.SubprocessError) as erro:
        evidencias.registrar(paths, tarefa["projeto"], "worker_build", " ".join(comando), str(erro),
                             metadados={"erro": type(erro).__name__, "modelo": documentado})
        fila.falhar(paths, tarefa["id"], worker_id, f"comando não concluiu: {type(erro).__name__}")
        return {"estado": "falhou", "tarefa": tarefa["id"]}
    saida = (resultado.stdout or "") + (resultado.stderr or "")
    evidencias.registrar(paths, tarefa["projeto"], "worker_build", " ".join(comando), saida,
                         metadados={"codigo": resultado.returncode, "modelo": documentado})
    if resultado.returncode:
        fila.falhar(paths, tarefa["id"], worker_id, f"comando terminou com {resultado.returncode}")
        return {"estado": "falhou", "tarefa": tarefa["id"]}
    fila.concluir(paths, tarefa["id"], worker_id)
    return {"estado": "concluida", "tarefa": tarefa["id"]}
