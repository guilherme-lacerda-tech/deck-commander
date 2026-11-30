# Piloto 1 — Ship of Harkinian (port da comunidade reproduzido pelo Commander)

**Objetivo:** provar o pipeline de ponta a ponta com um port que JÁ existe, para ter base de comparação.

| Etapa | Estado | Evidência |
|---|---|---|
| Código oficial 9.3.1 (tag `9.3.1`, commit em `~/native/soh-commit.txt` no WSL) | ✅ | clone `--recursive` do github.com/HarbourMasters/Shipwright |
| Build no WSL (Ubuntu 26.04, glibc 2.43 = a do Deck) | ✅ 11min43s, 12 threads | `~/native/soh-build.log` |
| Pacote autônomo para o Deck | ✅ | `D:\DeckCommander\native\pacotes\soh-commander-9.3.1` + `MANIFESTO.txt` (sha256 de cada arquivo, commit, flags) |
| Comparação estática com a AppImage oficial | ✅ | tabela abaixo |
| Instalação no Deck lado a lado (não substitui o oficial) | ⏳ à noite, com o dono | `tools/native/instalar_soh.sh deck@<ip>` |
| Teste real no Deck: inicia, controles, áudio, save, FPS (mangohud) na mesma cena dos dois | ⏳ | — |

## Comparação estática (30/11)
| | Oficial 9.3.1 (AppImage "Dewey Bravo") | Build Commander |
|---|---|---|
| Compilador | GCC 12.3 (Ubuntu 22.04) | GCC 15.2 (Ubuntu 26.04) |
| Alvo de CPU | x86-64 genérico | x86-64-v3 (Zen 2 do Deck: AVX2/FMA/BMI2) |
| Instruções AVX2 (ymm) | 0 | 1988 |
| soh.elf | 50,6 MB | 57,7 MB |
| Bibliotecas próprias | SDL2, SDL2_net, Ogg/Vorbis/Opus, libzip, bz2, lzma, zstd | SDL2, SDL2_net, Ogg/Vorbis/Opus, libzip, bz2, fmt, spdlog, samplerate |
Hipótese a medir (não é resultado): AVX2 pode reduzir tempo de CPU; o gargalo real do SoH no Deck é GPU/vsync — só o
mangohud no Deck decide. Sem medição, nada de "mais rápido".

## Teste no Deck (roteiro para a noite)
1. `bash tools/native/instalar_soh.sh deck@<ip>` (confere os sha256 e cria o atalho "Zelda OoT — port nativo (build Commander)").
2. Abrir o build Commander: na primeira vez ele gera o `oot.o2r` a partir da sua ROM (já ligada por link).
3. Mesma cena nos dois (ex.: Kokiri Forest, 2 min parado + 2 min andando), `MANGOHUD=1` com log CSV.
4. Conferir: controles, áudio, salvar e carregar, sair e voltar.
5. Resultado vai para as evidências do Native Engine (`python -m dc.native evidencias`, quando o Codex terminar o módulo).
Rollback: `rm -rf ~/Applications/SoH-commander` no Deck; o SoH oficial continua intacto.

## Tradução
SoH 9.3.1 tem inglês, alemão e francês no próprio jogo; PT-BR de fã: a procurar (registrar link e licença aqui).
