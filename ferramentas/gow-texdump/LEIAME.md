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
