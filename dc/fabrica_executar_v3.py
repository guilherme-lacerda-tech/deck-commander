import sys
from dc import fabrica_execucao_cli,ligar_fabrica_v2

def main(argv=None,*,perfil=None,config=None,evidenciar=None,verificar=None,apis=None):
    a=list(sys.argv[1:] if argv is None else argv)
    try:
        if all(x is None for x in (perfil,config,evidenciar,verificar,apis)):return fabrica_execucao_cli.main(a)
        if not isinstance(perfil,dict) or not isinstance(config,dict) or not callable(evidenciar) or not callable(verificar) or not a or a[0].startswith('-') or a[0]!=perfil['jogo']:raise ValueError('integração incompleta ou jogo divergente')
        r=ligar_fabrica_v2.ligar(perfil,config,evidenciar=evidenciar,verificar=verificar,apis=apis)
        return fabrica_execucao_cli.main(a,r['handlers'],r['verificar'])
    except (ValueError,TypeError,KeyError,OSError) as e:print(str(e),file=sys.stderr);return 2
