import json
import os

def resumir(fila_path, metricas_path):
    # Ler fila
    try:
        with open(fila_path, 'r', encoding='utf-8') as f:
            fila = json.load(f)
    except Exception:
        raise ValueError("fila inválida")
    
    if not isinstance(fila, list):
        raise ValueError("fila inválida")
    
    estado_count = {}
    concluidas_unicas = set()
    
    for item in fila:
        if not isinstance(item, dict) or 'estado' not in item or 'id' not in item:
            continue
        estado = item['estado']
        estado_count[estado] = estado_count.get(estado, 0) + 1
        if estado == 'CONCLUIDA':
            concluidas_unicas.add(item['id'])
    
    # Processar métricas
    por_equipamento = {}
    linhas_invalidas = 0
    
    try:
        with open(metricas_path, 'r', encoding='utf-8') as f:
            total_size = 0
            for line in f:
                total_size += len(line)
                if total_size > 32 * 1024 * 1024:
                    raise ValueError("arquivo de métricas excede 32MiB")
                try:
                    data = json.loads(line.strip())
                except Exception:
                    linhas_invalidas += 1
                    continue
                
                if not isinstance(data, dict):
                    linhas_invalidas += 1
                    continue
                
                equipamento = data.get('equipamento')
                passou = data.get('passou')
                duracao_s = data.get('duracao_s')
                tokens_saida = data.get('tokens_saida')
                
                if not isinstance(equipamento, str) or not isinstance(passou, bool) or \
                   not isinstance(duracao_s, (int, float)) or duracao_s < 0 or not (isinstance(tokens_saida, int) and tokens_saida >= 0):
                    linhas_invalidas += 1
                    continue
                
                if equipamento not in por_equipamento:
                    por_equipamento[equipamento] = {'tentativas': 0, 'aprovadas': 0, 'segundos': 0, 'tokens': 0}
                
                e = por_equipamento[equipamento]
                e['tentativas'] += 1
                if passou:
                    e['aprovadas'] += 1
                e['segundos'] += duracao_s
                e['tokens'] += tokens_saida
    
    except FileNotFoundError:
        pass  # métricas ausentes -> zero
    
    return {
        'fila': estado_count,
        'por_equipamento': por_equipamento,
        'linhas_invalidas': linhas_invalidas,
        'concluidas_unicas': len(concluidas_unicas)
    }
