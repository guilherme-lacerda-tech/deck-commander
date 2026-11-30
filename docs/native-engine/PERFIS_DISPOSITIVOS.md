# Perfis por dispositivo — regra do dono (30/11): imagem SEMPRE junto com desempenho

> "Não adianta transformar um jogo de GBA em um de PS5 se depois eu não tenho um PS5 pra rodar."

Regra: todo recurso do Remaster tem UMA versão mestre (processada uma vez, cara) e variantes por dispositivo
(baratas, derivadas da mestre). Só se instala num aparelho a variante que ele aguenta — medida, não suposta.

| Dispositivo | Tela | Teto útil | O que recebe |
|---|---|---|---|
| Steam Deck | 1280×800 (16:10) | vídeo 4:3 → **1067×800**; render 800p; 60 FPS é a meta, não a resolução | variante Deck |
| Notebook / TV (Acer + LG) | 1920×1080 | 1440×1080 em 4:3; render até 1080p | variante TV (= mestre atual dos vídeos) |
| POCO X7 Pro | 2712×1220 | só com port Android ARM64 (não existe para estes jogos) | nada por enquanto |
| RG505 | 960×544 | idem; hardware fraco | nada por enquanto |

## Onde está o risco de verdade (e onde não está)
- **Cinemáticas pré-renderizadas:** risco BAIXO de desempenho — tocar vídeo usa o decodificador de hardware do Deck,
  não a GPU do jogo. O custo real é ESPAÇO e pixels desperdiçados: no Deck, 1440×1080 é 1,8× mais pixels do que a
  tela mostra. Por isso a variante Deck é 1067×800 (derivada da mestre com ffmpeg, minutos, sem IA de novo).
- **Texturas, modelos, sombras, efeitos (tempo real):** risco ALTO — pesam na GPU a cada quadro. Nada disso entra
  sem medir no Deck (MangoHud: FPS, 1%/0,1% lows) com a variante ligada × desligada. Se derruba de 60, não vai pro Deck.
- **Ordem obrigatória:** 1º o port nativo RODA e é medido no Deck (baseline); 2º só então melhorias, uma por vez,
  com medição. Remaster de tempo real ANTES de existir baseline medida = proibido.

## Freio (30/11)
O Remaster para nas cinemáticas (processamento já em curso, vira a mestre TV + variante Deck). Nada de texturas,
modelos ou efeitos até um port nativo rodar no Deck com números. Android (POCO/RG505) fica fora até existir port ARM64.

## Android (POCO / RG505) — ideia em amadurecimento (dono, 30/11: "ainda não, mas amadureça; nem que tenha que diminuir algumas coisas pra comportar")
Não é tarefa ainda. Quando entrar:
1. **Piloto fácil primeiro:** SoH (código aberto, já tem versão Android da comunidade = base de comparação) no POCO.
2. **Auditoria de portabilidade** do port PS2 (só leitura): dependência de SSE/AVX (→ NEON/sse2neon), OpenGL 4 de PC
   (→ GLES 3.2/Vulkan), tradução de código em tempo de jogo (provável problema no Android). Diz se são dias ou semanas.
3. **"Diminuir para caber" = Native Downscale da diretriz, por aparelho, medido:**
   - render interno abaixo da tela (ex.: RG505 em 480p-544p; POCO 720p) e escala para a tela;
   - texturas na resolução ORIGINAL do PS2 (nunca as remasterizadas), sombras/partículas/pós-processamento reduzidos
     ou desligados, distância de desenho menor quando o jogo permitir;
   - 30 FPS estáveis aceitos no RG505 se 60 não couber — sem acelerar o jogo, sem mexer em mecânica;
   - vídeos: a variante de menor resolução (ou o original 640×480).
   - Mesma regra do Deck: cada redução ligada × desligada, medida no aparelho; nada de "achismo".
4. **O que nunca se corta:** mecânicas, fases, inimigos, áudio/dublagem, legendas, saves.

## Critério de desempenho do dono (30/11): "média de 50 a 60 sempre"
- Aprovação de port/edição em um aparelho exige, em gameplay real (não menu/vídeo/carregamento), **FPS médio ≥ 50**
  e meta de 60, medido no APARELHO alvo com a máquina sem outra carga pesada. Abaixo disso: continua EM_ENGENHARIA.
- O teste de 30/11 12h32 (17 FPS no navio) NÃO conta: GPU dividida com o Remaster e CPU com testes.
- Reduções para atingir o critério (resolução interna, efeitos) seguem as regras acima — nunca acelerar o jogo.
