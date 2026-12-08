import json
from pathlib import Path

def carregar(caminho: str, jogo: str) -> dict:
    try:
        with open(caminho, 'r', encoding='utf-8') as f:
            dados = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError, UnicodeDecodeError):
        raise ValueError("Arquivo inválido ou não encontrado.")

    if isinstance(dados, dict):
        jogos = dados.get('jogos', [])
    elif isinstance(dados, list):
        jogos = dados
    else:
        raise ValueError("Schema inválido: esperado lista de jogos ou objeto com chave 'jogos'.")

    if not jogos:
        raise ValueError("Lista de jogos vazia.")

    jogo_norm = jogo.lower()
    jogos_encontrados = []

    for item in jogos:
        if not isinstance(item, dict):
            raise ValueError("Item da lista de jogos inválido.")
        if 'jogo' not in item:
            raise ValueError("Item da lista de jogos ausente da chave 'jogo'.")

        if item['jogo'].lower() == jogo_norm:
            if jogos_encontrados:
                raise ValueError("Jogo duplicado.")

            plataforma = item.get('plataforma', 'Desconhecido')
            arquivos_raw = item.get('arquivos', [])

            if not isinstance(arquivos_raw, list):
                raise ValueError("Chave 'arquivos' deve ser uma lista.")

            arquivos = []
            for arquivo in arquivos_raw:
                if not isinstance(arquivo, dict):
                    raise ValueError("Item de arquivos inválido.")
                if 'caminho' not in arquivo:
                    raise ValueError("Item de arquivos ausente da chave 'caminho'.")
                if 'formatos' not in arquivo:
                    raise ValueError("Item de arquivos ausente da chave 'formatos'.")

                caminho_arq = arquivo['caminho']
                formatos = arquivo['formatos']

                if not isinstance(caminho_arq, str) or not caminho_arq:
                    raise ValueError("Caminho inválido.")
                if not isinstance(formatos, list):
                    raise ValueError("Formatos devem ser uma lista.")

                arquivos.append({'caminho': caminho_arq, 'formatos': formatos})

            arquivos.sort(key=lambda x: x['caminho'])
            jogos_encontrados.append({
                'plataforma': plataforma,
                'arquivos': arquivos
            })

    if not jogos_encontrados:
        raise ValueError(f"Nenhum arquivo encontrado para o jogo '{jogo}'.")

    return {
        'jogo': jogo,
        'plataforma': jogos_encontrados[0]['plataforma'],
        'arquivos': jogos_encontrados[0]['arquivos']
    }
