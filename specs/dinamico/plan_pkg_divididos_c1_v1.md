Módulo dc/pkg_divididos com a função agrupar(nomes: list[str]) -> list[dict].
Reconhece partes de dumps divididos por dois padrões sensíveis a maiúsculas:
1. Sufixo '.666' + 2 dígitos (ex: 'a.66600'): base = nome[:-6], índice = int(dígitos), índice inicial = 0.
2. Sufixo '.' + 3 dígitos (ex: 'b.001'): base = nome[:-4], índice = int(dígitos), índice inicial = 1.
Testar padrão 1 antes do padrão 2. Nomes sem esses padrões são ignorados para formação de bases.
Retorna lista de dicts ordenada alfabeticamente por 'base'.
Estrutura do dict por base:
- 'base': str
- 'partes': list[str] ordenada pelo índice numérico crescente das partes
- 'faltando': list[int] com índices ausentes no intervalo [índice_inicial .. maior_índice_encontrado]
- 'completo': bool (True se 'faltando' for vazio)
- 'conflito': bool (True se a exata string 'base' também estiver presente na lista 'nomes')
