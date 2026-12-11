Implemente `plano(jogo, runtime, raiz_perfil)` em `dc/ps4/perfil_execucao.py`.
1. Valide `jogo['versao']` em `runtime['versoes_aceitas']`; se não, lance `ValueError` com a versão recusada e a lista de aceitas.
2. Calcule `perfil = f"{raiz_perfil}/{title_id}/{versao}"`.
3. Retorne dict com:
   - `argv`: `[runtime['executavel'], f"{jogo['pasta']}/eboot.bin"]`
   - `env`: `{'MANGOHUD': '1', 'MANGOHUD_CONFIG': f"output_folder={perfil}/bench autostart_log=1", 'HOME': f"{perfil}/home"}`
   - `perfil`: string calculada
   - `log`: `f"{perfil}/runtime.log"`
   - `mangohud_csv_dir`: `f"{perfil}/bench"`
4. Garanta isolamento: versões diferentes do mesmo `title_id` geram perfis distintos.
