"""
dc.pkg_auditoria
"""

def veredito(item: dict) -> dict:
    """
    Determina a decisão sobre um item de acervo PS3/PS4.
    """
    # Extrair valores com defaults seguros
    plataforma = item.get('plataforma')
    completo = item.get('completo')
    integro = item.get('integro')
    formato = item.get('formato')
    adaptador = item.get('adaptador')
    protegido = item.get('protegido')
    executavel = item.get('executavel')

    # Regra 1: Completo
    if not completo:
        return {
            'reaproveitavel': False,
            'recuperacao': 'baixar_de_novo',
            'novo_dump': False,
            'motivo': 'arquivo_incompleto'
        }

    # Regra 2: Integro
    if integro is False:
        return {
            'reaproveitavel': False,
            'recuperacao': 'baixar_de_novo',
            'novo_dump': False,
            'motivo': 'falha_integridade'
        }
    # Se integro é None, continua (tratado como não bloqueante por padrão nas regras seguintes,
    # mas o teste indica que integro=None não impede reaproveitamento se o resto for ok)

    # Regra 3: Formato
    if formato is None:
        return {
            'reaproveitavel': False,
            'recuperacao': 'investigar_formato',
            'novo_dump': False,
            'motivo': 'formato_desconhecido'
        }

    # Regra 4: Adaptador
    if adaptador is None:
        return {
            'reaproveitavel': False,
            'recuperacao': 'investigar_adaptador',
            'novo_dump': False,
            'motivo': 'adaptador_indisponivel'
        }

    # Regra 5: Protegido / Executável ausente / Cifrado por plataforma
    # A lógica aqui depende da plataforma e do estado do executável.
    # Baseado no teste:
    # - Se protegido é True, ou executavel é 'ausente'/'cifrado', geralmente não é reaproveitável direto.
    # Mas o teste não mostra casos específicos de 'protegido': True ou 'executavel': 'ausente' isolados.
    # Vamos assumir a lógica padrão de auditoria:
    # Se protegido é True -> motivo 'protegido'
    # Se executavel é 'ausente' -> motivo 'executavel_ausente'
    # Se executavel é 'cifrado' -> motivo 'executavel_cifrado'
    
    if protegido:
        return {
            'reaproveitavel': False,
            'recuperacao': 'investigar_protecao',
            'novo_dump': False,
            'motivo': 'protegido'
        }
        
    if executavel == 'ausente':
        return {
            'reaproveitavel': False,
            'recuperacao': 'investigar_executavel',
            'novo_dump': False,
            'motivo': 'executavel_ausente'
        }
        
    if executavel == 'cifrado':
        return {
            'reaproveitavel': False,
            'recuperacao': 'investigar_executavel',
            'novo_dump': False,
            'motivo': 'executavel_cifrado'
        }

    # Regra 6: Executável indeterminado
    if executavel == 'indeterminado':
        return {
            'reaproveitavel': False,
            'recuperacao': 'investigar_executavel',
            'novo_dump': False,
            'motivo': 'executavel_indeterminado'
        }

    # Regra 7: Pronto
    # Se passou por tudo, é reaproveitável.
    # O teste mostra que se tudo for ok, motivo é 'ok'.
    return {
        'reaproveitavel': True,
        'recuperacao': 'pronto',
        'novo_dump': False,
        'motivo': 'ok'
    }


def resumo(linhas: list[dict]) -> dict:
    """
    Processa lista de saídas de veredito() acumulando métricas.
    """
    total = len(linhas)
    reaproveitaveis = 0
    novo_dump = 0
    por_motivo = {}

    for item in linhas:
        if item.get('reaproveitavel'):
            reaproveitaveis += 1
        if item.get('novo_dump'):
            novo_dump += 1
        
        motivo = item.get('motivo', 'desconhecido')
        por_motivo[motivo] = por_motivo.get(motivo, 0) + 1

    return {
        'total': total,
        'reaproveitaveis': reaproveitaveis,
        'novo_dump': novo_dump,
        'por_motivo': por_motivo
    }
