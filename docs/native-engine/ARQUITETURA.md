# Arquitetura — Commander Native Engine

Data de corte: 30/11/2026. Esta é infraestrutura de orquestração e auditoria; não é um emulador, não executa binários e não contém jogos, ROMs, BIOS, chaves ou código de terceiros.

## Limites e contratos

O pacote novo `dc/native/` persiste apenas em `Paths.state/native/`, por meio de `dc/arquivo_json.py` (temporário seguido de `os.replace`). Ele só lê `Paths`; nesta fase não chama Commander Play, Telegram, Steam, rede, hardware, ADB nem WSL. Isso torna testes isolados e impede que uma experiência mexa na biblioteca ou nos saves do dono.

Cada projeto é identificado por `id`, edição publicada, revisão de origem, método e origem. `Original`, `Native`, `Enhanced`, `Remastered` e `Ultimate` são registros distintos; toda variante acima de Native aponta para uma baseline Native separada e não pode ser certificada antes dela. Cada tarefa é identificada por jogo/revisão/etapa, pode depender de outras tarefas no mesmo grafo e possui prioridade, tentativas limitadas, checkpoint, lease e heartbeat. A lease expirada retorna a tarefa a `PENDENTE`; erro esgota o limite e termina em `FALHOU`, sem repetição infinita. Pausar, retomar e cancelar são explícitos.

Transformações de Remaster usam `dc.native.cache`: a chave é SHA-256 do conteúdo de entrada, ferramenta, versão e perfil. O cache só persiste resultados já produzidos e não executa ferramentas; alterações em qualquer um dos quatro campos causam cache miss.

```text
Pedido -> Native Analyzer -> Reverse/Recompiler -> Builder -> Validator -> Quality Gate
                  |                |                  |             |            |
               Knowledge         Runtime/SDK       artefatos     evidências   Publisher (futuro)
```

Os módulos da diretriz §5 entram assim: Analyzer/Reverse/Recompiler serão adaptadores por plataforma; Runtime/SDK, Graphics, Optimizer, Enhance e Downscale serão contratos com testes diferenciais; Builder registra manifesto/SBOM/hash; Validator emite evidências; Knowledge indexa receitas e limitações; Quality Gate só aceita evidência completa. Publisher continuará separado até a revisão do Claude.

## Evidências e gate

`dc.native.evidencias` grava em `<state>/native/<projeto>/evidencias/registro.json`: tipo, comando que foi executado externamente, saída, SHA-256, data e metadados. Registrar não executa o comando. O gate só deixa `EM_VALIDACAO -> CERTIFICADO` com: build reproduzível, execução nativa, campanha, desempenho físico no Deck, saves/recuperação, controles, áudio, integridade gráfica, sessão prolongada, ausência de defeito crítico, segurança e instalação/rollback. Portanto, nenhum estado ou média de FPS é tratado como certificação.

## Comparação automática × comunidade

A comparação exige a mesma cena e registra, para os dois lados: FPS médio, 1% e 0,1% lows, p99 de frametime, stutters, áudio, saves, controles e preservação da tradução/dublagem do disco autorizado. É uma comparação de medição, não uma alegação de equivalência; a medição oficial continua sendo no Steam Deck com cena e procedimento reproduzíveis.

## Riscos vigentes

- A tarefa pode ser tecnicamente inviável: use `BLOQUEADO` com evidência, nunca um port fictício.
- Código GPL exige análise antes de qualquer incorporação/distribuição; o módulo não incorpora código das ferramentas.
- Shipwright está disponível publicamente, porém o repositório principal não traz licença geral permissiva para o código; não reutilizar ou redistribuir seu código até confirmação jurídica específica.
- A RTX é compartilhada com jogos/streaming. O planejador pesado futuro será opt-in e só trabalhará após aferir ocioso/energia/GPU; ele não é ativado por esta entrega.

## Inventário reutilizável

Conforme [INVENTARIO.md](INVENTARIO.md): build no WSL Linux x86-64 para Deck Zen 2/RDNA 2, sem AVX-512; resultados de performance só no Deck. Recursos existentes aproveitáveis futuramente, sempre por adaptadores: `dc/arquivo_json.py`, `dc/paths.py`, `dc/quality.py`, backups/quarentena, isolamento de testes, `ports_nativos.py`, `ports_radar.py` e a infraestrutura de filas já existente. Nenhum foi alterado aqui.
# Diretriz de consolidação (02/12/2026)

Esta arquitetura é regida por `../governance/DIRETRIZES_PERMANENTES.md` e pelo
plano mestre. A fila persistente existente é o ponto único de orquestração:
novas etapas de Native/Enhanced/Remastered devem declarar dependências,
critérios de aceite, orçamento, recursos, checkpoints e evidências, sem criar
um segundo controlador. Métricas distinguem trabalho local de escalonamento ao
Codex e registram motivo, duração, modelo/executor, testes e sucesso.
