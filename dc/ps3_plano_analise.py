def planejar(serial, versao, arquivos, referencia):
    estado = 'somente_analise'
    motivos = []
    acoes = ['inventariar_metadados', 'validar_identidade', 'avaliar_runtime_linux']
    
    if serial != referencia['serial'] or versao != referencia['versao']:
        motivos.append('edicao_divergente')
        estado = 'bloqueado'
    
    for arquivo in arquivos:
        if arquivo['tipo'] == 'SCE':
            motivos.append('payload_nao_analisado')
            estado = 'bloqueado'
        elif arquivo['tipo'] == 'desconhecido':
            motivos.append('formato_desconhecido')
            estado = 'bloqueado'
    
    return {
        'estado': estado,
        'motivos': motivos,
        'acoes': acoes
    }
