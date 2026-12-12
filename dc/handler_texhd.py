import re
from dc import politica_arte_v2

def executar(perfil,*,api=None):
    j=perfil.get('jogo');p=perfil.get('plataforma')
    if not isinstance(j,str) or not re.fullmatch(r'[a-z0-9_-]+',j):raise ValueError('jogo inválido')
    if not politica_arte_v2.decidir(p,'modernizar'):return dict(estado='bloqueado_politica',instaladas=0,checagem=None)
    if api is None:from dc import texhd as api
    pastas=api.pastas(j);c=api.checar_hd(pastas['orig'],pastas['hd'])
    n=c.get('para_ia')
    if type(n) is not int or n<0:raise ValueError('checagem inválida')
    if n:return dict(estado='pendente_texturas',instaladas=0,checagem=c)
    n=api.instalar(j)
    if type(n) is not int or n<0:raise ValueError('instalação inválida')
    return dict(estado='executado' if n else 'sem_texturas',instaladas=n,checagem=c)
