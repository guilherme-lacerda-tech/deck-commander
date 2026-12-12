Especificação do módulo `dc.pkg_divididos`:

- `agrupar(nomes: list[str]) -> list[dict]`: Agrupa arquivos de dumps divididos por base.
- Padrão 1: nome termina com '.666' + 2 dígitos (ex: 'a.bin.66600'). Base = nome[:-6], índice = int(2 dígitos finais), índice inicial esperado = 0.
- Padrão 2: nome termina com '.' + 3 dígitos (ex: 'b.iso.001'). Base = nome[:-4], índice = int(3 dígitos finais), índice inicial esperado = 1.
- Testar Padrão 1 antes do Padrão 2. Comparação sensível a maiúsculas/minúsculas.
- Nomes que não se ajustam aos padrões não geram grupo, mas se o nome for idêntico à base de algum grupo, marca `conflito = True`.
- Retorna lista de dicionários ordenada por `base` em ordem lexicográfica.
- Estrutura de cada dicionário:
  - `base`: str (nome base sem o sufixo de parte)
  - `partes`: list[str] (nomes dos arquivos de partes ordenados pelo índice numérico crescente)
  - `completo`: bool (True se `faltando` for lista vazia)
  - `faltando`: list[int] (índices ausentes entre o índice inicial esperado e o maior índice encontrado)
  - `conflito`: bool (True se a string exata da `base` estiver presente na lista de entrada `nomes`)
