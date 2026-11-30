"""Perfil opt-in e conservador para decidir se o laboratório pode trabalhar."""
from __future__ import annotations

import os
import re
import shutil
import subprocess

from ..arquivo_json import gravar, ler


def _arquivo(paths):
    return paths.config / "native-laboratorio.json"


def perfil(paths) -> dict:
    return {"ligado": False, "max_workers": max(1, (os.cpu_count() or 2) - 1), **ler(_arquivo(paths), {})}


def configurar(paths, ligado: bool, max_workers: int | None = None) -> dict:
    novo = perfil(paths) | {"ligado": bool(ligado)}
    if max_workers is not None:
        novo["max_workers"] = max(1, int(max_workers))
    gravar(_arquivo(paths), novo)
    return novo


def medir(run=subprocess.run, disk=shutil.disk_usage) -> dict:
    """Medições que falham fecham a permissão de trabalho pesado, nunca a abrem."""
    cpu = os.cpu_count() or 1
    livre = disk(".").free
    gpu = {"utilizacao": None, "memoria_livre_mib": None, "temperatura_c": None}
    try:
        resposta = run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.free,temperature.gpu", "--format=csv,noheader,nounits"],
                        capture_output=True, text=True, timeout=10, check=False)
        valores = [int(x) for x in re.findall(r"\d+", resposta.stdout or "")]
        if len(valores) >= 3:
            gpu = {"utilizacao": valores[0], "memoria_livre_mib": valores[1], "temperatura_c": valores[2]}
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        import psutil
        ram = psutil.virtual_memory().available
    except ImportError:
        ram = None
    return {"cpu_logicos": cpu, "ram_livre": ram, "disco_livre": livre, "gpu": gpu}


def decidir(paths, leitura: dict | None = None) -> dict:
    cfg = perfil(paths); leitura = leitura or medir()
    gpu = leitura["gpu"]
    if not cfg["ligado"]:
        return {"pode_rodar": False, "workers": 0, "motivo": "perfil do laboratório desligado (opt-in)"}
    if gpu["utilizacao"] is None:
        return {"pode_rodar": False, "workers": 0, "motivo": "GPU não mensurável; não arrisco disputar o PC"}
    if gpu["utilizacao"] >= 30:
        return {"pode_rodar": False, "workers": 0, "motivo": "GPU ocupada por jogo ou streaming"}
    if gpu["temperatura_c"] is not None and gpu["temperatura_c"] >= 85:
        return {"pode_rodar": False, "workers": 0, "motivo": "temperatura GPU alta"}
    if leitura["ram_livre"] is not None and leitura["ram_livre"] < 4 * 1024**3:
        return {"pode_rodar": False, "workers": 0, "motivo": "RAM livre insuficiente"}
    if leitura["disco_livre"] < 20 * 1024**3:
        return {"pode_rodar": False, "workers": 0, "motivo": "disco livre insuficiente"}
    workers = min(cfg["max_workers"], max(1, leitura["cpu_logicos"] - 1))
    return {"pode_rodar": True, "workers": workers, "motivo": "recursos dentro do orçamento"}
