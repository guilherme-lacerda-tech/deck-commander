Implemente `dc/ps4/bbport_ini.py` com:
1. `ler(texto: str) -> dict`: Parseia INI. Ignora linhas vazias, comentários (`#`, `;`) e cabeçalhos `[secao]`. Suporta `chave = valor` (espaços opcionais). Última ocorrência vence.
2. `mesclar(texto: str, novos: dict) -> str`: Atualiza valores de chaves existentes na mesma linha (formato `chave=valor`, sem espaços). Preserva ordem e outras linhas. Adiciona chaves novas no fim (ordem do dict). Termina com `\n`.
3. `perfil_deck(nivel: str) -> dict`: Mapeia níveis para resoluções. 'minimo'->960x540, 'baixo'->1280x720, 'medio'->1280x800. Outro nível -> ValueError.
