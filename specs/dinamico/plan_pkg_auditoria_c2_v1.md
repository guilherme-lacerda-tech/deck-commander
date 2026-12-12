Especificação do Módulo dc.pkg_auditoria:

- veredito(item: dict) -> dict:
  Analisa dicionário de entrada (chaves ausentes tratadas como None/False). Retorna dict com 'reaproveitavel', 'recuperacao', 'novo_dump', 'motivo'.
  Regras em ordem estrita de prioridade:
  1. completo falso: (False, 'completar_download', False, 'arquivo_incompleto')
  2. integro is False: (False, 'baixar_de_novo', False, 'falha_integridade')
  3. formato is None: (False, 'investigar_formato', False, 'formato_desconhecido')
  4. adaptador is None: (False, 'aguardar_adaptador', False, 'adaptador_indisponivel')
  5-7. protegido=True ('conteudo_protegido'), executavel='ausente' ('executavel_ausente'), executavel='cifrado' ('executavel_cifrado'):
       reaproveitavel=False; recuperacao='dump_pelo_console' e novo_dump=True se plataforma=='ps4', senão recuperacao='sem_caminho_autorizado' e novo_dump=False.
  8. executavel != 'claro': (False, 'analisar_executavel', False, 'executavel_indeterminado')
  9. senão: (True, 'pronto', False, 'ok')

- resumo(linhas: list[dict]) -> dict:
  Acumula estatísticas: {'total': len(linhas), 'reaproveitaveis': int, 'novo_dump': int, 'por_motivo': dict[str, int]}.
