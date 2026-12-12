Módulo dc.ps4.nid: Resolução e decodificação de NIDs PS4.

Funções:
- nid(nome: str) -> str:
  Calcula digest SHA-1 de nome.encode('utf-8') + SALT (bytes.fromhex('518d64a635ded8c1e6b039b1c3e55230')).
  Obtém os primeiros 8 bytes do digest, inverte a ordem desses 8 bytes, e codifica em Base64 usando o alfabeto 'A-Z', 'a-z', '0-9', '+', '-' (índices 0 a 63). Retorna os primeiros 11 caracteres.

- decodificar(simbolo: str) -> dict:
  Recebe string no formato 'NID#L#M'. Retorna dict com chaves 'nid' (str), 'biblioteca' (str) e 'modulo' (str), decodificando L e M do Base64 (mesmo alfabeto) para texto UTF-8.

- resolver(simbolos: list[str], nomes: list[str]) -> dict[str, str | None]:
  Recebe lista de símbolos ('NID#L#M' ou apenas NID) e lista de nomes de funções conhecidas.
  Retorna dicionário mapeando cada símbolo ao nome em 'nomes' cujo nid(nome) equivale ao NID do símbolo, ou None se não encontrado.
