from copy import deepcopy
from dc import fabrica_nivel
def relatar(jogo,componentes,evidencias,plataforma):
    if not isinstance(jogo,str) or not jogo.strip() or not isinstance(componentes,list):raise ValueError('entrada inválida')
    c=dict.fromkeys(('pendente','em_execucao','bloqueado','aprovado'),0);names=set()
    for x in componentes:
        if not isinstance(x,dict) or not {'nome','estado','evidencia','proximo'}<=x.keys() or not isinstance(x['nome'],str) or not x['nome'].strip() or x['nome'] in names or x['estado'] not in c or x['estado']=='aprovado' and not x['evidencia']:raise ValueError('componente inválido')
        names.add(x['nome']);c[x['estado']]+=1
    return dict(jogo=jogo,componentes=deepcopy(componentes),contagem=c,**fabrica_nivel.avaliar(evidencias,plataforma))
