import csv
import io
from typing import Dict, List, Tuple

def resumir(texto: str, minimo_s: float = 60.0) -> dict:
    # Ler linhas do CSV
    linhas = list(csv.reader(io.StringIO(texto)))
    if len(linhas) < 3:
        return {
            'amostras': 0,
            'duracao_s': 0.0,
            'fps_medio': 0.0,
            'low_1pct': 0.0,
            'frametime_p99_ms': 0.0,
            'cpu_temp_max': 0.0,
            'gpu_temp_max': 0.0,
            'valido': False,
            'motivo': 'Dados insuficientes'
        }

    # Encontrar linha de cabeçalho
    cabecalho = None
    for i, linha in enumerate(linhas):
        if 'fps' in linha and 'frametime' in linha:
            cabecalho = i
            break

    if cabecalho is None:
        return {
            'amostras': 0,
            'duracao_s': 0.0,
            'fps_medio': 0.0,
            'low_1pct': 0.0,
            'frametime_p99_ms': 0.0,
            'cpu_temp_max': 0.0,
            'gpu_temp_max': 0.0,
            'valido': False,
            'motivo': 'Cabeçalho inválido'
        }

    # Mapear colunas
    colunas = linhas[cabecalho]
    idx_fps = colunas.index('fps')
    idx_frametime = colunas.index('frametime')
    idx_cpu_temp = colunas.index('cpu_temp') if 'cpu_temp' in colunas else -1
    idx_gpu_temp = colunas.index('gpu_temp') if 'gpu_temp' in colunas else -1
    idx_elapsed = colunas.index('elapsed')

    # Extrair dados
    dados = []
    for i in range(cabecalho + 1, len(linhas)):
        linha = linhas[i]
        try:
            fps = float(linha[idx_fps])
            frametime = float(linha[idx_frametime])
            cpu_temp = float(linha[idx_cpu_temp]) if idx_cpu_temp != -1 else 0.0
            gpu_temp = float(linha[idx_gpu_temp]) if idx_gpu_temp != -1 else 0.0
            elapsed = int(linha[idx_elapsed])
            dados.append((fps, frametime, cpu_temp, gpu_temp, elapsed))
        except (ValueError, IndexError):
            continue

    if len(dados) < 100:
        return {
            'amostras': len(dados),
            'duracao_s': 0.0,
            'fps_medio': 0.0,
            'low_1pct': 0.0,
            'frametime_p99_ms': 0.0,
            'cpu_temp_max': 0.0,
            'gpu_temp_max': 0.0,
            'valido': False,
            'motivo': 'Amostras insuficientes'
        }

    # Calcular métricas
    amostras = len(dados)
    primeiro = dados[0][4]
    ultimo = dados[-1][4]
    duracao_s = (ultimo - primeiro) / 1e9

    if duracao_s < minimo_s:
        return {
            'amostras': amostras,
            'duracao_s': duracao_s,
            'fps_medio': 0.0,
            'low_1pct': 0.0,
            'frametime_p99_ms': 0.0,
            'cpu_temp_max': 0.0,
            'gpu_temp_max': 0.0,
            'valido': False,
            'motivo': f'Duração insuficiente: {duracao_s:.2f}s'
        }

    # Calcular FPS médio
    frametimes = [d[1] for d in dados]
    fps_medio = sum(1000 / ft for ft in frametimes) / amostras

    # Percentil 99 de frametime
    sorted_ft = sorted(frametimes)
    n = len(sorted_ft)
    idx_99 = max(0, int(n * 0.99) - 1)
    frametime_p99_ms = sorted_ft[idx_99]
    low_1pct = 1000 / frametime_p99_ms

    # Máximos de temperatura
    cpu_temps = [d[2] for d in dados]
    gpu_temps = [d[3] for d in dados]
    cpu_temp_max = max(cpu_temps) if cpu_temps else 0.0
    gpu_temp_max = max(gpu_temps) if gpu_temps else 0.0

    return {
        'amostras': amostras,
        'duracao_s': duracao_s,
        'fps_medio': round(fps_medio, 2),
        'low_1pct': round(low_1pct, 2),
        'frametime_p99_ms': round(frametime_p99_ms, 2),
        'cpu_temp_max': cpu_temp_max,
        'gpu_temp_max': gpu_temp_max,
        'valido': True,
        'motivo': ''
    }
