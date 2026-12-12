import json

import pytest

from tools import fabrica_motor_deck as f
from tools.runner_deck_ps2 import RunnerDeckPS2
from test_m11_motor_ps2_sessao import build, cfg, exemplo, perfil, runner


def test_planejar_gow1_nao_grava(tmp_path):
    r = f.planejar(perfil(), cfg(tmp_path), cena=exemplo(), build=build())
    assert r['estado'] == 'planejado' and len(r['execucoes']) == 3 and not r['certificado']
    assert not list(tmp_path.iterdir())


def test_runner_factory_monta_runner_sem_ssh():
    chamado = []
    fab = f.runner_factory(raiz='/home/deck/native/ps2-auto', recursos={'PS2_PCSX2GS_LIB': '/x/lib.so', 'PS2_PCSX2GS_RES': '/x/res'},
                           transport=lambda *a, **k: chamado.append(a))
    r = fab(exemplo(), build())
    assert isinstance(r, RunnerDeckPS2) and r.raiz == '/home/deck/native/ps2-auto' and not chamado


def test_registro_nega_por_padrao(tmp_path):
    r = f.registrar({}, lambda k, s: False, perfil=perfil(), config=cfg(tmp_path), cena=exemplo(), build=build(),
                    fabrica_runner=lambda *_: runner(exemplo()))
    assert 'motor_ps2' in r['handlers']
    with pytest.raises(ValueError):
        r['handlers']['motor_ps2']()
    assert not any(tmp_path.rglob('sessao.json'))


def test_registro_triplo_com_autorizacao(tmp_path):
    aut = tmp_path / 'aut.json'
    ev = tmp_path / 'ev'
    ev.mkdir()
    aut.write_text(json.dumps(dict(jogo='gow1', build_sha256='b' * 64, run_prefixo='run01', expira_epoch=2 ** 40, confirmacao_fisica=False)))
    r = f.registrar({}, lambda k, s: False, perfil=perfil(), config=cfg(ev), cena=exemplo(), build=build(),
                    fabrica_runner=lambda *_: runner(exemplo()), autorizar=f.autorizacao_por_arquivo(aut))
    sha = r['handlers']['motor_ps2']()
    assert len(sha) == 64 and (ev / 'run01-comparacao.json').is_file()


def test_autorizacao_expirada_ou_divergente(tmp_path):
    aut = tmp_path / 'aut.json'
    pedido = dict(request=dict(run_id='run01-1', plano=dict(jogo='gow1')), build=dict(sha256='b' * 64), confirmacao_fisica=False)
    base = dict(jogo='gow1', build_sha256='b' * 64, run_prefixo='run01', expira_epoch=100, confirmacao_fisica=False)
    aut.write_text(json.dumps(base))
    assert f.autorizacao_por_arquivo(aut, agora=lambda: 50)(pedido)
    assert not f.autorizacao_por_arquivo(aut, agora=lambda: 150)(pedido)
    for k, v in (('jogo', 'dmc3'), ('build_sha256', 'c' * 64), ('run_prefixo', 'outro'), ('confirmacao_fisica', True)):
        aut.write_text(json.dumps(dict(base, **{k: v})))
        assert not f.autorizacao_por_arquivo(aut, agora=lambda: 50)(pedido)
    assert not f.autorizacao_por_arquivo(tmp_path / 'nao_existe.json')(pedido)
