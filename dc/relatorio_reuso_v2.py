def relatar(planos):
    if not isinstance(planos,list):raise ValueError('planos inválidos')
    seen=set();out=[]
    for p in planos:
        if not isinstance(p,dict) or p.get('jogo') not in ('gow2','dmc3','sotc') or p['jogo'] in seen or p.get('estado') not in ('identidade_pendente','analise_nao_validada') or any(not isinstance(p.get(k),list) for k in ('exatas','candidatas','novas','faltam')) or any(not isinstance(x,str) for x in p['faltam']):raise ValueError('plano inválido')
        seen.add(p['jogo']);out.extend([f"## {p['jogo']}",f"Estado: {p['estado']}",f"Exatas: {len(p['exatas'])}",f"Candidatas: {len(p['candidatas'])}",f"Novas: {len(p['novas'])}",'Faltam: '+', '.join(p['faltam']),'Candidatos não equivalem a port validado.',''])
    return '\n'.join(out)
