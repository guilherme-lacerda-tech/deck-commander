# Texturas HD automáticas (ports nativos de PS2)

Primeira ferramenta da fase visual da fábrica (05/12/2026). Funciona sem o dono e sem o Claude.

## Linha de produção

| Etapa | Onde roda | Ferramenta |
|---|---|---|
| Gravar texturas que aparecem na tela | Deck (port nativo, `PS2_TEX_DUMP`) | simulação, `dc.explorador_texturas` e o próprio dono jogando (os atalhos gravam sempre) |
| Trazer as novas para o PC | PC | `python -m dc.texhd coletar <jogo>` |
| Aumentar com IA (placa de vídeo do PC) | PC | `python -m dc.texhd aumentar <jogo>` (Real-ESRGAN ncnn, modelo `4x_NMKD-Siax_200k`) |
| Enviar o pacote HD ao Deck | PC → Deck `games/<jogo>/tex_hd` | `python -m dc.texhd instalar <jogo>` |
| Tudo de uma vez | PC | `python -m dc.texhd tudo <jogo>` |
| Modo fábrica (a cada 20 min, todos os jogos) | PC | `python -m dc.texhd continuo` |
| Escolher modelo para um jogo novo | PC | `python -m dc.texhd comparar <jogo>` (folha lado a lado) |

Variáveis: `TEXHD_DECK` (usuário@endereço do Deck; não gravar o endereço no repositório), `TEXHD_RAIZ`
(padrão `D:/DeckCommander/texhd`), `TEXHD_ESRGAN` (padrão `D:/DeckCommander/ferramentas/realesrgan-win/...exe`).

Os atalhos do Deck (`~/Applications/<jogo>_nativo.sh`) ligam `PS2_TEX_OVERRIDE_DIR=games/<jogo>/tex_hd` e
`PS2_TEX_DUMP=~/native/texdump/<jogo>`: cada sessão do dono amplia a cobertura sozinha.

## Jogo inteiro direto do disco (06/12/2026)

O port identifica cada textura pelo conteúdo exato (índices de cor + paleta). Dá para calcular essa chave
direto dos arquivos do disco, sem jogar:

| Jogo | Formato no disco | Ferramenta | Texturas extraídas | Coletadas jogando que batem |
|---|---|---|---|---|
| GoW1 | WAD (PART1.PAK + GODOFWAR.TOC) | `ferramentas/gow-texdump` (Go) | 2.386 | 106 de 147 |
| GoW2 | igual | igual | 2.775 | 151 de 153 |
| DMC3 | TIM2 dentro de GDATA.AFS | `python -m dc.textim2` (serve para qualquer jogo com TIM2) | 4.806 | 204 de 528 |

As que não batem são letras/ícones montados na hora (32x32) e telas desenhadas pelo próprio jogo; essas
continuam vindo do explorador e das sessões do dono. Fluxo: extrair → copiar para `~/native/texdump/<jogo>`
(só chaves novas) → `dc.texhd continuo` aumenta e instala.

## Medições (05/12/2026, GoW1 no Deck)

- 88 de 90 texturas HD carregadas; FPS igual com e sem HD (sem custo medido).
- Aumento: ~0,6 s por textura no lote (RTX 3050); 90 texturas em menos de 1 min.
- Escolha do modelo: Siax preserva grão e detalhe; `realesrgan-x4plus` alisa demais (rosto "de cera");
  Nomos8kSC fica no meio; `RealESRGAN_General_x4_v3` sai corrompido neste binário (não usar).

## Limites conhecidos (viram tarefas de engenharia)

1. **Em 1x o ganho quase não aparece**: o port desenha na resolução do PS2 e reduz a textura HD na hora.
   O ganho visível depende do 2x a 60 FPS, que hoje cai para ~37 FPS (gargalo na thread de janela do motor,
   ~26 ms de trabalho próprio por quadro; investigação em andamento).
2. **Cobertura**: só entram texturas já vistas. Explorador aleatório não passa de quebra-cabeças; o jogo inteiro
   vem das sessões do dono e, no futuro, de extração direta dos arquivos do disco por motor.
3. **Memória HD na placa**: 112 MB (`kDecodedOverrideWords`). Se estourar, o port relê do disco (engasgo).
   Por isso o padrão é 2x; 4x só depois de medir cenas cheias.
