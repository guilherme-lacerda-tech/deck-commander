Função plano(jogo: dict, runtime: dict, raiz_perfil: str) -> dict.
jogo: title_id (regex ^[A-Z]{4}[0-9]{5}$), versao (str), pasta (POSIX str).
runtime: executavel (POSIX str), versoes_aceitas (lista de str), nome (str).
Retorna argv, env, perfil, log, mangohud_csv_dir.
Validações: versão deve estar em versoes_aceitas; title_id válido; pasta não contém '..'.
Perfil: raiz_perfil/title_id/versao.
argv: [executavel, pasta/eboot.bin].
env: MANGOHUD=1, MANGOHUD_CONFIG=output_folder=<perfil>/bench autostart_log=1, HOME=<perfil>/home.
log: <perfil>/runtime.log.
mangohud_csv_dir: <perfil>/bench.
