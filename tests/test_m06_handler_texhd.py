import pytest
from dc import handler_texhd as m
from types import SimpleNamespace
def test_handler():
    calls=[];api=SimpleNamespace(pastas=lambda j:dict(orig='o',hd='h'),checar_hd=lambda o,h:dict(para_ia=0),instalar=lambda j:calls.append(j) or 8)
    assert m.executar(dict(jogo='gow1',plataforma='ps2'),api=api)['instaladas']==8;assert calls==['gow1']
    assert m.executar(dict(jogo='x',plataforma='ps4'),api=api)['estado']=='bloqueado_politica';assert calls==['gow1']
    api.checar_hd=lambda o,h:dict(para_ia=1);assert m.executar(dict(jogo='gow1',plataforma='ps2'),api=api)['estado']=='pendente_texturas';assert calls==['gow1']
