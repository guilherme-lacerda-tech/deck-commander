import pytest
from dc import deck_perfil_grafico as m
def med():return dict(fisico=True,fps_medio=60,fps_1pct_low=56,frametime_p99_ms=17.8,controles=True,audio=True,saves=True,gaming_mode=True,gargalo='gpu',cena='combate',resolucao_interna='1280x800')
def test_ps3_ps4():
 for p in ('PS3','PS4'):
  assert m.decidir(p,med())['acao']=='preservar';assert m.decidir(p,dict(med(),fps_medio=30))['acao']=='otimizar_gpu'
 assert m.decidir('PS2',med())['acao']=='avaliar_melhoria'
def test_cpu():assert m.decidir('PS4',dict(med(),fps_medio=30,gargalo='cpu'))['acao']=='otimizar_codigo'
def test_gates():
 assert m.decidir('PS4',None)['acao']=='medir';assert m.decidir('PS4',dict(med(),fisico=False))['aprovada'] is False;assert m.decidir('PS4',dict(med(),controles=False))['acao']=='corrigir_funcional';assert m.decidir('PS4',dict(med(),fps_medio=float('nan')))['acao']=='medir'
