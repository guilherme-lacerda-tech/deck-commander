dc.pkg_auditoria
veredito(item: dict) -> dict: Regras (ordem):
1. completo=False -> (False, 'completar_download', False, 'arquivo_incompleto')
2. integro=False -> (False, 'baixar_de_novo', False, 'falha_integridade')
3. formato=None -> (False, 'investigar_formato', False, 'formato_desconhecido')
4. adaptador=None -> (False, 'aguardar_adaptador', False, 'adaptador_indisponivel')
5. protegido -> (False, 'dump_pelo_console' se ps4 else 'sem_caminho_autorizado', ps4, 'conteudo_protegido')
6. executavel='ausente' -> (False, 'dump_pelo_console' se ps4 else 'sem_caminho_autorizado', ps4, 'executavel_ausente')
7. executavel='cifrado' -> (False, 'dump_pelo_console' se ps4 else 'sem_caminho_autorizado', ps4, 'executavel_cifrado')
8. executavel!='claro' -> (False, 'analisar_executavel', False, 'executavel_indeterminado')
9. senão -> (True, 'pronto', False, 'ok')
resumo(linhas: list[dict]) -> dict: {'total': int, 'reaproveitaveis': int, 'novo_dump': int, 'por_motivo': dict[str, int]}
Chaves ausentes valem None/False.
