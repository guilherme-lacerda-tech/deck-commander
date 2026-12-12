Função plano(jogo: dict, runtime: dict, raiz_perfil: str) -> dict. 
jogo: title_id, versao, pasta. runtime: executavel, versoes_aceitas, nome.
Retorna argv, env, perfil, log, mangohud_csv_dir.
argv = [executavel, pasta/eboot.bin]. 
env: MANGOHUD=1, MANGOHUD_CONFIG com output_folder e autostart_log=1, HOME=<perfil>/home.
perfil = raiz_perfil/title_id/versao. log = perfil/runtime.log. mangohud_csv_dir = perfil/bench.
Versão inválida levanta ValueError com mensagem contendo versão e aceitas.
