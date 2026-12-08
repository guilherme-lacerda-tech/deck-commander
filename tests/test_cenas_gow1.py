import json
from pathlib import Path

from dc import motor_ps2_cena
from tools import fabrica_motor_deck as f
from test_m11_motor_ps2_sessao import build, cfg, perfil

CENAS = json.loads((Path(__file__).resolve().parents[1] / 'cenas' / 'gow1.json').read_text(encoding='utf-8'))


def test_cenas_gow1_validas_e_planejaveis(tmp_path):
    assert CENAS['jogo'] == 'gow1' and CENAS['repeticoes'] == 3
    for item in CENAS['cenas']:
        c = motor_ps2_cena.validar(item['cena'])
        assert c['frames'] - c['aquecimento'] >= 3600
        motor_ps2_cena.argv(c)
        r = f.planejar(perfil(), cfg(tmp_path), cena=c, build=build())
        assert r['estado'] == 'planejado' and len(r['execucoes']) == 3
    assert not list(tmp_path.iterdir())
