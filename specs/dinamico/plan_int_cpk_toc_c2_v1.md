Adicionar `inspecionar_cpk(caminho)` em `dc/inspecionar_v2.py`, importável via `from dc.inspecionar_v2 import inspecionar_cpk`.
Deve chamar `dc.cpk_toc.listar(caminho)` uma única vez, com o argumento inalterado (str ou Path), via lookup dinâmico no módulo `dc.cpk_toc`.
Retornar `{'total_arquivos': len(entradas), 'arquivos': entradas}`, sem filtrar ou alterar as entradas retornadas.
Não capturar, converter nem suprimir exceções de `listar`: `ValueError` de formato inválido/arquivo truncado e demais propagam com mesmo tipo e mensagem.
Casos limite: TOC vazia → `total_arquivos == 0` e `arquivos == []`; N entradas → `total_arquivos == N` na mesma ordem.
Manter `main`/`_rota` existentes inalterados.
