Implementar inventariar_stfs em dc/intake.py aceitando str, Path e io.BytesIO.
Validar cabeçalho LIVE, tamanho de imagem e estrutura de inodes.
Rejeitar ciclos de ponteiros e arquivos truncados com ValueError.
Retornar dicionário com formato, entradas (nome, diretorio, tamanho, bloco), total_arquivos_bytes e quantidade_arquivos.
Verificar que o arquivo de entrada não é modificado durante o inventário.
