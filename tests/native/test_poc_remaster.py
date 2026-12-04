from __future__ import annotations

import hashlib

import pytest

from dc.native import __main__ as native_cli
from dc.native import poc_remaster
from dc.paths import get_paths


def _poc():
    return {
        "cena": "navio - combate inicial", "integrada_runtime": True,
        "melhorias": ["materiais", "iluminacao"],
        "recursos": [{"origem": "disco do proprietário", "sha256": "a" * 64}],
        "comparacoes": {nome: f"{nome}.png" for nome in poc_remaster.COMPARACOES},
    }


def test_poc_exige_cena_integracao_proveniencia_e_quatro_comparacoes(tmp_path):
    manifesto = _poc()
    assert poc_remaster.validar(manifesto) == manifesto
    paths = get_paths(tmp_path).ensure()
    registro = poc_remaster.registrar(paths, "gow-ps2-vnnc1--remastered", manifesto)
    assert registro["metadados"]["situacao"] == "experimental"
    assert registro["metadados"]["manifesto_sha256"] == hashlib.sha256(
        __import__("json").dumps(manifesto, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def test_poc_rejeita_staging_sem_integracao_ou_melhoria_real():
    manifesto = _poc()
    manifesto["integrada_runtime"] = False
    with pytest.raises(ValueError, match="integrada"):
        poc_remaster.validar(manifesto)
    manifesto = _poc()
    manifesto["melhorias"] = ["upscale"]
    with pytest.raises(ValueError, match="melhoria real"):
        poc_remaster.validar(manifesto)


def test_gate_deck_nao_aprova_medicao_incompleta_ou_instavel():
    assert not poc_remaster.pronta_para_remastered({})["aprovada"]
    ruim = {"cena": "navio", "resolucao_interna": "720p", "fps_medio": 60,
            "fps_1pct_low": 40, "frametime_p99_ms": 25, "controles": True,
            "audio": True, "saves": True, "gaming_mode": True}
    assert not poc_remaster.pronta_para_remastered(ruim)["aprovada"]
    boa = {**ruim, "fps_1pct_low": 52, "frametime_p99_ms": 19}
    assert poc_remaster.pronta_para_remastered(boa) == {"aprovada": True, "motivos": []}


def test_cli_expoe_validacao_e_gate_da_poc(capsys):
    assert native_cli.main(["poc-validar", __import__("json").dumps(_poc())]) == 0
    assert '"integrada_runtime": true' in capsys.readouterr().out
    assert native_cli.main(["poc-gate-deck", "{}"] ) == 0
    assert '"aprovada": false' in capsys.readouterr().out
