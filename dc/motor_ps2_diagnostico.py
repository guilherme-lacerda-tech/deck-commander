"""Prioritise evidence-backed interventions; never change settings automatically."""
from dc import motor_ps2_quedas,deck_ajustes

ACOES={'compilacao_pipeline':'aquecer e persistir pipelines em cache revisado; comparar frio/quente','vu_novo':'capturar VU1/VU0 e recompilar antecipadamente; comparar misses','disco_streaming':'medir leitura/latência de disco e prefetch antes de alterar gráficos','carga_hd':'testar PS2_PCSX2GS_TEX_ASYNC=1 e medir memória/latência','video':'medir decodificação e filas de cutscene; comparar com HD desligado','thread_vu1':'perfilar VU1 e reduzir programas interpretados','thread_ee':'perfilar EE e funções live; recompilar previamente','thread_gpu_apresentacao':'medir espera de apresentação e GPU real','gargalo_gpu':'medir GPU e custos do renderer','indeterminado':'coletar telemetria adicional'}

def analisar(amostras,trechos,*,cena,gate='inconclusivo',plataforma='PS2',codigo_otimizado=False):
    if not isinstance(cena,str) or not cena or not amostras:raise ValueError('cena/amostras ausentes')
    slow=[];counts={}
    for prev,cur in zip(amostras,amostras[1:]):
        if cur['ms']<=18.2:continue
        labels=[label for key,label in [('pipelines','compilacao_pipeline'),('vu_novos','vu_novo'),('setores','disco_streaming'),('tex_hd','carga_hd')] if cur[key]>prev[key]] or ['indeterminado']
        slow.append(dict(quadro=cur['quadro'],ms=cur['ms'],hipoteses=labels))
        for label in labels:counts[label]=counts.get(label,0)+1
    logs=[]
    for t in trechos:
        d=motor_ps2_quedas.classificar(t);logs.append(dict(timestamp=t['timestamp'],**d))
        for label in d['causas']:counts[label]=counts.get(label,0)+1
    ordem=sorted(counts,key=lambda k:(k=='indeterminado',-counts[k],k));a=[ACOES[k] for k in ordem if k in ACOES]
    # A thread named GPU is NOT GPU utilisation. No graphics downgrade without real bottleneck.
    extras=deck_ajustes.recomendar(plataforma,'indeterminado',gate,codigo_otimizado)
    return dict(cena=cena,lentos=slow,trechos=logs,hipoteses=counts,recomendacoes=a or extras,ajuste_automatico=False,correlacao='por execução/cena; sem pareamento temporal exato do log legado',certificado=False)
