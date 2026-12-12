classificar(cabecalhos: dict, tamanhos: dict) -> dict com 'estado' ('decifrado'|'cifrado'|'incompleto'), 'faltando' (lista ordenada), 'eboot' ('elf'|'self'|'ausente'|'desconhecido'). 
Entradas: cabecalhos = {caminho: bytes}, tamanhos = {caminho: int}. 
Regras: eboot.bin com ELF → 'decifrado', SELF → 'cifrado'; falta eboot.bin ou param.sfo → 'incompleto' + faltando lista ordenada. 
Tamanho 0 = ausente. 
Critérios: eboot.bin+param.sfo+ELF → decifrado; eboot.bin+SELF → cifrado; faltando = ausentes em ordem.
