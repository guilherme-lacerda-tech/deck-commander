classificar(cabecalhos: dict[str, bytes], tamanhos: dict[str, int]) -> dict[str, object]
- entrada: cabecalhos (bytes até 64), tamanhos (int)
- estado: 'decifrado' se eboot.bin com ELF e param.sfo existirem
- eboot: 'elf' se começar com b'\x7fELF', 'self' se começar com b'\x4f\x15\x3d\x1d'
- faltando: lista ordenada de arquivos obrigatórios não presentes
- obrigatórios: 'eboot.bin', 'sce_sys/param.sfo'
- opcional: 'sce_module/'
