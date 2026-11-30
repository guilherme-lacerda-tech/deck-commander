# Tradução e dublagem em port nativo

## Princípio

O port não inventa idioma nem redistribui assets. Para PS2, o runtime deve ler áudio, vídeo, textos e demais dados do ISO autorizado do dono; a dublagem só é marcada como preservada após uma cena reproduzível ser ouvida no build nativo. A cópia alinhada de GoW é uma cópia de trabalho, enquanto o ISO original permanece intocado.

## Ordem de aplicação

1. Identificar edição, revisão e hash do disco original e registrar proveniência.
2. Guardar o original imutável; criar cópia de trabalho descartável em isolamento.
3. Usar `dc.traducao.comunidade` somente para localizar/verificar patch compatível, licença, hash e instruções. Nunca baixar conteúdo de jogo pelo fluxo nativo.
4. Aplicar patch de tradução **antes** da análise/recompilação, pois textos, arquivos e o ELF podem mudar endereços/assinaturas.
5. Recalcular hashes do ELF/arquivos alterados, repetir análise, funções, manifestos, build e toda a validação diferencial.
6. Validar no Deck: mesma cena, legenda, voz/dublagem, sincronismo audiovisual, menus, saves e rollback. O resultado entra nas evidências como `traducao_dublagem_preservada`; expectativa não é resultado.

## Quando o patch muda o executável

Não reutilizar mapa de funções, cache de shaders, código recompilado ou certificado de outra revisão. Criar nova edição no Native Engine, registrar a relação com a base, preservar as duas cópias e reiniciar o Quality Gate para a edição alterada. Se licença do patch impedir redistribuição, o Commander apenas instrui o dono a aplicar localmente na sua cópia autorizada.

## Saves

Save nativo permanece na pasta exclusiva do port Commander; ele não substitui memory card, save state de emulador ou save oficial. A rotina `dc.native.instalar.guardar_saves()` delega cópias ao Time Machine existente, mas só após a instalação certificada e escolha do dono.
