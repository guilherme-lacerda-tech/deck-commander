# Piloto 2 — God of War (PS2): port da comunidade × port automático

Disco do dono: "God of War 1 (Dublado)" (RG505 e Deck). Executável `SCUS_973.99`
SHA-1 `6ab75f15c753ea37fd6053690f82eba93f49ba2c`. A identidade pelo serial/sha1 não elimina a
diferença de build: o `SCUS_973.99` do disco dublado tem SHA-256 `902c543e…`, enquanto o port
da comunidade declara suporte apenas ao SHA-256 `ec9397d2…`. A dublagem modificou o executável.
Portanto não há compatibilidade confirmada; o Claude está testando se esta recompilação ainda funciona.
O ISO foi remontado (dublagem): 4,30 GB com 245.748 bytes sobrando depois do fim do volume ISO 9660 declarado →
cópia de trabalho `D:\DeckCommander\native\discos\gow1-alinhado.iso` cortada no tamanho do volume (original intocado).

| Etapa | Estado |
|---|---|
| Port da comunidade (github.com/igormcsouza/god-of-war-recomp, GPL-3.0) — build do runtime + recompilação de 6.414 funções | ✅ 32 min, 0 erros (`~/native/gow-build.log` no WSL) |
| Compatibilidade do executável dublado com o port comunitário | ⛔ SHA-256 `902c543e…` (disco) ≠ `ec9397d2…` (suportado); recompilação em teste, sem resultado ainda |
| Captura de microprogramas VU1 e módulos IRX do disco (sem ela: VU1 interpretado, ~10 FPS) | ⛔ 1ª tentativa: o ISO não era múltiplo de 2048; 2ª (com o alinhado): bloqueada pela permissão automática — precisa do dono |
| Rebuild com VU1/IOP nativos | ⏳ depois da captura |
| Port automático (github.com/exoteric33/ps2-native-recomp, MIT) do mesmo disco | ⏳ ferramenta instalada (`== ready`); rodar bloqueado pela permissão automática |
| Comparação no Deck (mesma cena: FPS, 1%/0,1% lows, áudio dublado, save, controles) | ⏳ à noite |

Pergunta em aberto (só o teste responde): a dublagem do disco chega ao port nativo? Os dois ports leem os dados
(áudio/vídeo) do ISO do dono, então a expectativa é sim — não é resultado até ouvir.

## Comandos para continuar (WSL)
```
cd ~/native/gow-comunidade
python3 tools/linux/capture_microcode.py --iso /mnt/d/DeckCommander/native/discos/gow1-alinhado.iso
python3 scripts/build_linux.py --elf ~/native/gow1/SCUS_973.99 --jobs 12
cd ~/native/ps2-auto && bash scripts/port.sh gow1 /mnt/d/DeckCommander/native/discos/gow1-alinhado.iso --native-only
bash scripts/port.sh dmc1 /mnt/d/DeckCommander/native/discos/dmc1.iso --native-only
```

## Teste no notebook — 30/11 12h32 (port da comunidade, disco DUBLADO do dono)
- Executável do disco dublado ≠ revisão suportada (sha256 902c543e… × ec9397d2…): o launcher local ganhou a opção
  explícita `GOW_ACEITAR_REVISAO=1` (experimento; sem ela continua recusando).
- Captura VU1/IRX: 395 microprogramas + módulos IOP; build final 45 min, 0 erros.
- Teste automático (roteiro do próprio port, 190 s, fotos em `D:\DeckCommander\native\testes\gow-1232\`):
  menu **em português**, cinemática, vinheta "Versão brasileira", **combate no navio com HUD** — roda nativo.
- OpenGL do WSL: sem ajuste usa CPU (llvmpipe, 1-2 FPS); com `GALLIUM_DRIVER=d3d12 MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA`
  usa a RTX 3050 (GL 4.6).
- FPS do jogo (contador do port), CORRIGIDO: últimos 40 s (combate no navio) média **17,3**, mínimo 9,6; só os 3 s
  finais chegaram a ~60; 1% low 6,9. Medição contaminada: a RTX estava processando as cinemáticas do Remaster ao mesmo
  tempo e a CPU rodando testes. Repetir com o PC livre antes de tirar conclusão. **Número do notebook, não do Deck.**
- Não verificado ainda: se a DUBLAGEM toca (áudio não é medido no teste automático), saves, campanha além do navio.
