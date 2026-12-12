from pathlib import Path
import wave,struct
from dc import vag_wav,xvag_cabecalho
from dc.native import audio_gow
def processar(origem,destino):
    p,q=Path(origem),Path(destino)
    if p.is_symlink() or q.is_symlink():raise ValueError('symlink')
    p,q=p.resolve(),q.resolve()
    if not p.is_dir() or p==q or p in q.parents or q in p.parents:raise ValueError('diretórios inválidos')
    q.mkdir(parents=True,exist_ok=True);r=dict(convertidos=[],metadados=[],falhas=[])
    for f in sorted(p.iterdir()):
        if f.is_symlink() or not f.is_file():continue
        ext=f.suffix.lower();out=q/(f.name+'.wav')
        try:
            if ext=='.xvag':r['metadados'].append(dict(xvag_cabecalho.resumir(f),arquivo=f.name));continue
            if ext not in ('.vag','.vpk'):continue
            if out.exists() or out.is_symlink():raise ValueError('destino existe')
            if ext=='.vag':vag_wav.converter(f,out)
            else:
                if f.stat().st_size>16*1024*1024:raise ValueError('VPK grande')
                a=audio_gow.decodificar_arquivo(f);v=a['amostras'];created=False
                try:
                    with out.open('xb') as stream:
                        created=True
                        with wave.open(stream,'wb') as w:
                            w.setnchannels(a['canais']);w.setsampwidth(2);w.setframerate(a['taxa'])
                            for i in range(0,len(v),32768):
                                chunk=v[i:i+32768];w.writeframesraw(struct.pack('<%dh'%len(chunk),*chunk))
                except (OSError,ValueError,struct.error,wave.Error):
                    if created:out.unlink(missing_ok=True)
                    raise
            r['convertidos'].append(out.name)
        except (OSError,ValueError,struct.error,wave.Error) as e:r['falhas'].append(dict(arquivo=f.name,erro=str(e)))
    return r
