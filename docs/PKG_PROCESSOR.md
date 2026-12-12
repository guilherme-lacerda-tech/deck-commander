# Pós-processamento PS3/PS4 (`dc/pkg_processor.py`)

Downloads autorizados de PS3/PS4 entram na biblioteca sem preparação manual. O processador também identifica PKGs e decide o que dá para reaproveitar.

## Fluxo

1. **Pedido:** `/add ps4 <link>` (ou `ps3`) entra na fila do qBittorrent.
2. **Interceptação:** no download concluído, o `/sync` detecta PS3/PS4 pela categoria ou pelo cabeçalho do `.pkg`. Ele assume o download antes do `content.ingest`, grava o pedido em `.dc-pkg/fila/` e dispara o processador em segundo plano (`systemd-run`).
3. **Completude:** pela API do qBittorrent, todos os arquivos precisam estar em 100%. Arquivos `.!qB`, `.part` e similares contam como incompletos.
4. **Preparação:**
   - partes de dump dividido (`.66600…` e `.001…`) são unidas;
   - `.zip`, `.7z` e `.rar` são extraídos com proteção contra ZIP Slip e arquivo-bomba (`safe_extract`);
   - tudo acontece numa área temporária; a origem não muda.
5. **Adaptadores** (independentes; um adaptador novo vale para todos os jogos daquele formato):

   | adaptador | reconhece | importa? |
   |---|---|---|
   | `ps4_pasta` | `eboot.bin` + `sce_sys/param.sfo` | sim |
   | `ps3_pasta` | `PS3_GAME/PARAM.SFO` + `USRDIR/EBOOT.BIN` (disco) ou `PARAM.SFO` + `USRDIR` (HDD/atualização) | sim |
   | `ps4_pkg` | cabeçalho `\x7fCNT` (Content ID, PARAM.SFO aberto) | não: a imagem do jogo é cifrada |
   | `ps3_pkg` | cabeçalho `\x7fPKG` (Content ID, tamanho declarado) | não: o conteúdo é cifrado |
   | `ps3_iso` | PVD `PS3VOLUME` (só as regiões abertas) | não |

6. **Espaço:** no mesmo disco, a importação usa hardlink e não ocupa nada a mais. Entre discos, é uma cópia, que exige o tamanho do jogo mais 1 GB livres.
7. **Validação**, com critérios próprios para jogo base, atualização e DLC:
   - PARAM.SFO, Title ID (`AAAA00000`), versão (`00.00`) e categoria;
   - para o jogo base, o EBOOT no lugar certo;
   - o formato do EBOOT (ELF/SELF) e se ele é legível, por amostras de entropia. A simples existência do arquivo não conta;
   - tamanho, arquivos incompletos e hashes SHA-256 de cada arquivo (uma cópia é conferida com o original);
   - atualização e DLC precisam do jogo base no catálogo, e a atualização tem de ser mais nova que a base.
8. **Publicação:** um `rename` atômico da pasta temporária para o destino. Se o destino já existir com outro conteúdo, nada é sobrescrito (falha `conflito_destino`).

   | o quê | onde fica |
   |---|---|
   | jogo base | `<biblioteca>/<plataforma>/<TitleID>/<Jogo>/<Versão>/` |
   | atualização | `<acervo>/<plataforma>/<TitleID>/<Jogo>/<Versão>-atualizacao/` |
   | DLC | `<acervo>/<plataforma>/<TitleID>/<Jogo>/dlc/<ContentID>/` |

9. **Commander Port:** o jogo entra em `acervo/catalogo_ps.json` e em `acervo/port_fila.json`, com runtime e estado.
   - Se não houver perfil, o pedido de análise vai para as IAs em `acervo/port_tarefas.jsonl`.
   - Uma importação aprovada não quer dizer que o port roda.
10. **Telegram:** os avisos ficam em `.dc-pkg/avisos.jsonl` e o laço do bot entrega cada um uma vez (`pkg_processor.notificar`).

## O que nunca faz

- Não decifra pacotes nem chama ferramentas de extração de PKG. O shadPS4Plus PKG Extractor, o LibOrbisPkg e o orbis extraem a imagem PFS decifrando, e um PKG pago de PS3 exige a licença `.rap`, que é DRM. Por isso, um PKG é identificado, guardado e marcado como `conteudo_protegido`. Para o port, é preciso a pasta do jogo extraída pelo seu próprio processo.
- Não altera, move nem apaga os arquivos do torrent.
- Não executa nada que foi importado.
- Não segue links simbólicos e recusa caminhos que saiam da pasta.

## Falhas: o PKG original fica preservado e a falha vai para a quarentena lógica do diário

| tipo | quando | nova tentativa |
|---|---|---|
| `formato_desconhecido` | nenhum adaptador reconhece os arquivos | depois de criar um adaptador |
| `arquivo_incompleto` | torrent ou parte do dump incompleto | `/pkg tentar <id>` |
| `conteudo_protegido` | PKG/ISO ou EBOOT cifrado | pasta extraída pelo seu processo |
| `espaco_insuficiente` | disco cheio | `/pkg tentar <id>` |
| `adaptador_indisponivel` | formato reconhecido, mas ainda sem importador | automática |
| `executavel_ausente` | EBOOT/PARAM.SFO ausente ou fora do lugar | conferir o dump (`/pkg auditar`) |
| `falha_integridade` | hash ou tamanho diferente do original | baixar de novo do seu servidor |
| `atualizacao_sem_base` | atualização ou DLC sem o jogo base | refeita sozinha quando a base chega |
| `pacote_malformado` | link simbólico, caminho inválido, cabeçalho ruim | conferir na origem |
| `conflito_destino` | o destino tem outro conteúdo | mover a pasta antiga e tentar de novo |

## Retenção (`config/pkg.json` do usuário, chave `retencao`)

- **`manter`** (padrão): nunca remove nada.
- **`liberar_torrent`:** tira o torrent do qBittorrent, mantendo os arquivos.
- **`liberar_espaco`:** tira o torrent e apaga os arquivos dele.

As duas opções de liberar só agem quando todas estas condições valem:
- a importação foi concluída;
- o manifesto de hashes foi gravado;
- a pasta final confere com o manifesto;
- o torrent está parado depois de semear;
- o formato não é PKG ou ISO, porque esses são a única cópia do conteúdo.

## Configuração (`<config>/pkg.json`, todas as chaves opcionais)

```json
{"biblioteca": {"ps4": "~/Emulation/roms/ps4", "ps3": "~/Emulation/roms/ps3"},
 "acervo": "~/Emulation/acervo", "trabalho": "~/Emulation/.dc-pkg",
 "retencao": "manter", "hash": "completo"}
```

Perfis de port por Title ID ficam em `config/commander_port_perfis.json` (repositório) ou em `<acervo>/commander_port_perfis.json`. O Bloodborne já vem com o runtime `bbport` e exige a versão 01.09.

## Comandos

- Telegram: `/pkg`, `/pkg tentar <id>`, `/pkg auditar`, `/pkg reverter <id>`.
- Linha de comando: `python -m dc.pkg_processor {processar <origem> | fila | tentar <id> | reverter <id> | estado | auditar <pastas…> [--md f] [--json f]}`.

`auditar` é somente leitura. Ele gera a matriz Jogo / Plataforma / Formato / Versão / Adaptador / Executável / Integridade / Recuperação / Novo dump e diz quantos itens podem ser reaproveitados sem refazer o processo no console.

## Rollback

- **De uma importação:** `/pkg reverter <id>` move a pasta publicada para a quarentena (nada é apagado) e a tira do catálogo e da fila.
- **Do recurso inteiro:** `/voltar` no Deck volta para a versão anterior do Deck Commander. Os arquivos importados e os torrents não são tocados.
- **Interrupção** (queda de energia, processo morto): na próxima rodada, `recuperar()` descarta as pastas `.dc-importando-*` e refaz o trabalho.

## Peças escritas pelas IAs locais (objetivos com oráculos em `specs/objetivos_produto.json`)

- `dc/pkg_divididos.py`: agrupar dumps divididos;
- `dc/pkg_biblioteca.py`: caminho seguro e tipo de conteúdo;
- `dc/pkg_auditoria.py`: veredito e resumo da auditoria;
- `dc/pkg_executavel.py`: formato e legibilidade do EBOOT.

Até cada uma ser publicada, os testes usam as referências de `tests/_pkg_ref`, e só nos testes.
