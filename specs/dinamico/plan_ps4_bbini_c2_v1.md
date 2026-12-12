Implemente `dc/ps4/bbport_ini.py` com:
1. `ler(texto: str) -> dict`: Parseia INI. Ignora linhas vazias, comentários (`#`, `;`) e cabeçalhos `[secao]`. Formatos `chave=valor` ou `chave = valor`. Última ocorrência vence. Retorna dict com valores como str sem espaços nas pontas.
2. `mesclar(texto: str, novos: dict) -> str`: Atualiza valores de chaves existentes na mesma linha (formato `chave=valor`, sem espaços). Preserva comentários, ordem e outras linhas. Adiciona chaves ausentes no fim, uma por linha, na ordem do dict. Resultado termina com `\n`.
3. `perfil_deck(nivel: str) -> dict`: Retorna `{'output_res': '960x540'}` para 'minimo', `'1280x720'` para 'baixo', `'1280x800'` para 'medio'. Lança `ValueError` para outros níveis.
