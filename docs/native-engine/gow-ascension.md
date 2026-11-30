# Fase D — God of War: Ascension, God of War III e Devil May Cry 4 (PS3)

Pesquisa em 30/11/2026. Este documento não autoriza download, dump, execução ou distribuição de jogo, firmware, chaves ou código derivado.

## Estado observável

O catálogo público do [RPCS3](https://github.com/RPCS3/rpcs3/wiki/Game-Compatibility) é a referência para compatibilidade em emulação; a consulta direta por título estava bloqueada por HTTP 403 nesta data, portanto não é correto congelar aqui uma classificação sem a página do título arquivada. O canal oficial do RPCS3 publicou em setembro de 2026 melhorias que incluem God of War III e Ascension, mas isso não substitui um teste no Steam Deck nem prova 60 FPS.

| Título | Situação honesta | Próximo dado necessário |
|---|---|---|
| God of War: Ascension | existe recompilação estática pública para BCES01741 v1.00, focada em Windows; não há evidência de pacote Linux/Deck certificado | disco europeu v1.00 do dono, inventário/hash e build isolado |
| God of War III | há evidência pública de melhorias recentes no RPCS3; nenhum port nativo Linux/Deck validado foi encontrado nesta rodada | página de compatibilidade datada e cópia autorizada do dono |
| Devil May Cry 4 | a Capcom lançou oficialmente para PS3, Xbox 360 e PC; para o dono o PC oficial deve ser comparado antes de qualquer recompilação PS3 | confirmar edição PC que o dono possui e requisitos de preservação de saves/idioma |

## Recompilação PS3: maturidade e licença

- [ps3recomp](https://github.com/sp00nznet/ps3recomp) — MIT; biblioteca/runtime e ferramentas para PPU e SPU. O repositório declara builds/testes Linux, mas afirma explicitamente que a árvore ainda não roda título comercial recompilado no Linux. Portanto é instrumento de análise, não caminho certificado para o Deck.
- [GoW-Ascension-Recomp](https://github.com/bc160201983/GoW-Ascension-Recomp) — o repositório declara recompilação estática para Windows de BCES01741 v1.00 e licença própria no repositório; exige dump legal e não contém dados de jogo. O README relata código PPU/SPU traduzido ahead-of-time, runtime de bibliotecas PS3 e renderização D3D12. É evidência de viabilidade por edição, não uma autorização para reutilizar código nem prova Linux/Steam Deck.
- [RPCS3](https://github.com/RPCS3/rpcs3) — GPL-2.0, emulador e referência de comportamento/profiling, não port nativo.

## Problemas reais a resolver

Cell não é “só PowerPC”: PPU 64-bit/VMX, até seis SPUs com ISA SIMD, local store de 256 KiB e DMA explícito; memória XDR/RSX, LV2, PRX e sincronização são semântica do jogo. O runtime ainda precisa implementar/importar bibliotecas, I/O, áudio, saves, controles, scheduling e a fila RSX/GCM; RSX requer backend Vulkan correto e validação de shaders. No Deck, CPU Zen 2 de 4c/8t e RAM compartilhada tornam trabalho SPU/PPU e compilação de shaders os riscos principais; nenhuma medição PC deve ser extrapolada para 60 FPS.

## Plano sem jogo

1. Fixar versões/licenças e compilar somente ferramentas abertas em WSL/container, sem executáveis baixados no Windows.
2. Rodar testes sintéticos do ps3recomp e registrar SBOM/manifesto/hash.
3. Preparar adaptador Linux/Vulkan e testes diferenciais de DMA, endianness, threads e shader cache com fixtures sintéticas.
4. Quando o dono fornecer a edição autorizada: identificar hash, SELF/PRX/SPU, inventariar imports e produzir apenas análise; pedir confirmação antes de qualquer recompilação.
5. Só após build reproduzível: mesma cena no Deck, FPS médio/1%/0,1%/p99/stutters, áudio, controles, saves e campanha. Falha permanece bloqueio.

## Fontes

- [ps3recomp README e matriz de suporte](https://github.com/sp00nznet/ps3recomp)
- [GoW Ascension Recomp README](https://github.com/bc160201983/GoW-Ascension-Recomp)
- [Wiki de compatibilidade RPCS3](https://github.com/RPCS3/rpcs3/wiki/Game-Compatibility)
- [Comunicado Capcom sobre DMC4 em PS3/Xbox 360/PC](https://www.capcom.co.jp/ir/english/news/pdf/e070320.pdf)
