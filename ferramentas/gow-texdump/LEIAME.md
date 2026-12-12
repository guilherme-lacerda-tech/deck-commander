# Extrator de texturas do God of War 1 e 2 (PS2), direto do disco

Lê todas as texturas dos arquivos WAD do disco e salva cada uma com a mesma chave que o port nativo
(ps2-native-recomp) usa. Assim o pacote HD cobre o jogo inteiro sem ninguém precisar jogar.

Base: projeto aberto god_of_war_browser (github.com/mogaika/god_of_war_browser), que já lê o formato.
O arquivo `texdump.go` (código escrito pela IA local qwen3-coder e corrigido) entra nesse projeto.

Montar (no PC, precisa de Go):
    git clone https://github.com/mogaika/god_of_war_browser D:/DeckCommander/ferramentas/god_of_war_browser
    copiar texdump.go para a pasta; em god_of_war_browser.go adicionar a opção -texdump (chama texDump(gameDir, dir) e sai)
    GOOS=linux GOARCH=amd64 go build -o gowtex_linux .

Usar (no Deck):  ~/native/gowtex -iso <disco.iso> -texdump <pasta>
Resultado de 06/12/2026: GoW1 2.386 texturas (106 de 147 coletadas jogando batem), GoW2 2.775 (151 de 153).

## Modelos 3D (frente 4 do remaster: base para refazer modelos e rostos)

`mdldump.go` (IA local qwen3-coder, compilou de primeira) exporta todos os modelos como .glb (abre no Blender):
    ~/native/gowtex -iso <disco.iso> -mdldump <pasta>    # opção -mdldump ligada em god_of_war_browser.go
Resultado de 06/12/2026: GoW1 6.183 modelos (3,0 GB), GoW2 8.362 (5,2 GB), em `~/native/modelos/<jogo>/<WAD>/MDL_*.glb`.
Ex.: Kratos do GoW1 = `R_HERO4/MDL_hero.glb`, 11 partes, 4.461 triângulos.
Falta (pesquisa de dias): o caminho de volta — trocar um modelo no jogo. O projeto tem um início disso (`pack/wad/mesh/dmacompiler`), ainda sem uso.
