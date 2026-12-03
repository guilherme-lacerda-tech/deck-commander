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
- Copiada a ISO autorizada para staging local sem modificar a origem; SHA-256
  no Deck e no staging: `1cdd895f0a21a2dc88da1f7b9fa735bee80e01242eeb92c3b7c0c066f58ddcfa`.
- Implementado e testado manifesto de staging e executor de upscale com hash de
  entrada/saída, parâmetro, log, tile, GPU e rejeição de UI/normal/caminho externo.
- Extraídas em modo somente leitura três amostras reais: madeira do navio
  `ATHN01A`, Kratos de `R_HERO0` e UI de `R_SHELL`. A UI está bloqueada para
  modificação automática.
- Executado Real-ESRGAN NCNN/Vulkan 4× na madeira do navio, com GPU `1` (RTX
  3050) explícita, tile 256 e output 512×256. Isto é evidência de ativo, não
  de gameplay nem de qualidade de remaster.
- Confirmado que o PCSX2 Flatpak existe no Deck. Foram criados perfis e staging
  descartáveis; a ISO foi exposta por hard link dentro de `~/Emulation`, com
  mesmo inode da fonte. A configuração original permaneceu com SHA-256 igual.

### Provado

- Existe extrator comunitário de WAD para GoW1/2 e o port candidato documenta
  o uso de nomes de dump do PCSX2 para packs.
- A existência de ferramenta **não** prova extração/reinjeção desta cópia do
  jogo, nem melhora visual; essas provas são fases posteriores.
- A API de leitura do extrator reconstruiu PNG de textura da combinação
  GFX+paleta. Uma requisição exploratória com ID de nó inválido gerou exceção
  recuperada pelo próprio servidor; não houve escrita na ISO nem nos WADs.

### Pendente

- Produzir dump equivalente no PCSX2 e mapear os hashes PCSX2 das amostras.
- A captura por SSH está bloqueada: o Flatpak encerra sem dump mesmo com
  `gamescope-0`, D-Bus, ISO e perfil visíveis. A próxima execução deve ser
  lançada pela própria sessão Steam/Game Mode usando entrada temporária.
- Montar pack opcional por hash sem alterar ISO/runtime e validar seu carregamento.
- Medir antes/depois no Deck em mesma cena; manter a certificação de 60 FPS
  como bloqueio independente.

### Próximo passo concreto

Abrir PCSX2 dentro da sessão gráfica do Deck com perfil isolado, habilitar dump
para a cena inicial do navio e cruzar os hashes gerados com as três amostras
de staging antes de criar qualquer pack.
