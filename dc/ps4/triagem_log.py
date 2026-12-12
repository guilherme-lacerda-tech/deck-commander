import json
import sys
from pathlib import Path

def analisar(log: str) -> dict:
    if not isinstance(log, str):
        raise ValueError("Entrada deve ser uma string")

    eventos = []
    linhas = log.splitlines()

    for i, linha_original in enumerate(linhas, start=1):
        linha_lower = linha_original.lower()

        # Categoria: fence_nao_implementado
        if 'signalfence' in linha_lower and 'unreachable' in linha_lower:
            eventos.append({
                'linha': i,
                'categoria': 'fence_nao_implementado',
                'texto': linha_original
            })
            continue

        # Categoria: metadata_shader_ausente
        if 'shader binary info not found' in linha_lower:
            eventos.append({
                'linha': i,
                'categoria': 'metadata_shader_ausente',
                'texto': linha_original
            })
            continue

        # Categoria: modulo_ausente
        if 'provided file' in linha_lower and 'does not exist' in linha_lower:
            eventos.append({
                'linha': i,
                'categoria': 'modulo_ausente',
                'texto': linha_original
            })
            continue

        # Categoria: erro_critico
        if '<critical>' in linha_lower:
            eventos.append({
                'linha': i,
                'categoria': 'erro_critico',
                'texto': linha_original
            })
            continue

    return {
        'eventos': eventos,
        'execucao_comprovada': False
    }

def main():
    if len(sys.argv) < 2:
        print(json.dumps({'error': 'Uso: python -m dc.ps4.triagem_log <caminho_do_log>'}), file=sys.stderr)
        sys.exit(1)

    caminho_arquivo = sys.argv[1]
    try:
        with open(caminho_arquivo, 'r', encoding='utf-8', errors='replace') as f:
            conteudo = f.read()
    except Exception as e:
        print(json.dumps({'error': f'Erro ao ler arquivo: {str(e)}'}), file=sys.stderr)
        sys.exit(1)

    resultado = analisar(conteudo)
    print(json.dumps(resultado, ensure_ascii=False))

if __name__ == '__main__':
    main()
