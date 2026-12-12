classificar(cabecalhos, tamanhos) -> dict com 'estado', 'faltando', 'eboot'
estado: 'decifrado' se eboot.bin é ELF e param.sfo existe; 'cifrado' se eboot.bin é SELF; 'incompleto' caso contrário
eboot: 'elf' se começa com b'\x7fELF'; 'self' se começa com b'\x4f\x15\x3d\x1d'; 'ausente' se eboot.bin não existe; 'desconhecido' se não se encaixa
faltando: lista ordenada de arquivos obrigatórios que faltam
eboot.bin e param.sfo são obrigatórios; sce_module/ é opcional
