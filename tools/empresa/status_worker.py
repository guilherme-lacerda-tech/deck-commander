"""Consulta somente-leitura do worker persistente da Empresa Virtual."""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--runtime", required=True)
    args = p.parse_args()
    root = Path(args.runtime) / ".local/state/deck-commander/empresa-virtual/worker"
    fila = json.loads((root / "fila.json").read_text("utf-8"))
    hb = json.loads((root / "heartbeat.json").read_text("utf-8"))
    agora = time.time(); idade = agora - hb["em"]
    pid = int(hb["pid"])
    ativo = os.path.exists(f"/proc/{pid}") if os.name != "nt" else _windows_pid(pid)
    tarefas = fila["tarefas"]
    atual = next((t for t in tarefas if t.get("estado") == "EM_EXECUCAO"), None)
    estados = {s: sum(t.get("estado") == s for t in tarefas) for s in ("CONCLUIDA", "PENDENTE", "BLOQUEADA", "FALHOU")}
    log = (root / "worker.log").read_text("utf-8").splitlines()[-5:]
    executaveis = any(t.get("estado") in {"PENDENTE", "EM_EXECUCAO"} for t in tarefas)
    bloqueadas = [t for t in tarefas if t.get("estado") == "BLOQUEADA"]
    bloqueios_escalados = [t["id"] for t in bloqueadas if "limite de tentativas" in t.get("motivo", "").casefold()]
    bloqueios_externos = [t["id"] for t in bloqueadas if t["id"] not in bloqueios_escalados]
    travado = bool(atual and idade > 90)
    saida = {
        "worker_ativo": ativo, "pid": pid, "ultimo_heartbeat_epoch": hb["em"],
        "idade_heartbeat_s": round(idade, 1), "travado": travado,
        "fila_vazia_com_trabalho_executavel": not hb.get("pendentes") and executaveis,
        "bloqueios_externos": bloqueios_externos,
        "bloqueios_escalados": bloqueios_escalados,
        "tarefa_atual": atual and atual.get("id"), "responsavel": atual and atual.get("responsavel"),
        "tempo_tarefa_s": round(agora - atual.get("iniciado_em", hb["em"]), 1) if atual else None,
        "concluidas": estados["CONCLUIDA"], "pendentes": estados["PENDENTE"],
        "bloqueadas": estados["BLOQUEADA"], "reprovadas": estados["FALHOU"],
        "agentes_certificados": sum(1 for t in tarefas if t.get("qualificacao_profissional_verificada") is True),
        "ultimas_atividades": [json.loads(x) for x in log],
        "evidencias": [{"id": t["id"], "resultado": t.get("saida", "")[-240:]} for t in tarefas if t.get("estado") == "CONCLUIDA"][-5:],
    }
    print(json.dumps(saida, ensure_ascii=False, indent=2))
    return 0


def _windows_pid(pid: int) -> bool:
    try:
        import subprocess
        return subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).returncode == 0 and str(pid) in subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    except OSError:
        return False


if __name__ == "__main__":
    raise SystemExit(main())
