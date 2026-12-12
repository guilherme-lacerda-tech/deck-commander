"""Audio and pad observations, not proof of functional play."""
import math,struct,wave
from pathlib import Path
from dc import motor_ps2_cobertura

def audio(path,*,duracao_esperada_s=None):
    p=Path(path)
    if p.stat().st_size>1024*1024*1024:raise ValueError('WAV grande')
    with wave.open(str(p),'rb') as w:
        if w.getnchannels()!=2 or w.getsampwidth()!=2 or w.getframerate()!=48000 or w.getcomptype()!='NONE':raise ValueError('WAV não é PCM SPU2 estéreo 48k')
        n=w.getnframes();total=0;nonzero=0;ss=0;peak=0;silent=0;longest=0
        while total<n:
            b=w.readframes(min(4800,n-total))
            if len(b)%4 or not b:raise ValueError('WAV truncado')
            for l,r in struct.iter_unpack('<hh',b):
                v=max(abs(l),abs(r));peak=max(peak,v);ss+=l*l+r*r;total+=1
                if v:nonzero+=1
                if v<=16:silent+=1;longest=max(longest,silent)
                else:silent=0
        dur=total/48000
    if duracao_esperada_s is not None and (type(duracao_esperada_s) not in (int,float) or not math.isfinite(duracao_esperada_s) or duracao_esperada_s<=0):raise ValueError('duração esperada inválida')
    return dict(frames=total,duracao_s=dur,pico=peak,rms=math.sqrt(ss/(total*2)) if total else 0,fracao_nao_zero=nonzero/total if total else 0,maior_silencio_s=longest/48000,nao_silencio=peak>16,continuidade_duracao=None if duracao_esperada_s is None else abs(dur-duracao_esperada_s)<=max(.25,.02*duracao_esperada_s),certificado=False)

def controle(linhas,expect):
    c=motor_ps2_cobertura.analisar(linhas)['controle'];b=expect.get('buttons',[]);s=expect.get('sticks',[])
    faltam=[x for x in b if not c['botoes'].get(x)]
    faltam += [f'stick_{i}' for i in s if not c['sticks'][i] or c['sticks'][i]['distintos']<2]
    return dict(observado=c,faltam=faltam,estado='inconclusivo' if not c['leitura'] or not (b or s) else ('faltam_eventos' if faltam else 'eventos_observados'),certificado=False)


def adma(linhas):
    import re
    if isinstance(linhas,str):linhas=linhas.splitlines()
    pattern=re.compile(r'\[adma-piece\] ([0-9]+\.[0-9]+) s core ([01]) reads 0x[0-9a-fA-F]+ \((\d+) bytes\), (\d+) bytes of the block left, (\d+) frames waiting')
    end=re.compile(r'\[spu2\] wrote (\d+) samples \([0-9.]+ s\) to .+; the chip ran ([0-9.]+) s of emulated time')
    cores=[dict(eventos=0,bytes=0,maior_intervalo_s=0.0,regressoes=0) for _ in range(2)];last=[None,None];dur=[]
    for i,line in enumerate(linhas):
        if i>=2000000:raise ValueError('log grande')
        m=pattern.fullmatch(line.strip())
        if m:
            t=float(m[1]);c=int(m[2]);n=int(m[3]);r=cores[c];r['eventos']+=1;r['bytes']+=n
            if last[c] is not None:
                if t<last[c]:r['regressoes']+=1
                else:r['maior_intervalo_s']=max(r['maior_intervalo_s'],t-last[c])
            last[c]=t
        m=end.fullmatch(line.strip())
        if m:dur.append(dict(frames=int(m[1]),emulado_s=float(m[2])))
    return dict(cores=cores,duracoes_spu2=dur,estado='observado' if any(r['eventos'] for r in cores) else 'ausente_ou_nao_instrumentado',certificado=False)
