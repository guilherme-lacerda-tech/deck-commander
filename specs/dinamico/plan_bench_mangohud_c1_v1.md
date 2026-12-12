Implemente `resumir(texto: str, minimo_s: float = 60.0) -> dict` em `dc/medicao/mangohud_csv.py`.
1. Localize a linha de cabeçalho começando com 'fps,frametime' (ou contendo essas colunas) para definir a ordem das colunas.
2. Extraia as linhas de dados subsequentes, mapeando valores pelas colunas: fps, frametime, cpu_temp, gpu_temp, elapsed.
3. Calcule:
   - `amostras`: número de linhas de dados.
   - `duracao_s`: (último - primeiro) / 1e9 (baseado em `elapsed`).
   - `fps_medio`: média de (1000 / frametime) para cada amostra.
   - `low_1pct`: 1000 / (percentil 99 de frametime). Percentil calculado por ordenação e índice `ceil(0.99*n)-1`.
   - `frametime_p99_ms`: valor do percentil 99 de frametime.
   - `cpu_temp_max`, `gpu_temp_max`: máximos das colunas.
   - `valido`: `duracao_s >= minimo_s` e `amostras >= 100`.
   - `motivo`: str vazio se válido, caso contrário descreva o motivo.
4. Tratamento de erros: se colunas faltarem ou linhas forem insuficientes, trate adequadamente (ex: retornar valid=False com motivo).
5. O teste deve verificar a invariância à ordem das colunas no cabeçalho.
