import os

def inventariar(pasta):
    if not os.path.isdir(pasta):
        raise ValueError(f"Path not a directory: {pasta}")
    
    results = []
    max_depth = 10000
    
    def walk_recursive(current_dir, depth):
        if depth > max_depth:
            return
        
        try:
            entries = os.listdir(current_dir)
        except PermissionError:
            return
            
        for entry in entries:
            full_path = os.path.join(current_dir, entry)
            
            if not os.path.isfile(full_path):
                continue
                
            # Verificar extensão
            _, ext = os.path.splitext(entry)
            if ext.lower() not in ['.prx', '.sprx']:
                continue
            
            try:
                file_stat = os.stat(full_path)
                file_size = file_stat.st_size
                file_type = 'desconhecido'
                
                if file_size >= 4:
                    with open(full_path, 'rb') as f:
                        header = f.read(4)
                        if header[:3] == b'SCE':
                            file_type = 'SCE'
                        elif header == b'\x7fELF':
                            file_type = 'ELF'
                
                rel_path = os.path.relpath(full_path, pasta)
                results.append({
                    'caminho': rel_path,
                    'tamanho': file_size,
                    'tipo': file_type
                })
                
            except (IOError, OSError):
                continue
                
            if os.path.isdir(full_path):
                walk_recursive(full_path, depth + 1)
    
    walk_recursive(pasta, 0)
    
    results.sort(key=lambda x: x['caminho'])
    return results
