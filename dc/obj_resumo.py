import os
from pathlib import Path

def resumir(caminho):
    caminho = Path(caminho)
    if not caminho.is_file():
        raise ValueError("Arquivo inválido")
    
    try:
        file_size = caminho.stat().st_size
    except OSError:
        raise ValueError("Arquivo inválido")
    if file_size > 32 * 1024 * 1024:
        raise ValueError("Arquivo excede limite de metadados")
    
    max_entries = 100000
    line_limit = 1024 * 1024
    
    vertices_count = 0
    normals_count = 0
    uvs_count = 0
    faces_count = 0
    triangulos_estimados = 0
    materiais = []
    bounds = None
    
    def update_bounds(x, y, z):
        nonlocal bounds
        if bounds is None:
            bounds = [[x, y, z], [x, y, z]]
        else:
            if x < bounds[0][0]: bounds[0][0] = x
            if y < bounds[0][1]: bounds[0][1] = y
            if z < bounds[0][2]: bounds[0][2] = z
            if x > bounds[1][0]: bounds[1][0] = x
            if y > bounds[1][1]: bounds[1][1] = y
            if z > bounds[1][2]: bounds[1][2] = z
    
    def parse_float(val):
        try:
            f = float(val)
            if f != f:
                raise ValueError
            return f
        except ValueError:
            raise ValueError("Coordenadas inválidas")
    
    def parse_int(val):
        try:
            return int(val)
        except ValueError:
            raise ValueError("Índices de face inválidos")
    
    def validate_index(idx, total, name):
        if idx == 0:
            raise ValueError(f"Índice {name} zero")
        if idx > 0:
            if idx > total:
                raise ValueError(f"Índice {name} fora de intervalo")
        else:
            if -idx > total:
                raise ValueError(f"Índice {name} fora de intervalo")
    
    with open(caminho, 'rb') as f:
        while True:
            line_bytes = f.readline(line_limit + 1)
            if not line_bytes:
                break
            if len(line_bytes) > line_limit:
                raise ValueError("Linha excede limite")
            line = line_bytes.decode('utf-8', errors='ignore').rstrip('\n\r')
            if line.endswith('\\'):
                raise ValueError("Continuação de linha não suportada")
            if '#' in line:
                line = line.split('#', 1)[0]
            line = line.strip()
            if not line:
                continue
            
            parts = line.split()
            if not parts:
                continue
            cmd = parts[0]
            args = parts[1:]
            
            if cmd == 'v':
                if len(args) < 3:
                    raise ValueError("Coordenadas inválidas")
                x = parse_float(args[0])
                y = parse_float(args[1])
                z = parse_float(args[2])
                update_bounds(x, y, z)
                vertices_count += 1
                if vertices_count > max_entries:
                    raise ValueError("Arquivo excede limite de entradas")
            
            elif cmd == 'vn':
                if len(args) < 3:
                    raise ValueError("Coordenadas inválidas")
                parse_float(args[0])
                parse_float(args[1])
                parse_float(args[2])
                normals_count += 1
                if normals_count > max_entries:
                    raise ValueError("Arquivo excede limite de entradas")
            
            elif cmd == 'vt':
                if len(args) < 1 or len(args) > 3:
                    raise ValueError("Coordenadas inválidas")
                for a in args:
                    parse_float(a)
                uvs_count += 1
                if uvs_count > max_entries:
                    raise ValueError("Arquivo excede limite de entradas")
            
            elif cmd == 'f':
                if len(args) < 3:
                    raise ValueError("Face inválida")
                face_vertex_count = 0
                for spec in args:
                    parts_spec = spec.split('/')
                    if len(parts_spec) == 1:
                        v_idx_str, uv_idx_str, norm_idx_str = parts_spec[0], '', ''
                    elif len(parts_spec) == 2:
                        v_idx_str, uv_idx_str, norm_idx_str = parts_spec[0], parts_spec[1], ''
                    elif len(parts_spec) == 3:
                        v_idx_str, uv_idx_str, norm_idx_str = parts_spec
                    else:
                        raise ValueError("Índices de face inválidos")
                    
                    v_idx = parse_int(v_idx_str) if v_idx_str else 0
                    uv_idx = parse_int(uv_idx_str) if uv_idx_str else 0
                    norm_idx = parse_int(norm_idx_str) if norm_idx_str else 0
                    
                    validate_index(v_idx, vertices_count, 'vértice')
                    if uv_idx != 0:
                        validate_index(uv_idx, uvs_count, 'uv')
                    if norm_idx != 0:
                        validate_index(norm_idx, normals_count, 'normal')
                    
                    face_vertex_count += 1
                
                faces_count += 1
                if faces_count > max_entries:
                    raise ValueError("Arquivo excede limite de entradas")
                triangulos_estimados += max(0, face_vertex_count - 2)
            
            elif cmd == 'usemtl':
                if args:
                    mat_name = ' '.join(args)
                    if mat_name not in materiais:
                        materiais.append(mat_name)
            
            elif cmd == 'mtllib':
                pass
    
    return dict(
        vertices=vertices_count,
        normais=normals_count,
        uvs=uvs_count,
        faces=faces_count,
        triangulos_estimados=triangulos_estimados,
        bounds=bounds,
        materiais=materiais
    )
