Especificação do módulo dc.ps4.nid:
- nid(nome: str) -> str:
  - Se nome não for do tipo str ou se for uma string vazia (''), levanta ValueError.
  - Para strings válidas não-vazias, calcula digest SHA-1 de nome.encode('utf-8') + SALT (518d64a635ded8c1e6b039b1c3e55230).
  - Pega os 8 primeiros bytes do digest, inverte a ordem dos bytes, codifica em base64 com alfabeto customizado ('/' substituído por '-') e retorna os 11 primeiros caracteres.
- decodificar(simbolo: str) -> dict:
  - Recebe formato 'NID#L#M'. Retorna dict com 'nid', 'biblioteca' e 'modulo'. Levanta ValueError se formato inválido.
- resolver(simbolos: list[str], nomes: list[str]) -> dict[str, str | None]:
  - Mapeia cada símbolo/NID de entrada para o nome conhecido correspondente ou None.
