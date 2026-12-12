Módulo dc/cpk_toc.py: manter listar(fonte) e mensagens atuais; adicionar listar_itoc(fonte: Union[str, pathlib.Path, bytes, BinaryIO]) -> List[Dict[str, Union[str, int]]].
listar_itoc consome dc.cpk_itoc.listar; se o retorno nativo divergir, traduzir/implementar leitura @UTF por nome das colunas em cpk_toc, sem alterar listar.
Entrada ITOC: tabela @UTF crua, colunas FileName(10), FileOffset(6), FileSize(4), ExtractSize(4), tipos UTF BE 10=string, 6=uint64, 4=uint32.
Retorno na ordem das linhas: [{'nome': FileName, 'offset': FileOffset, 'tamanho': FileSize, 'tamanho_extraido': ExtractSize}].
Tabela vazia num_rows=0 (inclusive 0 colunas) -> [].
Truncado (<32 bytes ou corpo/string além do fim) -> ValueError("Arquivo truncado").
Magic @UTF inválido -> ValueError contendo "cifrad"; estrutura/colunas inválidas -> ValueError("Estrutura inválida").
Regressão listar: CPK válido -> [{'nome':'dir/a.bin','offset':1024,'tamanho':3,'tamanho_extraido':9}]; conteúdo truncado -> ValueError.
Regressão encrypted: corromper bytes 16:20 do @UTF do cabeçalho CPK -> ValueError contendo "cifrad" (não "Estrutura inválida").
