import pytest
from dc import motor_ps2_comparar as m

def runs():
    d=dict(jogo='gow1',cena='navio',revisao='b'*40,frames=4201,rtc=1700000000,aquecimento=600,motor='ps2run',certificado=False,gate={'estado':'aprovado_cena'},estatisticas=dict(media=60.1,low1=55.1,p99_ms=18.1))
    d.update({k:'a'*64 for k in ('elf_sha256','build_sha256','state_sha256','replay_sha256','memcard_sha256','snapshot_sha256','config_sha256','ambiente_sha256','disc_sha256','condicoes_sha256')});return [dict(d,run_id=str(i)) for i in range(3)]

def test_triplo():
    a=runs();assert m.comparar(a)['estado']=='tres_cenas_aprovadas';a[2]['snapshot_sha256']='b'*64
    with pytest.raises(ValueError):m.comparar(a)
    a=runs();a[2]['estatisticas']=dict(media=59.9,low1=54,p99_ms=19);assert m.comparar(a)['estado']=='reprovado'
    assert m.reuso(a[0],dict(a[1],jogo='gow2'))['cache_candidato_revisao'] is False

def test_ref():
    a=runs()[0];b=dict(a,motor='pcsx2',estatisticas=dict(media=50,low1=40,p99_ms=25))
    with pytest.raises(ValueError):m.comparar_referencia(a,b)
    assert m.comparar_referencia(a,b,equivalencia_confirmada=True)['metricas']['media']['diferenca']==pytest.approx(10.1)
