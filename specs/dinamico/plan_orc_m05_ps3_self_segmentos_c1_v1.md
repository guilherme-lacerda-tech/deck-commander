Módulo dc.ps3_self_segmentos com função listar(fonte, offset_base).
fonte: path (str/Path) ou objeto file-like com read/seek.
offset_base: offset esperado da tabela de segmentos no arquivo.
Retorna lista de dicts com chaves offset, tamanho, compressao, flag_cifragem.
Levanta ValueError se magic != b'SCE\0', versão != 2, ou offset_base != offset_tabela do cabeçalho.
Cabeçalho SELF (32 bytes, big-endian): magic(4s), versao(I), unk1(H), unk2(H), unk3(I), offset_tabela(Q), num_entradas(Q).
Tabela de segmentos: entradas de 32 bytes (QQIIQ): offset, tamanho, compressao, reservado, flag_cifragem.
Validação: offset_base deve igualar offset_tabela lido do cabeçalho.
Testes: offset válido retorna segmentos; offset inválido levanta ValueError; magic/versão inválidos levantam ValueError.
