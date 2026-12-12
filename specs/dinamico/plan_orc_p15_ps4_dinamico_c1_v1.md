Módulo dc.ps4.dinamico para parsing de entradas dinâmicas ELF do PS4.

Assinatura:
- ler(dados: bytes) -> dict[str, Any]

Especificação:
- `dados` deve consistir em entradas de 16 bytes (<qQ: tag int64, valor uint64).
- Se len(dados) % 16 != 0, lança ValueError.
- O parsing é encerrado ao encontrar a tag 0 (DT_NULL).
- Se a tag 0 não for encontrada até o fim do buffer, lança ValueError.
- Tag 0x6100000F adiciona o valor à lista "needed" mantendo a ordem.
- Outras tags conhecidas (ex: DT_SCE_IMPORT_LIB, DT_INIT) são inseridas no dicionário "tags".
- Retorno no formato: {"needed": list[int], "tags": dict[str, int]}.
