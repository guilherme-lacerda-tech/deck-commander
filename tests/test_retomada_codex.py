from __future__ import annotations

import time

import pytest

from dc import retomada_codex as retomada
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path):
    return get_paths(tmp_path).ensure()


def test_retoma_uma_vez_no_horario_oficial(paths):
    retomada.vincular(paths, "a1b2c3d4-e5f6-7890-a1b2-c3d4e5f67890")
    futuro = time.time() + 60
    retomada.aguardar_cota(paths, futuro, motivo="renovação oficial")
    assert retomada.decidir(paths, agora=futuro - 1)["acao"] == "aguardar"
    decisao = retomada.decidir(paths, agora=futuro)
    assert decisao["acao"] == "enfileirar"
    estado = retomada.registrar_enfileiramento(paths, sucesso=True, detalhe="queue exit=0")
    assert estado["estado"] == retomada.ENFILEIRADO
    assert retomada.decidir(paths, agora=futuro + 100)["acao"] == "nao_retornar"


def test_nao_retoma_parada_aprovacao_ou_processo_ativo(paths):
    retomada.vincular(paths, "sessao-deck-1")
    with pytest.raises(ValueError):
        retomada.aguardar_cota(paths, time.time() - 1, motivo="inválido")
    futuro = time.time() + 1
    retomada.aguardar_cota(paths, futuro, motivo="renovação")
    assert retomada.decidir(paths, agora=futuro + 1, processo_ativo=True)["acao"] == "nao_retornar"
    retomada.parar(paths)
    assert retomada.decidir(paths, agora=futuro + 1)["acao"] == "nao_retornar"


def test_falha_desativa_para_evitar_loop(paths):
    retomada.vincular(paths, "sessao-deck-1")
    estado = retomada.registrar_enfileiramento(paths, sucesso=False, detalhe="rede")
    assert estado["estado"] == retomada.INDETERMINADO
    assert not estado["habilitado"]


def test_desvincular_remove_o_alvo_e_exige_novo_vinculo(paths):
    retomada.vincular(paths, "deck-commander-123")
    estado = retomada.desvincular(paths)
    assert estado["estado"] == retomada.PARADA_MANUAL
    assert estado["sessao_cli"] is None
    with pytest.raises(ValueError, match="vincule"):
        retomada.aguardar_cota(paths, time.time() + 10, motivo="teste")
