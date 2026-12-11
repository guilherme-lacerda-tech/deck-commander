Função `analisar(texto: str) -> dict` processa logs PS4 no formato shadPS4/bbport. Retorna:
- 'por_nivel': contagem por nível (Trace, Debug, Info, Warning, Error, Critical)
- 'por_classe': contagem por classe
- 'nao_implementadas': lista de (funcao, contagem) para mensagens com 'unimplemented', 'not implemented', 'stub' ou 'unresolved'
- 'fatal': primeira linha com nível Critical ou None
- 'linhas_invalidas': quantidade de linhas sem formato válido
Trata linhas vazias e ignora conteúdo inválido.
