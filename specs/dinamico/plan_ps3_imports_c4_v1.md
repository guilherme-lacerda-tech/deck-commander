Implementar validação de entrada em `cobertura`:
1. `importacoes` deve ser lista; `implementadas` deve ser dict.
2. Cada item em `importacoes` deve ser dict com chaves 'biblioteca' (str), 'nid' (int), 'chamadas' (int).
3. `nid` deve ser int não negativo e <= 2^32-1 (u32).
4. `chamadas` deve ser int não negativo.
5. Tipos inválidos (str, float, None) para nid/chamadas ou tipos errados de contêineres devem levantar TypeError.
6. Valores fora de domínio (nid < 0, nid > 2^32-1, chamadas < 0) devem levantar ValueError.
7. Lista vazia retorna percentual 0.0.
8. Manter lógica de agregação, contagem e ordenação existente.
