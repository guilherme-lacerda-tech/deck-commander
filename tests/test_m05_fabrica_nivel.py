import pytest
from dc import fabrica_nivel as m
def test_levels():
 base={k:True for k in 'build_reproduzivel execucao_nativa campanha desempenho_deck saves_recuperacao controles audio integridade_grafica sessao_prolongada sem_defeito_critico seguranca instalacao_rollback'.split()}
 assert m.avaliar(dict(base,desempenho_deck=False),'PS2')==dict(nivel=None,publicavel=False,faltam=['desempenho_deck'])
 assert m.avaliar(base,'PS2')['nivel']=='Native'
 assert m.avaliar(dict(base,melhora_validada=True,remaster_validado=True),'PS2')['nivel']=='Remastered'
 assert m.avaliar(dict(base,otimizacao_validada=True,remaster_validado=True),'PS4')['nivel']=='Enhanced'
