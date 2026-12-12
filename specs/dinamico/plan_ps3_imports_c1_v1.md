Implemente `cobertura(importacoes, implementadas)` em `dc/ps3/cobertura_hle.py`.
Entrada: `importacoes` (lista de dicts com 'biblioteca', 'nid', 'chamadas') e `implementadas` (dict biblioteca -> lista de nids).
Lógica: Agrupar por (biblioteca, nid) somando chamadas. Contar total de pares únicos.
Cobertura: Um par é coberto se o nid estiver na lista da biblioteca em `implementadas`.
Saída: Dict com 'total', 'cobertas', 'percentual' (float 2 casas), 'por_biblioteca' (dict biblioteca -> {'total', 'cobertas'}), 'faltando' (lista de tuplas (biblioteca, nid_hex, chamadas) ordenada por chamadas desc, biblioteca asc, nid asc).
nid_hex formato: '0x%08X'.
