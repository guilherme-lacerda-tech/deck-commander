import sys
from dc import fabrica_executar_v3

def main(argv=None,*,legado=None,perfil=None,config=None,evidenciar=None,verificar=None,apis=None):
    a=list(sys.argv[1:] if argv is None else argv)
    if a and a[0]=='executar':return fabrica_executar_v3.main(a[1:],perfil=perfil,config=config,evidenciar=evidenciar,verificar=verificar,apis=apis)
    if callable(legado):return legado(a)
    print('subcomando legado indisponível',file=sys.stderr);return 2
