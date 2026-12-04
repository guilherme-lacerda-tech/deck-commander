from __future__ import annotations

import pytest

from dc.native import orquestracao
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path):
    return get_paths(tmp_path).ensure()


def test_metricas_locais_e_escalonamento_rastreaveis(paths):
    orquestracao.registrar(paths, tarefa_id="a", modelo="qwen2.5-coder:7b", executor="ollama",
                           duracao_s=2.5, sucesso=True, testes=["pytest focado"])
    orquestracao.registrar(paths, tarefa_id="b", modelo="codex", executor="codex",
                           duracao_s=1, sucesso=False, testes=[], escalonado_codex=True,
                           motivo_escalonamento="revisão arquitetural")
    assert orquestracao.resumo(paths) == {"tarefas": 2, "locais": 1, "codex": 1,
                                          "sucessos_locais": 1, "taxa_sucesso_local": 1.0,
                                          "duracao_local_s": 2.5}


def test_escalonamento_sem_motivo_e_recusado(paths):
    with pytest.raises(ValueError, match="motivo"):
        orquestracao.registrar(paths, tarefa_id="x", modelo="codex", executor="codex",
                               duracao_s=0, sucesso=False, testes=[], escalonado_codex=True)
