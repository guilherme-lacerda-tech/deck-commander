import pytest
from dc import handler_cutscene as m
from types import SimpleNamespace
import json
def test_video(tmp_path):
    iso=tmp_path/'i.iso';iso.write_bytes(b'x');out=tmp_path/'hd';calls=[]
    def ampliar(i,s,f,e):
        calls.append((i,s,f,e));s.mkdir();(s/'a_1.mp4').write_bytes(b'fake');(s/'manifesto.json').write_text(json.dumps({'a_1':dict(nome='a.PSS',quadros=30,lba=1,setores=1)}))
    api=SimpleNamespace(ampliar=ampliar);assert m.executar(dict(jogo='gow1',plataforma='ps2'),iso,out,'ffmpeg','esrgan',api=api)==dict(estado='gerado_nao_validado',mapa={'A.PSS':'a_1.mp4'})
    assert m.executar(dict(jogo='gow2',plataforma='ps2'),iso,out,'f','e',api=api)['estado']=='bloqueado_engine';assert len(calls)==1
