import struct as s
import pytest
from dc import fabrica_executar_v3 as m
from dc import fabrica_execucao_cli, ligar_fabrica_v2

def test_encaminhar(monkeypatch):
    calls=[]; handlers={'gs_config':lambda:pytest.fail('executou')}; verifier=lambda *a:False
    args=['gow1','--ate','gs_config','--plano','p','--checkpoint','c','--dry-run']
    p={'jogo':'gow1','plataforma':'ps2'}; config={'gs_config':{}}; evid=lambda *a:pytest.fail('evidenciou')
    def ligar(perfil,cfg,**kw):
        calls.append(('ligar',perfil,cfg,kw));return {'handlers':handlers,'verificar':verifier}
    def cli(argv,h=None,v=None):
        calls.append(('cli',argv,h,v));return 3
    monkeypatch.setattr(ligar_fabrica_v2,'ligar',ligar)
    monkeypatch.setattr(fabrica_execucao_cli,'main',cli)
    assert m.main(args,perfil=p,config=config,evidenciar=evid,verificar=verifier)==3
    assert calls==[('ligar',p,config,dict(evidenciar=evid,verificar=verifier,apis=None)),('cli',args,handlers,verifier)]
    calls.clear();assert m.main(args)==3 and calls==[('cli',args,None,None)]
    calls.clear();assert m.main(args,perfil=p)==2 and calls==[]
    assert m.main(args,perfil=dict(p,jogo='outro'),config=config,evidenciar=evid,verificar=verifier)==2 and calls==[]
