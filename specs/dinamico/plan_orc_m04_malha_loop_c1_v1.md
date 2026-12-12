Função subdividir(mesh: dict) -> dict:
  Entrada: dict com chaves 'vertices' (lista de tuplas (x,y,z)) e 'faces' (lista de triplas de índices).
  Saída: dict com mesma estrutura contendo malha subdividida pelo esquema Loop (triângulos).
  Regras:
    - Vértices de borda: nova posição = 3/4 * original + 1/8 * (vizinho1 + vizinho2).
    - Vértices interiores: nova posição = (1 - n*beta) * original + beta * soma(vizinhos), beta = 1/n * (5/8 - (3/8 + 1/4*cos(2π/n))^2).
    - Novos vértices em arestas: 3/8 * (v1+v2) + 1/8 * (v3+v4) para interior; 1/2*(v1+v2) para borda.
    - Cada triângulo original gera 4 faces.
  Erros: ValueError se vertices < 3 ou faces vazias ou índices inválidos.
