# Retomada Claude — 11/12/2026

## 1. Estado real encontrado (15h14)

- Worker (`dc.native.worker_ia --loop`) e gateway 8091 vivos; Ollama `qwen3-coder:30b` e Garlic `ps4-27b`/`ps4-9b` respondendo.
- **Fila vazia e workers parados desde 11h30** (≈3h45). Mesma causa do incidente de 10/12: o backlog
  (`specs/backlog_operacao_local.json`) tinha 10 tarefas escritas à mão e `deadline_epoch` = 11/12 15h00;
  `backlog_ppu_local`/`backlog_ps4_local` só geravam 4 tarefas fixas. As duas últimas (INTEG-PS4-RELOC,
  INTEG-PS3-PPU-BRANCH) esgotaram r4 e foram para `revisao_oraculo.json`. Nada mais podia ser criado.
- Monitor 60 min de 10h07 (`validacao-60m-1796994463.json`): concluído, `aprovacao_autonomia = NAO_COMPROVADA`
  fixo no código; houve inferências e 2 publicações (INTEG-PS4-ELF-MEM, INTEG-PS3-PPU-MEM-r3).
- O que as IAs locais produziam: módulos Python pequenos (ADDI/ORI/XORI em Python, validadores de segmento ELF)
  contra testes escritos pelo Codex. Corretos como peças, **mas não levam a nenhum jogo executando**:
  reimplementam em Python o que shadPS4/RPCS3 já têm maduro em C++.

## 2. O que mudou nesta sessão (dc-retomada, branch retomada/executor-local)

| Commit | O quê |
|---|---|
| 58c23ac | `dc/native/planejador_aberto.py` + `specs/objetivos_produto.json`: objetivos persistentes → modelo local planeja (spec + teste) → validação AST + teste vermelho no sandbox → fila. Ligado ao loop do worker. |
| 7be65ec / 7f207fa | **Âncoras**: asserções verdadeiras por critério, validadas contra implementações de referência (24/24), anexadas a todo teste gerado. Motivo: o 1º teste gerado pelo qwen3-coder:30b classificava SELF (cifrado) como "decifrado". |
| d54f666 | Tarefa cancelada não prende critério; `tools/validar_autonomia_prolongada.py` mede cenários (fila amostrada por minuto, ociosidade real por slot). |

Regras do planejador: planejador ≠ implementador (slots diferentes); 1 critério por objetivo por vez, em ordem;
pesos PS4 60 / PS3 25 / PS2 10 / outros 5 por déficit; critério esgotado (r4) é replanejado 1x com o erro, depois
`bloqueado` com motivo e a plataforma segue em outro objetivo; fila sem objetivo viável registra
`sem_trabalho_viavel` uma vez (impedimento explícito). Pausar: criar `<base>/planejamento/PAUSAR`.
Novas frentes: editar `specs/objetivos_produto.json` (com âncoras verificadas) — não precisa de Claude.

Testes: `tests/test_planejador_aberto.py` (8) + worker/planejador_local/recuperação = 25 aprovados.
Validação prolongada: tarefa agendada única `DeckCommander-Validacao-Autonomia-20261211` (150 min) →
`C:\dev\dc-consolida\work\retomada-local\validacao-autonomia-<epoch>.json`.

## 3. Estratégia de ports (revisão)

### PS4 (60%) — caminho mais curto até jogo rodando
- A arquitetura pedida (execução direta x86-64 + reimplementação dos serviços + GNM→Vulkan) **já existe** no
  shadPS4 (GPL-2.0). E existe o **bbport**: port nativo de Bloodborne para Linux derivado do shadPS4 —
  experimental, jogável (som, controle, save), exige dump decifrado **v1.09**; teste no Deck (out/2026) relatou
  artefatos gráficos e pouco ganho sobre o emulador.
- Decisão: o **Commander Port PS4 usa bbport/shadPS4 como núcleo** (compilado por nós a partir do código-fonte,
  perfil isolado, patches próprios), e o trabalho do Commander é o que falta para virar produto: validação do dump,
  perfil/isolamento/saves, log → próximo bloqueio, MangoHud, coleção no Gaming Mode, correções de artefato no Deck
  e, depois, Remaster. Isso não é "shadPS4 renomeado": é o runtime aberto + a camada e as correções do Commander.
- A trilha Python de ELF/relocação/memória PS4 fica congelada (preservada, sem novos incrementos): duplica C++ maduro.
- **Bloqueio real (só o dono resolve):** dump decifrado do próprio console do Bloodborne v1.09 (GoldHEN → dumper),
  pasta com `eboot.bin` ELF + `sce_sys/param.sfo`. Os PKGs em `D:\` vêm de pacotes de terceiros; o Commander não
  vai extraí-los nem decifrá-los.
- Licença: verificar a do bbport antes de distribuir qualquer build (derivado de GPL-2.0).

### PS3 (25%)
- ps3recomp (github.com/sp00nznet/ps3recomp): recompilação estática PPU/SPU → C++ com HLE próprio; já há ports
  de jogos pequenos. Licença/maturidade a verificar. God of War III é pesado em SPU — caminho longo.
- Parar a implementação de instruções PowerPC uma a uma em Python. Nova frente local: `dc/ps3/cobertura_hle.py`
  (o quanto das importações do EBOOT o runtime HLE já cobre) para escolher o jogo PS3 de menor caminho.

### PS2 (10%)
- Motor próprio `ps2run` + GS do PCSX2 (GoW1 2x a 60 no Deck, histórico 06/12). Régua do dono = igualar o PCSX2:
  objetivo `dc/ps2/regua_emulador.py` automatiza o veredito.

## 4. Pendências honestas
- Nenhum jogo PS3/PS4 executou; nada aqui é gameplay nem FPS.
- Sandbox: limites por processo (prlimit), sem limite agregado (cgroup). Caminho C/C++ (compilar runtime no sandbox)
  ainda não existe — necessário antes de delegar patches C++ do bbport às IAs locais.
- Refações r3 usam o Garlic: se o Garlic também foi o planejador, a independência daquela rodada cai (registrado).
- Silksong/identidade multiplataforma (d006745, a7d4a13), matriz de 529 requisitos, saves 35/7, Commander Play:
  não auditados nesta sessão.
