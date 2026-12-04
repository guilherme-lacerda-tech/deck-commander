# Deck Commander — fila de execução local

## Consolidação vigente — 02/12/2026

`docs/governance/DIRETRIZES_PERMANENTES.md` e
`docs/execution/PLANO_MESTRE_2026-12-02.md` prevalecem sobre a missão histórica
abaixo. Ela é preservada como registro do que foi tentado, não como autorização
para declarar o runtime GoW experimental como entrega final.

### Próximos itens executáveis

- [x] Registrar diretrizes canônicas, estado de retomada segura e métricas de
  orquestração local.
- [ ] Estender a tarefa Native com critérios de aceite, orçamento e recurso
  preferido; manter dependências, checkpoint e evidências no mesmo objeto.
- [x] Validar em modo leitura o candidato `gow-native-pc` v0.6.1: o `.text` do
  ELF dublado é compatível. Build WSL sem disco foi bloqueado por Qt6 ausente;
  a validação Steam Deck/Distrobox permanece pendente e nunca implica
  "Remastered" nesta etapa.
- [ ] Criar POC de uma cena real com modernização integrada e comparações
  rastreáveis antes de qualquer nova implantação no Steam Deck.
- [ ] Medir no Deck físico o Commander Play e, após a POC, o runtime. Relatos
  anteriores de controles inoperantes e ~10 FPS tornam obrigatória a reteste.

## Histórico preservado

**Missão:** deixar SoH Commander e God of War nativo instalados no Steam Deck, com atalhos próprios e métricas automáticas. Trabalhe até concluir a fila executável ou encontrar um bloqueio real. Este arquivo é sua instrução principal; não recupere históricos de chats.

## 1. Modo de trabalho obrigatório

- Ambiente local: Windows, projeto `C:/dev/dc-consolida`. Use caminhos absolutos ou relativos à raiz confirmada. Não invente `/home/user/project`.
- Use Git Bash para scripts existentes que referenciam `/d/DeckCommander`; use WSL Ubuntu para builds/artefatos Linux (`/mnt/d` corresponde ao disco D: no WSL). No Git Bash, a função existente usa `MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- bash -lc ...` para evitar conversão automática de caminhos.
- Use ferramentas reais de terminal, leitura e edição. Não termine uma rodada apenas explicando o que faria. Execute a próxima tarefa sem pedir nova confirmação, salvo permissão de segurança ou impedimento real.
- O proprietário autorizou as operações necessárias no Deck para esta missão. Não desative verificações SSH, não use sudo, não amplie permissões e não procure segredos. Use a conexão informada na mensagem de lançamento e a chave `~/.ssh/deck_commander_ed25519` existente no ambiente correto. Nunca escreva endereço privado, credenciais ou conteúdo da chave em arquivos do repositório, relatórios ou commits.
- Não inicie outros agentes. Não abra interfaces de Claude/Codex. Não use APIs pagas. Não faça commits/pushes, exclusões, alterações arquiteturais ou mudanças em instalações oficiais.
- Não execute `noite.sh` integralmente, não reinstale o Commander, não repita builds existentes ou a suíte completa de testes. Leia apenas trechos úteis de scripts e documentos; limite saídas de ferramentas (ex.: últimas 30 linhas de logs). Não releia arquivos sem motivo.
- Verifique se a tarefa já está concluída antes de agir. Não duplique uma transferência ativa. Registre resultados verificáveis, não intenções. Atualize os checkboxes e o arquivo de handoff após cada etapa, e avance imediatamente para a próxima.
- Erro simples de caminho/comando: corrija com evidência do ambiente e tente novamente uma vez. Em bloqueio real, falha de integridade ou risco de sobrescrita/perda, pare a operação e registre a causa. Não force, não contorne permissões e não prossiga com etapas dependentes de uma falha. Não entre em ciclos de consultas sem progresso.
- Responda em português; mensagens curtas. Não pergunte se deve continuar entre tarefas. Preserve o contexto: use esta fila e o handoff como memória operacional.

## 2. Estado conhecido — não repetir

Relatado pelo Claude/Codex, ainda sujeito a confirmação pontual quando necessário:

- Commander `df5745f` implantado; 1.459 testes no PC, 1.458 no Deck; revisão 16/16 aprovada.
- Captura de microprogramas e build final do GoW (comunidade) concluídos no WSL.
- Leitor `resumir_metricas.py` criado pelo Codex; três testes sintéticos aprovados. Caminho exato deve ser localizado pontualmente.
- Transferência SoH iniciada anteriormente e alcançou pelo menos 77 MB; estado atual desconhecido.
- Qwen local já leu documentos e executou ferramentas, mas não comprovou conclusão das instalações. Não refaça essa investigação.
- FPS do GoW medido no notebook: média 17, mínimo 9,6; 60 FPS apenas nos três segundos finais, teste contaminado por outras cargas. Não é resultado do Deck. Dublagem não confirmada.

## 3. Fila ordenada — execute de cima para baixo

### [T01] Confirmar ambiente, conexão e estado atual

- [ ] Na raiz do projeto, faça `git status --short` e confirme os arquivos relevantes. Localize `resumir_metricas.py` e seus testes com busca por nome, sem escanear históricos.
- [ ] Teste SSH com `ssh -i "$HOME/.ssh/deck_commander_ed25519" -o BatchMode=yes -o ConnectTimeout=10 "$DECK" 'echo DECK_OK'` no ambiente que contém a chave, substituindo `$DECK` pela conexão autorizada recebida no prompt (ou definindo a variável no próprio shell). Se falhar, confira o ambiente/chave existente; não crie outra chave e não ignore verificação de host.
- [ ] Confira os diretórios `~/Applications/SoH-commander`, `~/Applications/GoW-commander`, `~/native-logs/soh` e `~/native-logs/gow` no Deck. Verifique processos/transferências relevantes no PC, WSL e Deck antes de iniciar cópias. Confirme se há espaço suficiente no destino.

**Aceite:** SSH responde e estado das instalações, transferências e leitor de métricas está registrado. Não é necessário inspecionar outros componentes.

### [T02] Finalizar SoH Commander

- [ ] Origem: `D:/DeckCommander/native/pacotes/soh-commander-9.3.1` (Git Bash: `/d/DeckCommander/native/pacotes/soh-commander-9.3.1`). Destino: `~/Applications/SoH-commander` no Deck. Referência: `tools/native/instalar_soh.sh`.
- [ ] Confirme `MANIFESTO.txt` na origem. Se destino existir, compare/verifique os arquivos pelo manifesto antes de transferir. Confirme que o jogo não está aberto. Se já estiver íntegro, pule a cópia. Se incompleto, reaproveite arquivos válidos; use rsync sem `--delete` se disponível nos dois lados e com a chave acessível, ou transfira apenas arquivos faltantes/inválidos do pacote identificado. Não sobrescreva conteúdo alheio ao pacote.
- [ ] Valide no Deck todos os hashes do manifesto, com falha explícita caso não existam entradas SHA256 ou algum arquivo não confira. O comando de referência (em Bash no Deck, após entrar no diretório) é `sha256sum -c --quiet <(grep -E '^[0-9a-f]{64} ' MANIFESTO.txt)`. **Atenção:** o script original não garante parada da sessão SSH se essa validação falhar antes dos comandos seguintes; trate o retorno explicitamente e só prossiga se a validação passar.
- [ ] Confirme a ROM oficial `~/Applications/SoH/oot.z64`; crie/verifique o link `oot.z64` dentro do diretório Commander sem substituir arquivo regular preexistente. Confirme `soh.sh` e permissões. O atalho previsto é `Zelda OoT — port nativo (build Commander)`, usando `dc.plugin_bridge.enqueue` como no instalador. Não duplique atalhos. Diferencie pedido enfileirado de atalho efetivamente disponível.

**Aceite:** pacote íntegro, ROM vinculada, lançador identificado e versão oficial preservada. Atalho validado ou pendência de processamento da fila explicitamente registrada. A configuração de métricas será feita em T05.

### [T03] Montar o pacote autônomo do God of War

- [ ] Leia somente os trechos necessários de `docs/native-engine/PILOTO_GOW.md` e `docs/native-engine/NOITE.md`. O script `tools/native/noite.sh` **não instala GoW no Deck**: seus passos 1–2 são captura/build já concluídos; 3–5 são outros ports; 6 instala SoH. Não execute o script inteiro.
- [ ] No WSL Ubuntu, confirme `~/native/gow-comunidade/PS2Recomp/build/ps2xRuntime/ps2EntryRunner` e o ELF/IOP_MOD preparado em `~/.cache/gow-one-recomp/SCUS-97399/` (selecione a revisão correta pelos arquivos e documentação; não escolha arbitrariamente um cache). Confirme que os artefatos correspondem ao build pronto.
- [ ] Monte em diretório separado de preparação, sem alterar o build original, o runner, ELF, IOP_MOD, bibliotecas não-sistema necessárias e lançador. Use `ldd`, `readelf` e ferramentas existentes para verificar dependências/RPATH. Configure `$ORIGIN/lib` na cópia empacotada conforme necessário, preservando dependências de sistema compatíveis com SteamOS; não copie indiscriminadamente bibliotecas de sistema nem invente flags do runner.
- [ ] O lançador deve usar a ISO existente no Deck: `/run/media/deck/LX512/Emulation/roms/ps2/God of War 1 (Dublado).iso`. Use `GOW_ACEITAR_REVISAO=1` no ponto indicado pela documentação para o disco dublado. Respeite aspas em caminhos com espaços. Não transfira outra ISO.
- [ ] Gere manifesto SHA256 dos arquivos do pacote (exclua o próprio manifesto, temporários e logs), registre o caminho de preparação e o hash do manifesto. Valide o pacote localmente. Não recompile; se algum artefato necessário estiver ausente, registre o bloqueio.

**Aceite:** pacote separado, completo e validado, com comando de lançamento fundamentado na documentação e build original intacto.

### [T04] Transferir GoW e registrar atalho Steam

- [ ] Destino `~/Applications/GoW-commander`. Verifique primeiro conteúdo existente, espaço e transferências ativas. Reaproveite arquivos íntegros e não substitua instalação não identificada.
- [ ] Transfira o pacote por SSH com verificação de retorno. Confira manifesto no Deck, dependências resolvidas e ISO acessível. Só prossiga se a integridade passar.
- [ ] Crie o atalho `God of War — port nativo (experimental)` pelo mecanismo existente `dc.plugin_bridge.enqueue`, seguindo `tools/native/instalar_soh.sh` e usando o lançador real do pacote. Não substitua outros atalhos e não duplique pedido existente.

**Aceite:** arquivos no Deck conferidos, lançador e dependências verificados, atalho próprio disponível ou estado real de enfileiramento registrado.

### [T05] Finalizar métricas automáticas de ambos os jogos

- [ ] Reaproveite `resumir_metricas.py` existente. Confira interface de entrada/saída e testes já criados. Não reimplemente sem necessidade.
- [ ] Configure os lançadores Commander, não os oficiais, com MangoHud (`MANGOHUD=1` quando aplicável), `MANGOHUD_CONFIG` ou configuração compatível com a versão instalada, `output_folder`, início automático (`autostart_log=1`) e duração suficiente para toda a sessão. Confirme o significado de `log_duration` na versão instalada; não presuma que um valor arbitrário signifique duração ilimitada.
- [ ] Logs persistentes e distintos por sessão em `~/native-logs/soh/` e `~/native-logs/gow/`. Registre FPS, frametime, CPU/GPU, temperaturas e consumo quando suportados. Preserve logs anteriores. Para GoW use `GOW_FPS=1` e capture stdout/stderr do runner; faça o equivalente para SoH quando suportado.
- [ ] Ao fechar o jogo, acione o leitor para gerar resumo da sessão correta: FPS médio, 1% low, 0,1% low, p99 do frametime, tempo abaixo de 50 FPS, duração e número de amostras. Garanta que o logger teve oportunidade de gravar/fechar o CSV antes de ler. Preserve código de saída do jogo. Sinalize ausência de CSV e dados incompletos explicitamente.
- [ ] Não apresente amostras periódicas como dados por quadro. Caso a granularidade não permita uma métrica correta, marque-a como indisponível ou estimada conforme o caso. Não invente resultados.
- [ ] Valide sintaxe dos lançadores (`bash -n` quando aplicável), permissões, caminhos, configuração e execução do resumo com CSV sintético. Reaproveite os três testes existentes; execute somente testes pontuais desta alteração. Se alterar arquivos cobertos por manifesto, atualize a cópia preparada e verifique hashes novamente no destino; registre a revisão.

**Aceite:** dois lançadores configurados e verificados; geração automática de resumo demonstrada com dados sintéticos. Coleta real durante gameplay ainda precisa ser comprovada no Deck.

### [T06] Validação final e entrega

- [ ] Confirme os dois diretórios, manifestos/hashes finais, lançadores, ROM/ISO, dependências, atalhos e mecanismo de logs. Confira que as instalações oficiais continuam preservadas. Não inicie gameplay interativo sozinho nem altere saves.
- [ ] Atualize `C:/dev/dc-consolida/HANDOFF_IA_LOCAL.md` e marque os itens desta fila concluídos apenas com evidência. Se houver bloqueio, registre a próxima ação concreta e quais etapas não foram executadas. Não declare sucesso de instalação com base apenas em cópia ou enfileiramento de atalho.
- [ ] Termine com no máximo seis linhas em português: estado de SoH; estado de GoW; atalhos; logs/métricas; pendência real; o que o proprietário deve abrir.

**Aceite:** dono recebe instrução clara para jogar e coletar dados, ou descrição verificável do impedimento. Não solicite nova missão ao terminar.

## 4. Handoff incremental — obrigatório

Crie/atualize `HANDOFF_IA_LOCAL.md` na raiz depois de cada tarefa, com:

- ID e estado (concluída, parcial, bloqueada ou não iniciada), evidência e data/hora.
- Arquivos criados/alterados, caminhos dos pacotes, hashes dos manifestos e validações realizadas.
- Localização dos logs e próximos passos. Registre erros de modo resumido, sem expor endereço privado ou credenciais.
- Distinga os resultados relatados pelas IAs anteriores dos verificados nesta execução.

Caso a sessão termine inesperadamente, a próxima IA deve retomar do primeiro item não concluído, após conferir seu estado real. Não dependa da conversa para recuperar progresso.

## 5. Fila posterior — não executar nesta missão

**Depende do proprietário:** abrir SoH Commander e oficial, comparar mesma cena (Kokiri Forest, 2 min), verificar controle, som e salvar/carregar; abrir GoW, jogar cerca de 5 min com combate, verificar dublagem e save no memory card com cuidado. Objetivo de desempenho: 50–60 FPS no Deck, não no notebook. Coletar arquivos reais para análise posterior.

**Reservado ao Claude/Codex (ou nova autorização específica):** recuperar save DMC3 e somente depois avaliar remoção do PCSX2 temporário; implementar preservação de versões de emuladores e aviso de incompatibilidade de save states; concluir ports automáticos GoW/DMC1/DMC3 SE e demais trabalhos da fila original. Não iniciar essas tarefas automaticamente.
