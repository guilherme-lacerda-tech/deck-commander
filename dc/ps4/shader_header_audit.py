import struct
import json
import sys

def localizar(code: bytes) -> int | None:
    if not isinstance(code, bytes) or len(code) < 8:
        raise ValueError("Entrada inválida")
    
    first_word, second_word = struct.unpack_from('<II', code, 0)
    if first_word != 0xBEEB03FF:
        return None
    
    candidate_offset = (second_word + 1) * 8
    if candidate_offset + 7 > len(code):
        return None
    
    if code[candidate_offset:candidate_offset+7] == b'OrbShdr':
        return candidate_offset
    else:
        return None

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python -m dc.ps4.shader_header_audit <caminho>")
        sys.exit(1)
    
    arquivo = sys.argv[1]
    with open(arquivo, 'rb') as f:
        code = f.read()
    
    resultado = localizar(code)
    print(json.dumps({'offset': resultado, 'header_encontrado': resultado is not None}))
