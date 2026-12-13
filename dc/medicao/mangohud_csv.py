"""Leitura das amostras CSV exportadas pelo MangoHud."""

import csv
import io
import math


def resumir(texto: str, minimo_s: float = 60.0) -> dict:
    """Resume as amostras que sucedem o cabeçalho MangoHud válido."""
    linhas = list(csv.reader(io.StringIO(texto)))
    cabecalho = next(
        (indice for indice, linha in enumerate(linhas)
         if "fps" in linha and "frametime" in linha),
        None,
    )
    if cabecalho is None:
        raise ValueError("Cabeçalho MangoHud com fps e frametime não encontrado")

    colunas = linhas[cabecalho]
    obrigatorias = ("fps", "frametime", "elapsed")
    if any(nome not in colunas for nome in obrigatorias):
        raise ValueError("Cabeçalho MangoHud incompleto")

    indices = {nome: colunas.index(nome) for nome in colunas}
    tem_cpu_temp = "cpu_temp" in indices
    tem_gpu_temp = "gpu_temp" in indices
    dados = []
    for linha in linhas[cabecalho + 1:]:
        try:
            frametime = float(linha[indices["frametime"]])
            elapsed = int(linha[indices["elapsed"]])
            if frametime <= 0:
                continue
            cpu_temp = float(linha[indices["cpu_temp"]]) if tem_cpu_temp else None
            gpu_temp = float(linha[indices["gpu_temp"]]) if tem_gpu_temp else None
        except (IndexError, ValueError):
            continue
        dados.append((frametime, elapsed, cpu_temp, gpu_temp))

    amostras = len(dados)
    duracao_s = ((dados[-1][1] - dados[0][1]) / 1e9) if dados else 0.0
    frametimes = [dado[0] for dado in dados]
    if frametimes:
        p99 = sorted(frametimes)[math.ceil(0.99 * amostras) - 1]
        fps_medio = sum(1000 / valor for valor in frametimes) / amostras
        low_1pct = 1000 / p99
    else:
        p99 = fps_medio = low_1pct = 0.0

    valido = duracao_s >= minimo_s and amostras >= 100
    motivos = []
    if amostras < 100:
        motivos.append("Amostras insuficientes")
    if duracao_s < minimo_s:
        motivos.append(f"Duração insuficiente: {duracao_s:.2f}s")

    return {
        "amostras": amostras,
        "duracao_s": round(duracao_s, 2),
        "fps_medio": round(fps_medio, 2),
        "low_1pct": round(low_1pct, 2),
        "frametime_p99_ms": round(p99, 2),
        "cpu_temp_max": max(dado[2] for dado in dados) if tem_cpu_temp and dados else None,
        "gpu_temp_max": max(dado[3] for dado in dados) if tem_gpu_temp and dados else None,
        "valido": valido,
        "motivo": "" if valido else "; ".join(motivos),
    }
