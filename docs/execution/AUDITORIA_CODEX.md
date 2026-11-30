# Auditoria geral — Codex

Data: 30/11/2026. Escopo: repositório inteiro (`dc/`, `tools/`, `tests/`, `mobile/`, Commander Play e documentos de operação). A auditoria não acessou Deck, RG505 ou POCO, não implantou nada e não executou jogos.

## Resultado executivo

Três achados altos corrigíveis foram resolvidos nesta branch com regressões. Um quarto achado alto é bloqueio de ambiente: o app Android não pode ser compilado nesta máquina sem Android SDK configurado. A suíte Python completa passou (`1459 passed, 4 skipped`); o lint global ainda não está pronto para ser critério de release.

## Achados altos

| ID | Achado | Arquivo:linha | Como reproduzir | Correção sugerida / situação |
|---|---|---|---|---|
| A-01 | Um `Content-Length` negativo era convertido por `int()` e passado a `rfile.read(-1)`, que pode ler até EOF antes de autenticação. Um cliente da Tailnet poderia prender uma thread com corpo incompleto. | `dc/api.py:339`, `dc/api.py:400` | Enviar `POST` com `Content-Length: -1` ou valor não numérico para qualquer rota. | **Corrigido**: parser aceita somente inteiro decimal não negativo e responde 400. Regressão: `tests/test_api.py:121`. |
| A-02 | Ao não conseguir abrir uma das interfaces, `servir()` ignorava `OSError` e ficava em laço infinito. O serviço podia aparentar ativo mesmo sem endpoint local/Tailscale; isso também explica 401s quando um teste conectava a processo antigo na porta ocupada. | `dc/api.py:349`, `dc/api.py:497` | Ocupar a porta configurada antes de iniciar a API; o processo anterior seguia vivo sem servidor novo. | **Corrigido**: abertura é atômica; fecha os endpoints parciais e falha visivelmente. Regressão: `tests/test_api.py:129`. |
| A-03 | Script operacional continha um destino privado de Deck no Git e o usava sem escolha explícita no ambiente. Além de expor dado de rede, um acionamento acidental tentaria agir no aparelho. | `tools/native/noite.sh:6` | Inspecionar o script ou executá-lo sem variável de destino. | **Corrigido**: exige `DECK=deck@<endereco-do-deck>`, não contém IP e cita argumentos com aspas. Regressão: `tests/test_travas.py:115`. |
| A-04 | O Android não compila/linta nesta estação: não há `ANDROID_HOME` nem `mobile/local.properties` com `sdk.dir`. É bloqueio de release móvel, não defeito que possa ser corrigido sem instalar/configurar o SDK do dono. | `mobile/gradlew.bat:1` | Em `mobile/`, executar `gradlew.bat lint assembleDebug`. Falha: “SDK location not found”. | **Bloqueado externamente**: configurar Android SDK por `ANDROID_HOME` ou `mobile/local.properties` local (não versionar caminho pessoal), depois repetir lint e assemble. |

## Achados médios

| ID | Achado | Arquivo:linha | Como reproduzir | Correção sugerida |
|---|---|---|---|---|
| M-01 | O lint global retorna 473 diagnósticos. Há padrões de manutenção e robustez (defaults mutáveis, `except: pass`, `subprocess.run` sem `check=False` explícito e imports/noqa obsoletos). | `dc/adapters/__init__.py:41`, `dc/bot.py:294`, `tools/sbom.py:57` e demais saída de `ruff check dc tools tests` | Rodar `ruff check dc tools tests`. | Planejar limpeza por módulos e fixar configuração/versão Ruff; não aplicar autofix global perto da versão inicial. |
| M-02 | Pareamento de seis dígitos não possui limitação por origem/tentativa no servidor. A exposição é só Tailnet, mas um membro comprometido pode tentar códigos repetidamente durante os 10 min de validade. | `dc/api.py:143`, `dc/api.py:45` | Repetir `POST /v1/parear` com códigos inválidos de um cliente Tailnet. | Adicionar janela de tentativas por IP, atraso progressivo e evidência no log sem registrar código/token. |
| M-03 | O servidor HTTP cria uma thread por conexão e não define prazo de leitura do cliente. Corpo declarado e enviado lentamente pode manter threads por tempo indefinido. | `dc/api.py:385-408` | Abrir muitas conexões POST com `Content-Length` válido e não enviar o corpo completo. | Definir timeout de socket no handler e responder 408; limitar conexões/threads se o uso em Tailnet crescer. |
| M-04 | O teste de download usa porta fixa `18767` e inicia `api.servir()` em thread daemon sem desligamento. Em execução abortada anterior, ele conectou em processo antigo e devolveu 401; em processo limpo, o teste passa. | `tests/test_api.py:147` | Deixar outro servidor em `127.0.0.1:18767` com tokens diferentes e rodar `tests/test_api.py::test_baixar_arquivo_com_retomada`. | Usar porta livre por teste e uma fábrica de servidor com `shutdown()` no fixture. Não é falha atual: isolado passou em 0,29 s. |
| M-05 | O app permite endpoint em `127.0.0.1` e qualquer domínio `*.ts.net`, não apenas o host pareado. Um usuário induzido a alterar o endereço pode enviar seu token a outro serviço aceito pela regra. | `mobile/app/src/main/java/br/deckcommander/mobile/Api.kt:35` | Salvar URL de loopback ou subdomínio `.ts.net` diverso e disparar uma requisição autenticada. | Guardar fingerprint/host obtido no pareamento e pedir confirmação explícita ao trocar de host; considerar retirar loopback do build de produção. |
| M-06 | Pendências do dono dizem que saves de cartucho ainda faltam, enquanto a fila registra o item como concluído. Isso confunde o roteiro de teste inicial. | `docs/PENDENCIAS_DO_DONO.md:39` | Comparar com `docs/execution/FILA_CODEX.md` (seção de saves de cartucho). | Atualizar a pendência para “testar com o dono” ou removê-la quando a evidência física for aceita. |

## Achados baixos e observações

| ID | Achado | Arquivo:linha | Como reproduzir | Correção sugerida |
|---|---|---|---|---|
| B-01 | A matriz do Play ainda marca trailers como pendentes, mas o frontend já consulta a rota e mostra botão quando há URL. O estado deve diferenciar “infraestrutura entregue” de “fonte oficial incompleta”. | `docs/execution/COMMANDER_PLAY.md:60`; `dc/play/play.js:449` | Abrir página com trailer retornado pela API. | Atualizar a matriz para PARCIAL e explicitar a fonte que ainda falta validar. |
| B-02 | O batimento periódico engole toda exceção sem log. Falhas persistentes deixam o Deck aparentemente desatualizado sem diagnóstico. | `dc/api.py:491-496` | Forçar erro de escrita no estado durante `U.gravar_batimento`. | Registrar tipo da exceção com rate limit; manter a próxima tentativa. |
| B-03 | O Play não apresentou erro sintático nesta auditoria; a navegação física por controle continua dependente de validação manual já indicada nos requisitos. | `dc/play/play.js:606-641`; `docs/execution/MASTER_REQUIREMENTS.md:551` | `node --check dc/play/play.js` passa; teste no controle físico exige o dono/Deck. | Manter como aceite externo, sem alterar comportamento. |
| B-04 | A configuração Gradle usa opções Kotlin já depreciadas; não bloqueou a configuração, mas será removida por versão futura do AGP. | `mobile/gradle.properties:1-2` | Rodar Gradle: aparecem avisos de `android.builtInKotlin=false` e `android.newDsl=false`. | Após restaurar o SDK, migrar para Kotlin embutido conforme a orientação do AGP e repetir lint/assemble. |

## Checks executados

- `tests/test_api.py::test_baixar_arquivo_com_retomada`: passou isolado (`1 passed`). O 401 relatado não foi reproduzido em processo limpo; foi associado à porta fixa/processo de teste residual e está descrito em M-04.
- `tests/test_api.py` e `tests/test_travas.py`: passaram após as correções altas.
- `node --check dc/play/play.js`: passou.
- Busca por IP privado específico removido do código: não encontrou destino privado após A-03. Exemplos de rede e intervalos Tailscale permanecem como documentação/configuração, não credenciais.
- `ruff check dc tools tests`: falha com 473 diagnósticos, registrado em M-01.
- `mobile/gradlew.bat lint assembleDebug`: bloqueado por ausência de Android SDK, registrado em A-04.

## Testes dependentes da máquina/ambiente

- Android: Gradle depende de SDK configurado localmente (A-04).
- `tests/test_travas.py`: executa checks opcionais de Node e PowerShell quando instalados.
- `tests/test_api.py`: abre loopback local; o download por Range depende de socket/porta livre (M-04).
- Testes de hardware, rede, tempo, aparelho e serviços externos permanecem marcados como pendentes/bloqueados nos documentos de requisitos; a suíte Python usa doubles para não tocar aparelhos durante esta auditoria.

## Limite da auditoria

Esta revisão é estática/dinâmica local de código e testes. Ela não substitui o aceite físico de controle, streaming, Android pareado, saves reais ou instalação no Deck. Nenhum desses testes foi acionado nesta auditoria.
