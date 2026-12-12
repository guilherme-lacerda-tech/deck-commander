Especificação: dc.ps4.dinamico.ler(dados: bytes) -> dict

Função ler(dados):
1. Valida se len(dados) % 16 == 0; lança ValueError se não for múltiplo de 16.
2. Decodifica em entradas de 16 bytes com struct format "<qQ" (tag int64, valor uint64).
3. Interrompe a leitura imediatamente ao encontrar a tag DT_NULL (0). Conteúdo após DT_NULL é ignorado.
4. Se o buffer terminar sem encontrar DT_NULL (incluindo buffer vazio), lança ValueError.
5. Se tag == 0x6100000F, adiciona valor à lista de dependências no atributo "needed".
6. Para outras tags mapeadas, armazena {nome_tag: valor} no dicionário "tags".
   Tags mapeadas: 0x61000015 ("DT_SCE_IMPORT_LIB"), 0x61000013 ("DT_SCE_EXPORT_LIB"), 0x61000035 ("DT_SCE_STRTAB"), 0x61000037 ("DT_SCE_STRSZ"), 0x61000039 ("DT_SCE_SYMTAB"), 0x6100003F ("DT_SCE_SYMTABSZ"), 0x61000029 ("DT_SCE_JMPREL"), 0x6100002D ("DT_SCE_PLTRELSZ"), 0x6100002F ("DT_SCE_RELA"), 0x61000031 ("DT_SCE_RELASZ"), 0x61000025 ("DT_SCE_HASH"), 0x0000000C ("DT_INIT"), 0x0000000D ("DT_FINI").
7. Retorna dict: {"needed": list[int], "tags": dict[str, int]}.
