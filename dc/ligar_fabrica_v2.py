from pathlib import Path
from dc import registro_handlers_v2
CAMPOS={'texturas_hd':set(),'cutscenes_hd':{'iso','saida','ffmpeg','esrgan'},'gs_config':set(),'port_plano':{'iso','raiz'},'gate_deck':{'log','metadados'}}
def ligar(perfil,config,*,evidenciar,verificar,apis=None):
    if not isinstance(perfil,dict) or not isinstance(perfil.get('jogo'),str) or not isinstance(perfil.get('plataforma'),str) or not isinstance(config,dict) or not callable(evidenciar) or not callable(verificar):raise ValueError('config inválida')
    apis={} if apis is None else apis
    if not isinstance(apis,dict) or any(k not in CAMPOS or not callable(v) for k,v in apis.items()):raise ValueError('APIs inválidas')
    def real(k):
        if k=='texturas_hd':from dc.handler_texhd import executar as fn
        elif k=='cutscenes_hd':from dc.handler_cutscene import executar as fn
        elif k=='gs_config':from dc.handler_gs import variaveis as fn
        elif k=='port_plano':from dc.handler_port import comando as fn
        else:from dc.handler_deck_gate import avaliar as fn
        return fn
    def wrapper(k,c):
        def executar():
            fn=apis.get(k) or real(k)
            if k in ('texturas_hd','gs_config'):r=fn(perfil)
            elif k=='cutscenes_hd':r=fn(perfil,**c)
            elif k=='port_plano':r=fn(perfil['jogo'],c['iso'],c['raiz']) if k in apis else fn(perfil['jogo'],Path(c['iso']),Path(c['raiz']))
            else:r=fn(c['log'],c['metadados'])
            if not isinstance(r,dict):raise ValueError('resultado inválido')
            e=r.get('estado','')
            if not isinstance(e,str) or e.startswith(('bloqueado','pendente')) or e=='sem_texturas' or (k=='gate_deck' and r.get('gate',{}).get('estado')!='aprovado_cena'):raise ValueError('etapa não comprovada')
            return evidenciar(k,r)
        return executar
    handlers={}
    for k,c in config.items():
        if k not in CAMPOS or not isinstance(c,dict) or set(c)!=CAMPOS[k]:raise ValueError('etapa/argumentos inválidos')
        handlers[k]=wrapper(k,dict(c))
    return registro_handlers_v2.registrar(handlers,verificar)
