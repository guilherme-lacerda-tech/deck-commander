Função classificar(cabecalhos: dict, tamanhos: dict) -> dict com chaves 'estado', 'faltando', 'eboot'.
- estado: 'decifrado' (eboot.bin ELF + param.sfo), 'cifrado' (eboot.bin SELF), 'incompleto' (outro caso).
- eboot: 'elf' (b'\x7fELF'), 'self' (b'\x4f\x15\x3d\x1d'), 'ausente', 'desconhecido'.
- faltando: lista ordenada de caminhos relativos ausentes ou tamanho 0.
- Erro se cabecalhos não for dict ou tamanhos não for dict.
- Cabeçalho com <4 bytes => eboot='desconhecido', estado='incompleto'.
