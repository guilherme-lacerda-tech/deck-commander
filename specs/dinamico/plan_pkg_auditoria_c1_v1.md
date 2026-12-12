Módulo dc.pkg_auditoria para classificação e resumo de auditoria de acervo PS3/PS4.

Funções:
- veredito(item: dict) -> dict: Determina a decisão sobre um item (reaproveitavel, recuperacao, novo_dump, motivo). Trata chaves ausentes como None/False. Avalia regras em ordem estrita (completo -> integro -> formato -> adaptador -> protegido/executavel ausente/cifrado por plataforma -> executavel indeterminado -> pronto).
- resumo(linhas: list[dict]) -> dict: Processa lista de saídas de veredito() acumulando métricas ('total', 'reaproveitaveis', 'novo_dump', 'por_motivo').
