nid(nome: str) -> str: gera SHA-1 de nome+salt, pega 8 bytes, inverte, codifica base64 com alfabeto A-Z a-z 0-9 '+' '-', retorna 11 chars.
decodificar(simbolo: str) -> dict: parse 'NID#L#M' onde L e M são base64 (A=0..Z=25, a=26..z=51, 0-9=52..63, '+'=62, '-'=63), retorna {'nid','biblioteca','modulo'}.
resolver(simbolos: list[str], nomes: list[str]) -> dict: mapeia NIDs dos símbolos para nomes conhecidos, retorna None se não encontrado.
