from dc import r5900_segmentos,r5900_blocos,r5900_cobertura
def plano(caminho):
    c=r5900_cobertura.cobertura(caminho);f=set();b=set();s=r5900_segmentos.segmentos(caminho);partial=not s
    for x in s:
        try:r=r5900_blocos.blocos(x['dados'],x['base'])
        except ValueError:partial=True;continue
        f.update(r['funcoes']);b.update(z['inicio'] for z in r['blocos'])
    return dict(cobertura=c,funcoes_candidatas=len(f),blocos_candidatos=len(b),estado='analise_parcial' if partial else 'analise_estatica')
