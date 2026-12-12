Módulo dc.psarc_lzma: leitura e extração de arquivos PSAR com compressão LZMA (FORMAT_ALONE).
listar(arquivo: Union[Path, BinaryIO]) -> list[dict]: retorna metadados dos arquivos internos (chaves: nome, tamanho, suportado).
extrair(arquivo: Union[Path, BinaryIO], membro: str, destino: Union[Path, BinaryIO]) -> None: descomprime membro para destino.
Erros: FileExistsError se destino for Path e já existir; ValueError se stream LZMA inválido (destino intocado).
Formato: cabeçalho 32b (PSAR, ver 0x10004, lzma, offset_dados, tam_entrada, qtd, tam_descomp, flags),
  entradas 30b (nome 16b, idx 4b, tam 5b BE, off 5b BE), tabela de tamanhos (1b qtd_nomes, 1b tam_comp), nomes, dados.
