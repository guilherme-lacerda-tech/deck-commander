Função `aplicar_relocacoes(image, relocs, base)` em `dc/ps4_elf_map_local.py`.
Recebe: `image` (dict com chaves 'entry', 'segments'[lista de dicts com 'vaddr','data','permissions'], 'game_executed'), `relocs` (lista de dicts com 'offset','type','addend'), `base` (int).
Comportamento: cria cópia profunda de `image`; para cada reloc do tipo 8 (R_X86_64_RELATIVE), calcula `value = base + addend` (64-bit little-endian); localiza segmento que contém `offset`; valida que segmento tem permissão 'w' e que `offset+8` não excede `vaddr+len(data)`; escreve `value.to_bytes(8,'little')` em `data[offset-vaddr : offset-vaddr+8]` da cópia; define `game_executed=False` no retorno.
Erros: `ValueError` se tipo != 8, se segmento não tem 'w', se offset fora dos limites do segmento, se offset não pertence a nenhum segmento.
Retorna: nova imagem com relocações aplicadas, original inalterada.
