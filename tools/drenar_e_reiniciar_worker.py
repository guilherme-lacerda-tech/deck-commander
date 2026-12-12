"""Reinicia o worker sem interromper inferências.

1. Pausa as tarefas PENDENTE (grava os ids em <base>/drenagem.json).
2. Espera não haver tarefa EM_EXECUCAO (limite --max-espera-s).
3. Encerra o processo do worker (pid em worker_ia.lock).
4. Retoma as tarefas pausadas no passo 1 e chama o supervisor, que relança o worker.
Se o limite estourar, retoma as tarefas e sai sem matar nada.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

BASE = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local"))
REPO = Path(__file__).resolve().parents[1]


def drenar(base: Path, fila, matar, relancar, max_espera_s: float = 7200, passo_s: float = 15,
           dormir=time.sleep, agora=time.monotonic) -> dict:
    paths = SimpleNamespace(state=base / "estado")
    registro = base / "drenagem.json"
    pausadas = json.loads(registro.read_text(encoding="utf-8")) if registro.exists() else []
    for t in fila.listar(paths):
        if t["estado"] == "PENDENTE":
            fila.pausar(paths, t["id"])
            pausadas.append(t["id"])
    registro.write_text(json.dumps(pausadas), encoding="utf-8")
    inicio = agora()
    ocioso = False
    while agora() - inicio <= max_espera_s:
        if not any(t["estado"] == "EM_EXECUCAO" for t in fila.listar(paths)):
            ocioso = True
            break
        dormir(passo_s)
    morto = matar() if ocioso else False
    for tid in pausadas:
        try:
            fila.retomar(paths, tid)
        except ValueError:
            pass  # já saiu de PAUSADA por outro caminho
    registro.unlink()
    if ocioso:
        relancar()
    return {"ocioso": ocioso, "worker_encerrado": morto, "retomadas": len(pausadas)}


def _matar_worker() -> bool:
    lock = BASE / "worker_ia.lock"
    if not lock.exists():
        return False
    pid = json.loads(lock.read_text(encoding="utf-8")).get("pid")
    r = subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, text=True, errors="replace")
    return r.returncode == 0


def _relancar() -> None:
    subprocess.run([sys.executable, str(REPO / "tools" / "supervisor_local.py")], cwd=REPO, timeout=120)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-espera-s", type=float, default=7200)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(REPO))
    from dc.native import fila
    print(json.dumps(drenar(BASE, fila, _matar_worker, _relancar, a.max_espera_s), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
