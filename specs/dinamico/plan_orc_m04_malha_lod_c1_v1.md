Módulo dc.malha_lod com função reduzir(mesh: dict, alvo_faces: int, erro_max: float) -> dict.
mesh: {'vertices': [(x,y,z),...], 'faces': [(i,j,k),...]}.
Reduz malha colapsando arestas até alvo_faces ou erro_max.
Retorna {'vertices': [...], 'faces': [...], 'atingiu': bool, 'erro': float}.
Erros: ValueError se alvo_faces <= 0 ou mesh inválida.
