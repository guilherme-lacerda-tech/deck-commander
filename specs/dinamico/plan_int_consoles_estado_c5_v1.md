Atualizar dc/bot_consoles.py para integrar dc/consoles_estado.py:
1. Em responder(console, args, estado):
   - Permitir nível 'alta' em '/ps4 qualidade <nivel>' (níveis válidos: 'alta', 'medio', 'baixo', 'minimo').
   - Retornar acao {"tipo": "qualidade", "console": "ps4", "nivel": nivel} quando o nível for válido.
2. Em responder_comando_console(console, args, estado=None, roms_root=None, exp=None):
   - Obter o estado via consoles_estado.estado(...) se estado não for fornecido.
   - Executar responder(console, args, estado).
   - Se exp for fornecido e a resposta contiver 'acao' não nula, invocar consoles_estado.aplicar(resposta['acao'], Path(exp)).
   - Retornar o dicionário de resposta.
