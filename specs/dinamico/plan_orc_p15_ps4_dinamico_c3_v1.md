Módulo dc.ps4.dinamico:
Função ler(dados: bytes) -> dict:
- Valida se len(dados) é múltiplo de 16 (entradas de 16 bytes em formato struct "<qQ"). Caso contrário, lança ValueError.
- Processa entradas sequenciais de 16 bytes lendo (tag, valor).
- Se encontrar tag == 0 (DT_NULL), interrompe a leitura imediatamente e retorna o resultado acumulado.
- Se percorrer todo o buffer sem encontrar tag == 0, lança ValueError.
- Se tag == 0x6100000F, adiciona valor a "needed".
- Mapeia tags PS4/ELF conhecidas no dicionário "tags".
- Retorna dict com estrutura {"needed": list[int], "tags": dict[str, int]}.
