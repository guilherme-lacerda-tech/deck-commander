Especificação do módulo `dc.ps4.relocar`:
- `aplicar(imagem: bytearray, base: int, relocs: list[dict], resolver) -> int`
- Tipos ELF x86-64: 8 (RELATIVE = base + addend), 1 (R_X86_64_64 = S + addend), 6 (GLOB_DAT = S), 7 (JUMP_SLOT = S), com S = resolver(simbolo).
- Gravação como u64 little-endian (`<Q`). Addend padrão é 0. Suporta chaves 'type' e 'symbol'.
- Validação atômica prévia: nenhuma alteração é efetuada em `imagem` se houver qualquer erro.
- Se `imagem` não for bytearray -> TypeError.
- Se reloc não for dict, tipo fora de (1, 6, 7, 8) ou offset inválido/fora dos limites -> ValueError.
- Se houver símbolos não resolvidos (resolver retornar None ou símbolo ausente) -> acumular TODOS os nomes não resolvidos e lançar LookupError citando todos os nomes.
- Em caso de sucesso, retorna a quantidade de relocalizações aplicadas.
