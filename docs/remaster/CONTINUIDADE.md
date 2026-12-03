# Continuidade — Piloto de Remaster GoW1

## Sessão 03/12/2026 — Fase 0

### Feito

- Criada a branch `remaster/piloto-gow1`, sem sobrescrever alterações locais
  anteriores.
- Pesquisadas ferramentas livres para texturas, áudio, modelos/materiais e
  renderização; resultado consolidado em `FERRAMENTAS.md`.
- Selecionados Real-ESRGAN, PCSX2 como oráculo de formato, UniverSR como teste
  de áudio e RenderDoc para mapa técnico futuro.
- Rejeitados pesos de textura sem proveniência/licença verificável.

### Provado

- Existe extrator comunitário de WAD para GoW1/2 e o port candidato documenta
  o uso de nomes de dump do PCSX2 para packs.
- A existência de ferramenta **não** prova extração/reinjeção desta cópia do
  jogo, nem melhora visual; essas provas são fases posteriores.

### Pendente

- Fixar commits/binários e hashes em ambiente isolado.
- Extrair um conjunto mínimo de texturas sem tocar no ISO.
- Validar dump equivalente no PCSX2 e produzir o primeiro manifesto.
- Medir antes/depois no Deck em mesma cena; manter a certificação de 60 FPS
  como bloqueio independente.

### Próximo passo concreto

Após conferir este inventário, iniciar a Fase 1 com cópia somente leitura do
ISO: localizar/extrair uma textura de cenário, uma de Kratos e uma de UI;
registrar hashes antes de qualquer inferência.
