from dc import motor_ps2_diagnostico as m,motor_ps2_quedas

def test_prioridade():
    a=[dict(quadro=2,ms=16.6,pipelines=0,vu_novos=0,setores=0,tex_hd=0),dict(quadro=3,ms=28,pipelines=1,vu_novos=1,setores=0,tex_hd=0)]
    t=motor_ps2_quedas.linha('2026-12-08 08:00:00 ; dur=100 ; lentos=2 ; pior=28 ; perdido=30 ; gpu=99 ; vu1=0 ; emu=0 ; setores=0 ; setor=0 ; vu_novos=0 ; tex_hd=0 ; pipelines=1 ; video=-')
    r=m.analisar(a,[t],cena='navio',gate='reprovado',plataforma='PS4');assert r['hipoteses']['compilacao_pipeline']==2 and r['hipoteses']['vu_novo']==1;assert 'cache' in r['recomendacoes'][0];assert r['ajuste_automatico'] is False and r['certificado'] is False
