tangentes(malha, uvs) -> list[tuple]: malha=dict(vertices=[(x,y,z)], faces=[(i,j,k)]), uvs=[(u,v)] por vértice.
Retorna por vértice (tx,ty,tz,w) com T unitário ou (0,0,0) degenerado; w∈{1,-1}, 1 no degenerado.
Por face triangular: e1=p1-p0, e2=p2-p0, d1=uv1-uv0, d2=uv2-uv0, det=d1[0]*d2[1]-d2[0]*d1[1].
Se det≠0 acumula nos 3 vértices T=(d2[1]*e1-d1[1]*e2)/det e B=(-d2[0]*e1+d1[0]*e2)/det.
N=soma normalizada de cross(e1,e2) incidentes; T'=T-N*dot(N,T) normalizado; w=1 se dot(cross(N,T),B)>=0 senão -1.
Degenerado (det=0, T'=0 ou sem face): (0,0,0,1); ValueError se uvs vazio ou len(uvs)!=len(vertices).
