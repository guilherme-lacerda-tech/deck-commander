Função `avaliar_candidato_port(arquivos: list[str], integro: bool) -> dict`:
- Recebe lista de nomes de arquivos e indica se é integro.
- Retorna dicionário com: console (ps3/ps4), formato (ps3_pasta, ps4_pkg), estado ('aguardando_analise_port' ou 'integridade_falhou').
- Arquivo PS3: 'PS3_GAME/USRDIR/EBOOT.BIN' → ps3, ps3_pasta, aguardando_analise_port.
- Arquivo PS4: 'cusa00001.pkg' → ps4, ps4_pkg, integridade_falhou se não integro.
- Critério: identifica PKG e sinaliza 'integridade_falhou' quando falhar.
