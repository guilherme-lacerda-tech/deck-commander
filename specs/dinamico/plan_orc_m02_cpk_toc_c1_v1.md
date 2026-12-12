Módulo dc.cpk_toc com função listar(fonte) -> list[dict].
fonte: caminho (str/Path) ou arquivo binário (read/seek).
Lê cabeçalho CPK: magic b'CPK ', 4 bytes zero, uint64 little-endian tamanho, tabela UTF.
Tabela UTF do cabeçalho: colunas TocOffset (uint64), ContentOffset (uint64).
Lê pacote TOC: magic b'TOC ', 4 bytes zero, uint64 little-endian tamanho, tabela UTF.
Tabela UTF do TOC: colunas DirName (str), FileName (str), FileSize (uint32), ExtractSize (uint32), FileOffset (uint64).
Retorna lista de dicionários: {'nome': DirName+'/'+FileName, 'offset': ContentOffset, 'tamanho': FileSize, 'tamanho_extraido': ExtractSize}.
Lança ValueError se magic do cabeçalho não for b'CPK ' ou UTF magic não for b'@UTF' (mensagem contém 'cifrad').
Lança ValueError se arquivo truncado ou estrutura inválida.
