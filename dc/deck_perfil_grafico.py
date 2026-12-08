import math

def decidir(plataforma,medicao):
    def r(a,m,ok=False):return dict(acao=a,aprovada=ok,motivo=m)
    if not isinstance(plataforma,str):raise ValueError('plataforma inválida')
    p=plataforma.upper();m=medicao
    nums=('fps_medio','fps_1pct_low','frametime_p99_ms');flags=('controles','audio','saves','gaming_mode')
    if not isinstance(m,dict) or m.get('fisico') is not True or any(not isinstance(m.get(k),str) or not m[k].strip() for k in ('cena','resolucao_interna')):return r('medir','evidência física incompleta')
    if any(not isinstance(m.get(k),(int,float)) or isinstance(m[k],bool) or not math.isfinite(m[k]) or m[k]<=0 for k in nums):return r('medir','métricas inválidas')
    if any(m.get(k) is not True for k in flags):return r('corrigir_funcional','funcionalidade não validada')
    if m['fps_medio']<60 or m['fps_1pct_low']<55 or m['frametime_p99_ms']>18.2:
        a={'cpu':'otimizar_codigo','gpu':'otimizar_gpu'}.get(m.get('gargalo'),'perfilar');return r(a,'meta de desempenho não atingida')
    from dc.native.poc_remaster import pronta_para_remastered
    gate=pronta_para_remastered(m)
    if gate.get('aprovada') is not True:return r('medir','gate adicional não aprovado')
    antigas={'PS1','PS2','PSP','NES','SNES','N64','GAMECUBE','WII','DS','3DS','MEGADRIVE','DREAMCAST','SATURN','XBOX'}
    return r('avaliar_melhoria' if p in antigas else 'preservar','cena medida dentro dos limites',True)
