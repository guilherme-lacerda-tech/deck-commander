import math

def tangentes(malha, uvs):
    if not uvs or len(uvs) != len(malha['vertices']):
        raise ValueError
    
    vertices = malha['vertices']
    faces = malha['faces']
    
    # Inicializa lista de tangentes por vértice
    T = [None] * len(vertices)
    count = [0] * len(vertices)
    
    for face in faces:
        i, j, k = face
        p0 = vertices[i]
        p1 = vertices[j]
        p2 = vertices[k]
        
        uv0 = uvs[i]
        uv1 = uvs[j]
        uv2 = uvs[k]
        
        e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
        
        duv1 = (uv1[0] - uv0[0], uv1[1] - uv0[1])
        duv2 = (uv2[0] - uv0[0], uv2[1] - uv0[1])
        
        det = duv1[0] * duv2[1] - duv2[0] * duv1[1]
        
        if abs(det) < 1e-8:
            # Degenerada: usa (0,0,0,1)
            for idx in face:
                if T[idx] is None:
                    T[idx] = [0.0, 0.0, 0.0, 1]
                    count[idx] = 1
                else:
                    count[idx] += 1
            continue
        
        # Calcula tangente e bitangente
        inv_det = 1.0 / det
        t_x = (e1[0] * duv2[1] - e2[0] * duv1[1]) * inv_det
        t_y = (e1[1] * duv2[1] - e2[1] * duv1[1]) * inv_det
        t_z = (e1[2] * duv2[1] - e2[2] * duv1[1]) * inv_det
        
        b_x = (-e1[0] * duv2[0] + e2[0] * duv1[0]) * inv_det
        b_y = (-e1[1] * duv2[0] + e2[1] * duv1[0]) * inv_det
        b_z = (-e1[2] * duv2[0] + e2[2] * duv1[0]) * inv_det
        
        # Normal da face
        n_x = e1[1] * e2[2] - e2[1] * e1[2]
        n_y = e1[2] * e2[0] - e2[2] * e1[0]
        n_z = e1[0] * e2[1] - e2[0] * e1[1]
        
        # Normalizar
        norm = math.sqrt(n_x*n_x + n_y*n_y + n_z*n_z)
        if norm > 0:
            n_x /= norm
            n_y /= norm
            n_z /= norm
        
        # Ortogonalizar T vs N
        dot_tn = t_x * n_x + t_y * n_y + t_z * n_z
        t_x -= dot_tn * n_x
        t_y -= dot_tn * n_y
        t_z -= dot_tn * n_z
        
        # Normalizar T
        t_len = math.sqrt(t_x*t_x + t_y*t_y + t_z*t_z)
        if t_len > 0:
            t_x /= t_len
            t_y /= t_len
            t_z /= t_len
        
        # Calcular w (sinal de det)
        cross_x = n_y * t_z - t_y * n_z
        cross_y = n_z * t_x - t_z * n_x
        cross_z = n_x * t_y - t_x * n_y
        dot_cross_b = cross_x * b_x + cross_y * b_y + cross_z * b_z
        
        w = 1 if dot_cross_b >= 0 else -1
        
        # Armazenar para cada vértice da face
        for idx in face:
            if T[idx] is None:
                T[idx] = [t_x, t_y, t_z, w]
                count[idx] = 1
            else:
                T[idx][0] += t_x
                T[idx][1] += t_y
                T[idx][2] += t_z
                T[idx][3] += w
                count[idx] += 1
    
    # Média das tangentes acumuladas e normalização final
    result = []
    for i in range(len(vertices)):
        if T[i] is None:
            result.append((0.0, 0.0, 0.0, 1))
        else:
            t_x, t_y, t_z, w = T[i]
            # Média das tangentes
            avg_t_x = t_x / count[i]
            avg_t_y = t_y / count[i]
            avg_t_z = t_z / count[i]
            avg_w = int(round(w / count[i]))
            
            # Normalizar
            length = math.sqrt(avg_t_x*avg_t_x + avg_t_y*avg_t_y + avg_t_z*avg_t_z)
            if length > 0:
                avg_t_x /= length
                avg_t_y /= length
                avg_t_z /= length
            
            result.append((avg_t_x, avg_t_y, avg_t_z, avg_w))
    
    return result
