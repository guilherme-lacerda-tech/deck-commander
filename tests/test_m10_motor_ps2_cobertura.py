from dc import motor_ps2_cobertura as m
LOG='''[ps2xIOP] [IOP] loaded IRX id=1 entry=0x10 base=0x20 start=0
[ps2xIOP] [IOP] native code for CDVD.irx
[ps2xIOP] [IOP] loaded IRX id=2 entry=0x30 base=0x40 start=0
[gow-pad2] read buttons=ffff sticks=128,128,128,128
[gow-pad2] read buttons=bfff sticks=10,128,255,128
[gow-snd] #1 cmd=0x12 tamano=0x8 datos=0x20 ra=0x40
[gow-snd]   -> v0=0x0
[gow-snd] #2 cmd=0x13 tamano=0x8 datos=0x20 ra=0x40
'''
def test_cobertura():
    r=m.analisar(LOG,irx_esperados=['cdvd.irx','sound.irx']);assert r['iop']['carregamentos']==2 and r['iop']['nativos']==['cdvd.irx'] and r['iop']['faltam']==['sound.irx']
    assert r['iop']['cobertura_nomes']==.5 and r['controle']['botoes']=={'cross':1}
    assert r['controle']['sticks'][0]==dict(min=10,max=128,distintos=2)
    assert r['som']['comandos']=={'0x12':1,'0x13':1} and r['som']['retornos_observados']=={'0x12':1} and r['som']['eventos_sem_par']==1
    assert not r['certificado'] and 'teste_fisico_audio' in r['pendencias']
def test_ausencia():
    r=m.analisar('');assert r['iop']['cobertura_nomes'] is None and 'instrumentacao_controle_ausente' in r['pendencias']
