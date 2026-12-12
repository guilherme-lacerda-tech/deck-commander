O módulo dc.ktx2_niveis deve exportar a função resumir(caminho: str) -> dict.
resumir lê um arquivo KTX2 e retorna dicionário com chaves:
largura, altura, profundidade, faces, camadas, vk_format, supercompressao, niveis (lista de dicts com offset, tamanho, descomprimido).
Deve levantar ValueError se o arquivo estiver truncado ou contiver metadados inválidos (ex: contagem de níveis inconsistente).
