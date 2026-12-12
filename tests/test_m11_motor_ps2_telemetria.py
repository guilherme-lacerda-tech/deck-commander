import struct,wave
from dc import motor_ps2_telemetria as m

def test_audio(tmp_path):
    p=tmp_path/'audio.wav'
    with wave.open(str(p),'wb') as w:
        w.setparams((2,2,48000,0,'NONE','not compressed'));w.writeframes(struct.pack('<hh',100,-200)*24000+bytes(24000*4))
    r=m.audio(p,duracao_esperada_s=1);assert r['pico']==200 and r['fracao_nao_zero']==.5 and r['maior_silencio_s']==.5 and r['continuidade_duracao'];assert not m.audio(p,duracao_esperada_s=2)['continuidade_duracao']

def test_pad_adma():
    s='[gow-pad2] read buttons=bfff sticks=128,128,128,128\n[gow-pad2] read buttons=ffff sticks=160,128,128,128'
    assert m.controle(s,{'buttons':['cross'],'sticks':[0]})['estado']=='eventos_observados';assert m.controle('',{'buttons':['cross']})['estado']=='inconclusivo';assert m.controle(s,{'buttons':['square']})['faltam']==['square']
    a=m.adma('[adma-piece] 1.00000 s core 0 reads 0x123ABC (1024 bytes), 0 bytes of the block left, 12 frames waiting\n[adma-piece] 1.25000 s core 0 reads 0x123ABC (2048 bytes), 0 bytes of the block left, 12 frames waiting\n[spu2] wrote 48000 samples (1.00 s) to audio.wav; the chip ran 1.00 s of emulated time')
    assert a['cores'][0]['bytes']==3072 and a['cores'][0]['maior_intervalo_s']==.25 and a['duracoes_spu2']==[dict(frames=48000,emulado_s=1.)]
