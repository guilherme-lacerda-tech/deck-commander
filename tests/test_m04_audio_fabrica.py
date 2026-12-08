import pytest
from dc import audio_fabrica as m
from dc import vag_wav,xvag_cabecalho
from dc.native import audio_gow
import wave
def test_fluxo(tmp_path,monkeypatch):
 p,q=tmp_path/'p',tmp_path/'q';p.mkdir();(p/'a.vag').write_bytes(b'1');(p/'b.xvag').write_bytes(b'2');(p/'c.vpk').write_bytes(b'3');(p/'d.txt').write_bytes(b'4');monkeypatch.setattr(vag_wav,'converter',lambda p,q:q.write_bytes(b'fake'));monkeypatch.setattr(xvag_cabecalho,'resumir',lambda p:dict(taxa=48000));monkeypatch.setattr(audio_gow,'decodificar_arquivo',lambda p:dict(taxa=22050,canais=1,amostras=(1,2)))
 r=m.processar(p,q);assert r['convertidos']==['a.vag.wav','c.vpk.wav'];assert r['metadados']==[dict(arquivo='b.xvag',taxa=48000)];assert not r['falhas'] and not (q/'b.xvag.wav').exists()
 with wave.open(str(q/'c.vpk.wav'),'rb') as w:assert w.readframes(2)==b'\x01\0\x02\0'
def test_falha(tmp_path):
 p,q=tmp_path/'p',tmp_path/'q';p.mkdir();(p/'a.vag').write_bytes(b'bad');r=m.processar(p,q);assert len(r['falhas'])==1 and not r['convertidos']
def test_mesmo(tmp_path):
 with pytest.raises(ValueError):m.processar(tmp_path,tmp_path)
