aplicar(imagem: bytearray, base: int, relocs: list[dict], resolver) -> int
- RELATIVE (8): escreve u64 little-endian base + addend
- R_X86_64_64 (1): escreve u64 little-endian resolver(simbolo) + addend
- GLOB_DAT (6) e JUMP_SLOT (7): escreve u64 little-endian resolver(simbolo)
- Valida: tipo desconhecido -> ValueError; offset fora -> ValueError; símbolo não resolvido -> LookupError
- Imagem não é alterada em caso de erro
- Retorna quantidade de relocações aplicadas
