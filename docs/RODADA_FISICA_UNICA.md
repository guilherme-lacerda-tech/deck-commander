# Rodada física única (preparada em 13/12/2026)

Siga na ordem. Cada item diz o que fazer, o que deve aparecer e como reconhecer a falha. Se algo falhar, anote o
número do item e o texto da tela; não precisa repetir o resto.

## 0. Antes de começar
- Deck ligado, na tomada, **sem jogo aberto** (as atualizações não rodam com jogo em teste).
- PC ligado com o agente de arquivos rodando (ícone/tarefa "Deck Commander").
- Celular (POCO) e RG505 no Wi-Fi de casa, com Tailscale ligado.

## 1. Atualizar os apps Android (celular e RG505)
| Faça | Esperado | Falha |
|---|---|---|
| Abra o Commander no celular → **Aparelhos → Atualizar** (se pedir, permita "instalar apps desconhecidos" e toque em Atualizar de novo) | Instala a **0.6.1** **por cima** | "conflito de assinatura" ou pede para desinstalar: pare e me avise (não desinstale, perde as filas) |
| Reabra o app | Configurações e fila preservadas; a tela mostra "Versão 0.6.1" | Pareamento pedido de novo ou fila vazia |
| Repita no RG505 | Mesmo resultado | Idem |

## 2. Entregas pendentes (Airball no RG505, Anguna no celular)
| Faça | Esperado | Falha |
|---|---|---|
| Deixe o app aberto em cada aparelho por ~1 min | Notificação "recebido"; o jogo aparece na biblioteca do aparelho | Continua "aguardando equipamento" depois de 3 min com o app aberto |
| No PC ou no Play, abra Entregas | Airball e Anguna mudam para **concluída** só depois da confirmação do aparelho | Marcadas concluídas sem o arquivo no aparelho (erro grave; me avise) |

## 3. Deck no Gaming Mode
| Faça | Esperado | Falha |
|---|---|---|
| Abra o Commander Play pelo Gaming Mode e procure "Zelda" | Os resultados aparecem **aos poucos**, fonte por fonte, com "Consultando…" e o botão Cancelar | Tela parada em "Procurando…" por mais de 60 s |
| Procure "Zelda Switch" | Só bibliotecas de Switch; aparece a NSW Torrent Library | NSW ausente ou plataformas misturadas |
| Toque num filtro de Região ou de Idioma | A lista se reduz na hora | Nada muda |
| Se aparecer "Carregar mais de …", toque nele | Mais jogos entram na lista; o contador muda | Erro, ou a lista não muda |
| Use **só o controle físico** (direcional, A, B) em toda esta seção | Todo botão alcançável, foco visível | Algum botão só funciona por toque |

## 4. Conversa com bot real
| Faça | Esperado | Falha |
|---|---|---|
| Commander → Bibliotecas → PSP → Conversa | Mensagens recentes em ~1 s | "ocupado" ou erro de sessão |
| Toque num botão de página da lista do bot | A mensagem é editada no lugar | Nada acontece |
| Abra a mesma conversa no celular **ao mesmo tempo** | As duas telas funcionam | Uma delas trava |

## 5. Distribuição autorizada (acervo do Commander)
| Faça | Esperado | Falha |
|---|---|---|
| No Play procure "Airball"; na oferta "Acervo autorizado" escolha o destino **RG505** | Baixa no Deck e depois vai ao RG505; a notificação chega só quando o RG505 confirma | Concluída sem o arquivo no RG505 |
| Repita com destino **PC** e o PC ligado | O arquivo aparece em `D:\Nova pasta\Jogos\Deck Commander` | Fica em "fila" por mais de 10 min (a fila do agente é uma por vez: veja se há transferência grande antes) |
| Desligue o RG505 no meio de uma entrega e ligue de novo | Retoma sozinha | Começa do zero ou duplica |

## 6. Persistência após reinício
| Faça | Esperado | Falha |
|---|---|---|
| Reinicie o Deck (Steam → Energia → Reiniciar) | Painel e bot voltam sozinhos em ~2 min | Painel fora do ar |
| Repita uma pesquisa já feita | Vem do cache, na hora, e se atualiza sozinha | Pesquisa refeita do zero e lenta |
| Veja Entregas | Nada perdido; pendentes continuam pendentes | Entregas sumiram |

## O que eu não consigo fazer daqui
Instalar o APK no celular e no RG505, confirmar o recebimento no aparelho, usar o controle físico e ver a tela do
Gaming Mode.
