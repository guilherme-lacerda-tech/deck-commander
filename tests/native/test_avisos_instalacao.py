from __future__ import annotations

import hashlib

import pytest

from dc.native import avisos, catalogo, evidencias, instalacao_experimental
from dc.native.estado import EstadoProjeto
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path):
    return get_paths(tmp_path).ensure()


def test_avisos_so_entrega_mudanca_e_evidencia_uma_vez(paths):
    assert avisos.coletar(paths) == []
    catalogo.mudar_estado(paths, "soh-oot", EstadoProjeto.COMPILANDO)
    primeira = avisos.coletar(paths)
    assert len(primeira) == 1 and "COMPILANDO" in primeira[0]
    assert avisos.coletar(paths) == []
    evidencias.registrar(paths, "soh-oot", "build", "cmake", "ok")
    evidencias.registrar(paths, "soh-oot", "build", "cmake", "ok")
    segunda = avisos.coletar(paths)
    assert len(segunda) == 1 and "nova evidência" in segunda[0]
    assert avisos.coletar(paths) == []


def test_instalacao_experimental_exige_estado_confirmacao_e_registra_evidencia(paths, tmp_path):
    pacote = tmp_path / "pacote"; pacote.mkdir()
    (pacote / "soh").write_text("binario de teste", "utf-8")
    soma = hashlib.sha256((pacote / "soh").read_bytes()).hexdigest()
    (pacote / "MANIFESTO.txt").write_text(f"{soma}  soh\n", "utf-8")
    catalogo.mudar_estado(paths, "soh-oot", EstadoProjeto.COMPILANDO)
    catalogo.mudar_estado(paths, "soh-oot", EstadoProjeto.EXPERIMENTAL)
    catalogo.configurar_instalacao_experimental(paths, "soh-oot", pacote=str(pacote), port_id="soh-exp", executavel="soh")
    with pytest.raises(ValueError, match="confirmação explícita"):
        instalacao_experimental.instalar_experimental(paths, "soh-oot", confirmar=False)
    chamado = []
    resultado = instalacao_experimental.instalar_experimental(
        paths, "soh-oot", confirmar=True,
        instalador=lambda *_args: chamado.append(True) or {"game_id": "native-soh-exp"})
    assert resultado["game_id"] == "native-soh-exp" and chamado
    assert evidencias.listar(paths, "soh-oot")[-1]["tipo"] == "instalacao_experimental"
