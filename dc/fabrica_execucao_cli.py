import argparse,json,sys
from pathlib import Path
from dc import fabrica_execucao

def main(argv=None,handlers=None,verificar=None):
    p=argparse.ArgumentParser();p.add_argument('jogo');p.add_argument('--ate',required=True);p.add_argument('--plano',required=True);p.add_argument('--checkpoint',required=True);p.add_argument('--dry-run',action='store_true')
    try:
        a=p.parse_args(argv)
        if not a.dry_run and (not isinstance(handlers,dict) or not callable(verificar)): raise ValueError('execução exige integração confiável')
        origem=Path(a.plano); destino=Path(a.checkpoint)
        if origem.resolve()==destino.resolve() or destino.is_symlink(): raise ValueError('checkpoint inválido')
        with origem.open('rb') as f: dados=f.read(32*1024*1024+1)
        if len(dados)>32*1024*1024: raise ValueError('plano excede limite')
        plano=json.loads(dados)
        if not isinstance(plano,dict) or plano.get('jogo')!=a.jogo: raise ValueError('jogo divergente')
        r=fabrica_execucao.executar(plano['etapas'],a.ate,destino,{} if a.dry_run else handlers,(lambda *a:False) if a.dry_run else verificar,a.dry_run)
        print(json.dumps(r,ensure_ascii=False));return 3 if any(x['estado']=='bloqueado' for x in r) else 0
    except (ValueError,OSError,KeyError,TypeError) as e: print(str(e),file=sys.stderr);return 2
    except SystemExit as e:return int(e.code)
if __name__=='__main__': raise SystemExit(main())
