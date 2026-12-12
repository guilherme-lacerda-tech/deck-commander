Módulo dc/malha_tangentes.py: tangentes(malha, uvs) -> list[tuple[float, float, float, int]] (1 tupla por vértice, na ordem).
Entrada: malha=dict(vertices=[(x,y,z),...], faces=[(i,j,k),...]); uvs=[(u,v),...] por vértice.
Por face: e1=p1-p0, e2=p2-p0, duv1=uv1-uv0, duv2=uv2-uv0, det=du1*dv2-du2*dv1.
T=(e1*dv2-e2*dv1)/det, B=(-e1*du2+e2*du1)/det; acumular T por vértice, ortogonalizar vs. normal e normalizar (unitária).
w=1 se dot(cross(normal,T),B)>=0 senão -1 (equivale ao sinal de det em face única); w∈{1,-1}, nunca 0/absoluto.
Espelho: det<0 inverte B e w=-1 sem inverter T; ex. triângulo padrão, uvs=[(0,0),(1,0),(0,-1)] -> [(1,0,0,-1)]*3.
Regressão: uvs=[(0,0),(1,0),(0,1)] -> [(1,0,0,1)]*3; escala uniforme de uv mantém T unitária e w.
det=0/UVs degenerados: (0,0,0,1) nos vértices da face.
uvs vazio ou len(uvs)!=len(vertices): ValueError.
