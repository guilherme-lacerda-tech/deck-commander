import json
import sys

def inspecionar(words: list[int]) -> list[dict]:
    if not isinstance(words, list):
        raise ValueError("Entrada deve ser uma lista.")
    
    if not all(isinstance(w, int) and not isinstance(w, bool) for w in words):
        raise ValueError("Todos os elementos devem ser inteiros (bool não permitido).")
    
    if not all(0 <= w <= 0xffffffff for w in words):
        raise ValueError("Todos os valores devem estar no intervalo 0..0xffffffff.")
    
    results = []
    i = 0
    n = len(words)
    
    while i < n:
        if (words[i] >> 30) != 3:
            raise ValueError(f"Pacote truncado ou inválido no índice {i}: bits 31:30 não são 3.")
        
        opcode = (words[i] >> 8) & 0xff
        count_bits = (words[i] >> 16) & 0x3fff
        count = count_bits + 1
        
        if i + 1 + count > n:
            raise ValueError(f"Pacote truncado no índice {i}: necessário {count} palavras de corpo, mas faltam.")
        
        if opcode == 0x39:
            if count != 2:
                raise ValueError(f"MEM_SEMAPHORE no índice {i} tem corpo com {count} palavras, mas deve ter exatamente 2.")
            
            word_lo = words[i + 1]
            word_hi = words[i + 2]
            
            endereco = ((word_hi & 0xff) << 32) | (word_lo & 0xfffffff8)
            sinaliza = ((word_hi >> 29) & 7) == 6
            escreve_um = bool((word_hi >> 20) & 1)
            
            results.append({
                'indice': i,
                'endereco': endereco,
                'sinaliza': sinaliza,
                'escreve_um': escreve_um
            })
        
        i += 1 + count
    
    return results

def main():
    if len(sys.argv) != 2:
        print("Uso: python -m dc.ps4.pm4_semaforo_audit <arquivo.json>", file=sys.stderr)
        sys.exit(1)
    
    filename = sys.argv[1]
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Erro: Arquivo '{filename}' não encontrado.", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Erro: JSON inválido em '{filename}': {e}", file=sys.stderr)
        sys.exit(1)
    
    if not isinstance(data, list):
        print("Erro: O JSON deve conter uma lista.", file=sys.stderr)
        sys.exit(1)
    
    try:
        resultado = inspecionar(data)
        print(json.dumps(resultado, indent=2))
    except ValueError as e:
        print(f"Erro de inspeção: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
