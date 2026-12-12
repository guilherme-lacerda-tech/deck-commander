Especificação do módulo `dc.ps4.nid`:

1. `nid(nome: str) -> str`: Mantém validação (exige str não-vazia, levanta ValueError). Gera SHA-1 de nome.encode() + SALT (16 bytes hex `518d64a635ded8c1e6b039b1c3e55230`), inverte os primeiros 8 bytes e codifica em base64 customizado (alfabeto `ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-`), retornando os 11 primeiros caracteres.
2. `decodificar(simbolo: str) -> dict`: Recebe string no formato 'NID#L#M'.
   - Valida que o símbolo possui exatamente 3 partes divididas por '#'.
   - NID deve ter exatamente 11 caracteres.
   - L e M devem ser não-vazios e contendo apenas caracteres do alfabeto base64 (A-Z, a-z, 0-9, +, -).
   - Levanta ValueError caso qualquer validação de formato/alfabeto falhe.
   - Decodifica L e M como inteiros em base 64 (mais significativo primeiro; A=0 ... '-'=63).
   - Retorna dicionário `{'nid': nid_str, 'biblioteca': int, 'modulo': int}`.
3. `resolver(simbolos: list[str], nomes: list[str]) -> dict[str, str | None]`: Associa cada símbolo ao seu nome conhecido via NID ou None.
