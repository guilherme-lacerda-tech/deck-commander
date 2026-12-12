Implemente `plano(jogo, runtime, raiz_perfil)` em `dc/ps4/perfil_execucao.py`.
1. Valide `jogo['versao']` em `runtime['versoes_aceitas']`; se não estiver, lance `ValueError` contendo a versão recusada e a lista de aceitas.
2. Calcule `perfil` como `raiz_perfil + '/' + title_id + '/' + versao`.
3. Retorne dict com:
   - `argv`: `[runtime['executavel'], jogo['pasta'] + '/eboot.bin']`
   - `env`: dict contendo `MANGOHUD='1'`, `MANGOHUD_CONFIG` (string com `output_folder=<perfil>/bench` e `autostart_log=1`) e `HOME=<perfil>/home`.
   - `perfil`: string calculada.
   - `log`: string vazia ou caminho padrão (não especificado, usar string vazia).
   - `mangohud_csv_dir`: string `<perfil>/bench`.
4. Não execute processos nem leia arquivos.
