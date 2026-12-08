import argparse,json,os,sys
from pathlib import Path
from dc import fabrica_acervo,fabrica_plano,fabrica_inspecao

def _legado(argv=None):
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('plano');a.add_argument('jogo');a.add_argument('--acervo',default=os.getenv('DC_ACERVO_ESTADO','work/retomada-local/acervo_estado.json'))
    a=s.add_parser('inspecionar');a.add_argument('arquivo')
    a=s.add_parser('relatorio')
    for k in ('fila','metricas','destino'):a.add_argument('--'+k,required=True)
    try:
        a=p.parse_args(argv)
        if a.cmd=='plano':
            r=fabrica_plano.planejar(fabrica_acervo.carregar(a.acervo,a.jogo));print(json.dumps(r,ensure_ascii=False));return 0
        if a.cmd=='inspecionar':
            r=fabrica_inspecao.inspecionar(a.arquivo);print(json.dumps(r['resultado'],ensure_ascii=False));return r['codigo']
        from dc import fabrica_html
        fabrica_html.escrever(a.fila,a.metricas,a.destino);return 0
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:print(str(e),file=sys.stderr);return 2
    except SystemExit as e:return int(e.code)

def main(argv=None,*,perfil=None,config=None,evidenciar=None,verificar=None,apis=None):
    a=list(sys.argv[1:] if argv is None else argv)
    # Dispatcher importado somente quando a cadeia M07 estiver disponível.
    if a and a[0]=='executar':
        try:from dc.fabrica_cli_v3 import main as dispatch
        except ImportError:print('executor ainda não publicado',file=sys.stderr);return 2
        return dispatch(a,legado=_legado,perfil=perfil,config=config,evidenciar=evidenciar,verificar=verificar,apis=apis)
    return _legado(a)
if __name__=='__main__':raise SystemExit(main())
