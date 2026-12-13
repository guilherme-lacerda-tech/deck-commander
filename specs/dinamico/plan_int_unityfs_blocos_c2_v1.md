inventario_unityfs(caminho: str) -> dict em dc/acervo_carga_estatica.py, delegando a dc.unityfs_blocos.resumir(caminho), sem extrair payload nem abrir o jogo.
Retorno com chaves suportado, versao, compressao, total_descomprimido, num_blocos, num_arquivos, arquivos; arquivos é lista de {caminho, tamanho} na ordem do diretório interno.
Caso compressao==0 (ex.: UnityFS v6): suportado=True, versao do cabeçalho, total_descomprimido=soma dos tamanhos descomprimidos dos blocos, num_blocos/num_arquivos reais e arquivos preenchida.
Caso compressao!=0: suportado=False, compressao preservada, total_descomprimido=0, num_blocos=0, num_arquivos=0, arquivos=[], sem levantar exceção.
Não descomprimir nem ler payload dos blocos/arquivos; apenas cabeçalho, blocos e diretório estrutural.
Manter resumir e inventario_gltf existentes; caminho inexistente/assinatura inválida não deve ser mascarado como bundle suportado.
