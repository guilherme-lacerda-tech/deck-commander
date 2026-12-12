Módulo dc.ktx2_niveis com função resumir(caminho: Path) -> dict.
Lê arquivo KTX2 e retorna dicionário com largura, altura, profundidade, faces, camadas, vk_format, supercompressao, niveis.
Cada nível é dict com offset, tamanho, descomprimido.
Levanta ValueError se arquivo truncado ou metadados inválidos.
