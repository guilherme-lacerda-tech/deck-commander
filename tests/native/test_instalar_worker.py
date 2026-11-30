from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from dc.native import fila, instalar, recursos, worker
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path):
    return get_paths(tmp_path / "estado").ensure()


def _pacote(tmp_path: Path) -> Path:
    pacote = tmp_path / "pacote"; pacote.mkdir()
    (pacote / "soh.sh").write_text("#!/bin/sh\n", "utf-8")
    h = hashlib.sha256((pacote / "soh.sh").read_bytes()).hexdigest()
    (pacote / "MANIFESTO.txt").write_text(f"{h}  soh.sh\n", "utf-8")
    return pacote


def test_instala_ao_lado_da_oficial_e_rollback(paths, tmp_path):
    chamadas = []
    registro = instalar.instalar(paths, _pacote(tmp_path), "soh", "Zelda", "soh.sh", home=tmp_path / "home",
                                  enfileirar=lambda _p, linhas, with_art: chamadas.append(linhas) or 1)
    destino = tmp_path / "home/Applications/soh-commander"
    assert (destino / "soh.sh").exists() and (destino / "saves").is_dir() and chamadas
    assert instalar.rollback(paths, registro["game_id"], home=tmp_path / "home") and not destino.exists()


def test_rollback_limpa_registro_se_pasta_ja_sumiu(paths, tmp_path):
    registro = instalar.instalar(paths, _pacote(tmp_path), "soh", "Zelda", "soh.sh", home=tmp_path / "home",
                                  enfileirar=lambda *_args, **_kwargs: 0)
    destino = tmp_path / "home/Applications/soh-commander"
    shutil.rmtree(destino)
    assert instalar.rollback(paths, registro["game_id"], home=tmp_path / "home")
    assert not instalar.rollback(paths, registro["game_id"], home=tmp_path / "home")


def test_instalador_recusa_hash_e_caminho_inseguro(paths, tmp_path):
    pacote = _pacote(tmp_path)
    (pacote / "soh.sh").write_text("mudou", "utf-8")
    with pytest.raises(ValueError, match="hash"):
        instalar.instalar(paths, pacote, "soh", "Zelda", "soh.sh", home=tmp_path / "home")


def test_worker_respeita_escalonador_e_registra_saida(paths):
    fila.pedir(paths, "soh-oot", "NTSC 1.2", "build", comando=["cmake", "--build", "build"])
    leitura = {"cpu_logicos": 4, "ram_livre": 8 * 1024**3, "disco_livre": 50 * 1024**3,
               "gpu": {"utilizacao": 1, "memoria_livre_mib": 5000, "temperatura_c": 50}}
    assert worker.rodada(paths, "w", leitura=leitura)["estado"] == "adiado"
    recursos.configurar(paths, True)
    visto = []
    resultado = worker.rodada(paths, "w", leitura=leitura,
                              run=lambda cmd, **kw: visto.append(cmd) or SimpleNamespace(stdout="ok", stderr="", returncode=0))
    assert resultado["estado"] == "concluida" and visto and fila.listar(paths)[0]["estado"] == fila.CONCLUIDA


def test_worker_recusa_placeholder_sem_caminho_autorizado(paths):
    fila.pedir(paths, "soh-oot", "NTSC 1.2", "build")
    recursos.configurar(paths, True)
    leitura = {"cpu_logicos": 4, "ram_livre": 8 * 1024**3, "disco_livre": 50 * 1024**3,
               "gpu": {"utilizacao": 1, "memoria_livre_mib": 5000, "temperatura_c": 50}}
    assert worker.rodada(paths, "w", leitura=leitura)["estado"] == "falhou"
