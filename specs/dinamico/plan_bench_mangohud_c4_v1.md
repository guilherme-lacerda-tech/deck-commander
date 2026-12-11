Especificação: dc/medicao/mangohud_csv.py

Função resumir(texto: str, minimo_s: float = 60.0) -> dict
- Se não encontrar linha de cabeçalho contendo 'fps' e 'frametime', deve levantar ValueError.
- Se a coluna 'cpu_temp' ou 'gpu_temp' estiver ausente, 'cpu_temp_max' ou 'gpu_temp_max' deve ser None.
- Se presentes, calcula o valor máximo de cada temperatura entre as amostras válidas.
- Mapeia colunas por nome independentemente da ordem.
- duracao_s = (elapsed_ultimo - elapsed_primeiro) / 1e9.
- fps_medio = média(1000 / frametime) arredondado para 2 casas decimais.
- frametime_p99_ms = percentil 99 de frametime pelo índice ceil(0.99*n)-1 da lista ordenada, arredondado para 2 casas.
- low_1pct = round(1000 / frametime_p99_ms, 2).
- valido é True se amostras >= 100 e duracao_s >= minimo_s. Se inválido, motivo explica o motivo.
