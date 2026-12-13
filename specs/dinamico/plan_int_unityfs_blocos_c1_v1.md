inventario_unityfs(caminho: str) -> dict em dc/acervo_carga_estatica.py, delegando a dc.unityfs_blocos.resumir sem extrair payload.
Suportado (compressão 0): suportado=True, versao do cabeçalho, total_descomprimido=soma dos tamanhos descomprimidos dos blocos, num_blocos, num_arquivos.
arquivos: lista de {'caminho': str, 'tamanho': int} na ordem do diretório interno; num_arquivos == len(arquivos).
Compressão != 0: suportado=False, total_descomprimido=0, num_arquivos=0, arquivos=[], sem exceção, preservando versao legível.
Diretório vazio e compressão 0: suportado=True, num_arquivos=0, arquivos=[], total pela soma dos blocos.
Não usar tamanho do cabeçalho como total nem descomprimir/extrair blocos.
