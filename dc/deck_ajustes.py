def recomendar(plataforma,gargalo,gate,codigo_otimizado=False):
    if not isinstance(plataforma,str) or not plataforma.strip() or gargalo not in ('cpu','gpu','sincronizacao','indeterminado') or gate not in ('aprovado_cena','inconclusivo','reprovado') or type(codigo_otimizado)is not bool:raise ValueError('entrada inválida')
    if gate=='aprovado_cena':return ['preservar']
    if gate=='inconclusivo' or gargalo=='indeterminado':return ['medir']
    if gargalo!='gpu':return ['otimizar_codigo']
    if plataforma.upper() in ('PS3','PS4'):
        return ['reduzir_sombras_seletivamente','reduzir_resolucao_seletivamente'] if codigo_otimizado else ['otimizar_codigo']
    if plataforma.upper()=='PS2':return ['reduzir_melhorias_opcionais']
    return ['otimizar_codigo']
