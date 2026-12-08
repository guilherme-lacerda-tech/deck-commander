import wave,struct
from pathlib import Path
from dc.native.audio_gow import decodificar_vag

def converter(origem,destino):
    p,q=Path(origem),Path(destino)
    with p.open('rb') as f:b=f.read(16*1024*1024+1)
    if len(b)>16*1024*1024:raise ValueError('VAG excede limite')
    r=decodificar_vag(b);a=r['amostras'];taxa=r['taxa'];created=False
    try:
        with q.open('xb') as f:
            created=True
            with wave.open(f,'wb') as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(taxa)
                for i in range(0,len(a),32768):
                    v=a[i:i+32768];w.writeframesraw(struct.pack('<%dh'%len(v),*v))
    except Exception:
        if created:q.unlink(missing_ok=True)
        raise
    return dict(taxa=taxa,canais=1,amostras=len(a))
