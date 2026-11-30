# Fase E — candidato PS4

## Decisão inicial: Bloodborne como candidato de pesquisa, não de execução

Entre interesses do dono, **God of War (2018)** não é candidato de port PS4: possui versão PC oficial, então o Commander deve privilegiar essa edição legal em vez de tentar reconstruir a versão de console. Como candidato de pesquisa, Bloodborne é mais informativo para medir o caminho PS4, pois o [shadPS4](https://github.com/shadps4-emu/shadPS4) o lista entre os jogos que consegue executar; isso não significa que seja certificado no Steam Deck.

O shadPS4 é GPL-2.0, ainda em desenvolvimento inicial, multiplataforma e usa Vulkan no Linux. A sua lista oficial de compatibilidade diferencia *playable* de *ingame*, *menus*, *boots* e *nothing*; a própria regra exige dump não modificado e módulos de firmware extraídos do PS4 legalmente possuído. Não baixar firmware, chaves ou dump é obrigatório.

## Viabilidade e limites

- x86-64 compartilhado não resolve ABI Orbis, syscalls, bibliotecas `libSce`, armazenamento, GPU GNM/GNMX, áudio, input ou sincronização.
- O Deck atende à base x86-64-v3 descrita pelo quick start, mas os 16 GB compartilhados, RDNA 2 e orçamento térmico precisam de medição física; nenhuma lista de compatibilidade substitui isso.
- shadPS4 é emulação/reimplementação útil para referência de HLE e comportamento, não um port nativo certificado.
- Não foi encontrada nesta rodada uma recompilação estática madura de jogo PS4 com alvo Linux/Deck e licença/resultado suficientes para iniciar engenharia. O estado correto é `VIABILIDADE_EM_ESTUDO` quando o candidato for cadastrado.

## Plano seguro

1. Compilar ferramentas abertas em container/WSL e executar apenas seus testes sintéticos.
2. Catalogar chamadas, módulos e requisitos de firmware sem colocar arquivos do dono no repositório.
3. Só com mídia/dump legal fornecido e confirmação do dono, verificar CUSA/hash e iniciar análise isolada.
4. Avaliar um título PS4 somente após uma matriz de saves, áudio, controles, campanha e benchmark físico no Deck.

## Fontes

- [shadPS4 oficial](https://github.com/shadps4-emu/shadPS4)
- [compatibilidade oficial shadPS4](https://github.com/shadps4-compatibility/shadps4-game-compatibility)
- [quick start e requisitos](https://github.com/shadps4-emu/shadPS4/wiki/I.-Quick-start-%5BUsers%5D)
