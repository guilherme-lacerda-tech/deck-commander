import pytest
from dc import motor_ps2_quedas as m
LINE='2026-12-07 12:00:00 ; dur=1000 ; lentos=5 ; pior=40 ; perdido=100 ; gpu=98 ; vu1=12 ; emu=20 ; setores=4 ; setor=100 ; vu_novos=2 ; tex_hd=3 ; pipelines=1 ; video=none'

def test_parse_e_hipotese():
    t=m.linha(LINE);r=m.classificar(t)
    assert t['setor']==100 and t['perdido']==100 and t['lentos']==5
    assert r['causa_principal']=='compilacao_pipeline'
    assert {'vu_novo','disco_streaming','carga_hd','thread_gpu_apresentacao'}<=set(r['causas'])
    assert 'gargalo_gpu' not in r['causas'] and r['gargalo']=='indeterminado'
    with pytest.raises(ValueError):m.linha(LINE.replace('dur=1000','dur=nan'))
    with pytest.raises(ValueError):m.linha(LINE.replace('setor=100','outro=100'))

def test_cenas_e_politica(tmp_path):
    p=tmp_path/'quedas';p.write_text(LINE+'\nlinha ruim\n',encoding='utf-8');r=m.ler(p);assert r['linhas_invalidas']==1
    t=r['trechos'][0];key=t['timestamp'];mdata={key:dict(amostras=[dict(frametime=25,gpu_load=95)]*10,tempos=dict(cpu_ms=8,gpu_ms=22,espera_ms=1),gate='reprovado')}
    a=m.agregar([t],cenas={key:'navio'},medicoes=mdata,plataforma='PS4');assert a['cenas']['navio']['lentos']==5 and a['trechos'][0]['ajustes']==['otimizar_codigo']
    a=m.agregar([t],medicoes=mdata,plataforma='PS4',codigo_otimizado=True);assert 'sem_cena_anotada' in a['cenas'] and 'reduzir_sombras_seletivamente' in a['trechos'][0]['ajustes']
