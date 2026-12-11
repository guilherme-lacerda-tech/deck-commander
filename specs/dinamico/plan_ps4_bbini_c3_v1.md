ESPECIFICAÇÃO DE REQUISITOS (dc/ps4/bbport_ini.py):

- ler(texto: str) -> dict[str, str]:
  Processa texto INI ignorando linhas vazias, comentários (# ou ;) e seções ([secao]).
  Retorna dict com chave/valor sem espaços nas pontas. Última ocorrência da chave vence.

- mesclar(texto: str, novos: dict[str, str]) -> str:
  Substitui valores de chaves existentes mantendo a linha original formatada como 'chave=valor\n'.
  Preserva comentários, seções, ordem e linhas intocadas.
  Adiciona chaves ausentes de 'novos' ao final (na ordem de inserção do dict) uma por linha.
  Garante que o texto retornado sempre termine com '\n', mesmo se a entrada não terminar em '\n'.

- perfil_deck(nivel: str) -> dict[str, str]:
  Retorna {'output_res': val} para 'minimo' (960x540), 'baixo' (1280x720) e 'medio' (1280x800).
  Lança ValueError para qualquer outro nível.
