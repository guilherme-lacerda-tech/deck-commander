Função responder(console: str, args: list[str], estado: dict) -> dict:
1. Valida console: se console.lower() não for 'ps4' nem 'ps3', levanta ValueError.
2. Retorna dict {'texto': str, 'acao': dict | None}. Subcomando é args[0].lower() se houver args.
3. Se console 'ps4':
   - Sem args ou 'status': texto contém 'PS4' e estado do build ('pronto'->'port compilado', 'compilando'->'compilando', 'falhou'->'falhou', ausente/None->'não iniciado'); se houver 'ps4_erro' em estado, inclui-o; se houver 'ps4_nivel', inclui-o. acao = None.
   - 'qualidade <nivel>': se nivel em ('medio', 'baixo', 'minimo'), acao = {'tipo': 'qualidade', 'console': 'ps4', 'nivel': nivel} e texto contém nivel. Nível inválido ou ausente: acao = None e texto contém 'Uso'.
   - 'jogos': uma linha por item de estado.get('jogos_ps4', []) em '<titulo> (<id>)'; se lista vazia/ausente, texto contém 'nenhum'. acao = None.
   - Outro subcomando: acao = None e texto contém 'Uso'.
4. Se console 'ps3':
   - Sem args ou 'status': texto contém 'PS3' e f"{round(cobertura*100)}%" se ps3_cobertura for float/int; senão 'sem medição'. acao = None.
   - Outro subcomando: acao = None e texto contém 'Uso'.
