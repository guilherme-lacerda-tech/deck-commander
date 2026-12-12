Especificação para dc/ps4/bbport_ini.py:

- ler(texto: str) -> dict: Parseia ini ignorando comentários ('#', ';'), cabeçalhos ('[...]') e linhas vazias. Retorna dict str->str sem espaços extras. A última ocorrência de cada chave vence.
- mesclar(texto: str, novos: dict) -> str: Altera valores de chaves existentes na mesma linha (formato 'chave=valor', sem espaços). Preserva a ordem original e linhas de comentário/seção. Adiciona chaves ausentes de 'novos' ao final do conteúdo, uma por linha, na ordem do dicionário. Garante que o texto retornado e todas as linhas contidas nele terminem com '\n'.
- perfil_deck(nivel: str) -> dict: Retorna dict com 'output_res' para 'minimo' ('960x540'), 'baixo' ('1280x720') e 'medio' ('1280x800'). Lança ValueError caso o nível seja inválido.
