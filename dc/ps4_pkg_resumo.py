import struct
from dc import ps4_pkg, intake

def resumir(caminho):
    with open(caminho, 'rb') as f:
        header = f.read(128)
        if not header.startswith(b'\x7fCNT'):
            raise ValueError("Header inválido")
        
        entry_count = struct.unpack('>I', header[16:20])[0]
        content_id = header[64:100].decode('ascii').rstrip('\x00')
        
        entries = ps4_pkg.listar(caminho)
        if len(entries) != entry_count:
            raise ValueError("Contagem de entradas incorreta")
        
        sfo_entry = None
        cifradas = 0
        
        for e in entries:
            if e['cifrada']:
                cifradas += 1
            elif e['nome'] == 'param.sfo':
                if sfo_entry is not None:
                    raise ValueError("Múltiplos SFO encontrados")
                sfo_entry = e
        
        title_id = None
        versao = None
        
        if sfo_entry and not sfo_entry['cifrada']:
            f.seek(sfo_entry['offset'])
            data = f.read(sfo_entry['tamanho'])
            if len(data) < 20 or len(data) > 65536:
                raise ValueError("Tamanho inválido para param.sfo")
            
            try:
                sfo_data = intake.parse_sfo(data)
                title_id = sfo_data.get('TITLE_ID')
                versao = sfo_data.get('APP_VER') or sfo_data.get('VERSION')
            except Exception:
                pass
        
        return {
            'content_id': content_id,
            'entry_count': entry_count,
            'title_id': title_id,
            'versao': versao,
            'entradas_cifradas': cifradas
        }
