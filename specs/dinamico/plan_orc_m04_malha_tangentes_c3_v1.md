Módulo dc/malha_tangentes.py: tangentes(mesh, uvs) -> list[tuple[float, float, float, int]].
mesh: dict com "vertices" lista[(x,y,z)] e "faces" lista[(i,j,k)]; uvs: lista[(u,v)] por vértice.
Retorna uma tangente (tx,ty,tz,w) por vértice, na ordem de vertices.
Face válida: e1,e2 arestas 3D, duv1,duv2, det=du1*dv2-dv1*du2, T=(e1*dv2-e2*dv1)/det, acumular e normalizar.
w = +1/-1 conforme sinal de det(T,B,N) (handedness); espelho em v inverte w.
Ex.: triângulo XY, UV=XY => [(1,0,0,1)]*3; UV=(0,0),(1,0),(0,-1) => [(1,0,0,-1)]*3.
Degenerado UV com det=0 (iguais ou colineares): ignorar a face, sem divisão por zero.
Vértice sem tangente válida ou soma nula => (0,0,0,1) exatamente.
Se len(uvs)!=len(vertices), incluindo uvs=[], levantar ValueError.
