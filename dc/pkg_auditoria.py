"""
dc.pkg_auditoria
"""


def veredito(item: dict) -> dict:
    """
    Determina a decisão sobre um item de acervo PS3/PS4.
    """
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
            'recuperacao': 'completar_download',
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
            'recuperacao': 'aguardar_adaptador',
            'novo_dump': False,
            'motivo': 'adaptador_indisponivel'
        }

    # Regra 5: Protegido
    if protegido:
        if plataforma == 'ps4':
            return {
                'reaproveitavel': False,
                'recuperacao': 'dump_pelo_console',
                'novo_dump': True,
                'motivo': 'conteudo_protegido'
            }
        else:
            return {
                'reaproveitavel': False,
                'recuperacao': 'sem_caminho_autorizado',
                'novo_dump': False,
                'motivo': 'conteudo_protegido'
            }

    # Regra 6: Executável ausente
    if executavel == 'ausente':
        if plataforma == 'ps4':
            return {
                'reaproveitavel': False,
                'recuperacao': 'dump_pelo_console',
                'novo_dump': True,
                'motivo': 'executavel_ausente'
            }
        else:
            return {
                'reaproveitavel': False,
                'recuperacao': 'sem_caminho_autorizado',
                'novo_dump': False,
                'motivo': 'executavel_ausente'
            }

    # Regra 7: Executável cifrado
    if executavel == 'cifrado':
        if plataforma == 'ps4':
            return {
                'reaproveitavel': False,
                'recuperacao': 'dump_pelo_console',
                'novo_dump': True,
                'motivo': 'executavel_cifrado'
            }
        else:
            return {
                'reaproveitavel': False,
                'recuperacao': 'sem_caminho_autorizado',
                'novo_dump': False,
                'motivo': 'executavel_cifrado'
            }

    # Regra 8: Executável indeterminado
    if executavel != 'claro':
        return {
            'reaproveitavel': False,
            'recuperacao': 'analisar_executavel',
            'novo_dump': False,
            'motivo': 'executavel_indeterminado'
        }

    # Regra 9: Pronto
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
