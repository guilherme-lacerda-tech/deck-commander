Função responder(console: str, args: list[str], estado: dict) -> dict {'texto': str, 'acao': dict | None} em dc/bot_consoles.py.
Exceções: se console não for 'ps4' nem 'ps3', lança ValueError.
Subcomando: args[0].lower() se args preenchido; caso contrário 'status'.
PS4 'status' (ou sem args): acao=None. texto contém 'PS4' e estado do build:
- 'pronto' -> 'port compilado'; 'compilando' -> 'compilando'; 'falhou' -> 'falhou' (incluindo estado['ps4_erro'] na mesma resposta se houver); ausente/None -> 'não iniciado'.
- se estado.get('ps4_nivel') existir, texto contém esse nível.
PS4 'qualidade <nivel>': nivel em ('medio', 'baixo', 'minimo') gera acao={'tipo': 'qualidade', 'console': 'ps4', 'nivel': nivel} e texto com o nível; caso contrário acao=None e texto com 'Uso'.
PS4 'jogos': exibe itens de estado.get('jogos_ps4', []) em linhas "<titulo> (<id>)"; se vazia/ausente, texto contém 'nenhum'.
PS3 'status' (ou sem args): acao=None. texto contém 'PS3' e f"{round(cobertura*100)}%" se estado.get('ps3_cobertura') for número; senão 'sem medição'.
Subcomando desconhecido em qualquer console: acao=None e texto contém 'Uso'.
