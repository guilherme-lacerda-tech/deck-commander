Função pública `responder_comando_console(console, args, estado=None)` em `dc/consoles_estado.py`.
Se `estado` for None, coleta estado atual do Commander Port via função existente `estado()`.
Se `estado` for fornecido, usa-o diretamente.
Delega para `dc.bot_consoles.responder(console, args, estado)` e retorna `{'texto','acao'}`.
Propaga `ValueError` para console inválido.
Teste: `/ps4 status` com estado fornecido deve retornar texto formatado do bot_consoles.
