import re
NIVEIS={'Native':['gs_config','port_plano','gate_deck'],'Enhanced':['texturas_hd','cutscenes_hd'],'Remastered':[],'Reconstructed':[],'Definitive':[]}
def registrar(handlers,verificar):
    if not isinstance(handlers,dict) or not callable(verificar):raise ValueError('registro inválido')
    def wrapper(k,fn):
        def executar():
            s=fn()
            if not isinstance(s,str) or not re.fullmatch('[a-fA-F0-9]{64}',s) or verificar(k,s) is not True:raise ValueError('evidência não verificada: '+k)
            return s
        return executar
    out={}
    for k,fn in handlers.items():
        if k not in NIVEIS['Native']+NIVEIS['Enhanced'] or not callable(fn):raise ValueError('handler inválido')
        out[k]=wrapper(k,fn)
    return dict(handlers=out,verificar=verificar,niveis={k:list(v) for k,v in NIVEIS.items()})
