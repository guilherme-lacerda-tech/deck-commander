Função `analisar(texto: str)` retorna dict com:
- 'por_nivel': contagem por nível (Trace, Debug, Info, Warning, Error, Critical)
- 'por_classe': contagem por classe
- 'nao_implementadas': lista de (funcao, contagem), ordenada por contagem desc e nome asc, para mensagens com 'unimplemented', 'not implemented', 'stub' ou 'unresolved'
- 'fatal': primeira linha com nível Critical ou None
- 'linhas_invalidas': int com linhas que não seguem o padrão

Casos limite: linhas vazias, múltiplas palavras-chave, maiúsculas, ordem de função.
