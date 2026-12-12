OBRIGATORIAS='build_reproduzivel execucao_nativa campanha desempenho_deck saves_recuperacao controles audio integridade_grafica sessao_prolongada sem_defeito_critico seguranca instalacao_rollback'.split()
def avaliar(evidencias,plataforma):
    if not isinstance(evidencias,dict) or not isinstance(plataforma,str): raise ValueError('evidências inválidas')
    faltam=[k for k in OBRIGATORIAS if evidencias.get(k) is not True]
    if faltam:return dict(nivel=None,publicavel=False,faltam=faltam)
    nivel='Native'; moderno=plataforma.upper() in ('PS3','PS4')
    etapas=[('Enhanced','otimizacao_validada' if moderno else 'melhora_validada')]
    if not moderno:etapas += [('Remastered','remaster_validado'),('Reconstructed','reconstrucao_validada'),('Definitive','regressao_completa')]
    for n,k in etapas:
        if evidencias.get(k) is not True:return dict(nivel=nivel,publicavel=True,faltam=[k])
        nivel=n
    return dict(nivel=nivel,publicavel=True,faltam=[])
