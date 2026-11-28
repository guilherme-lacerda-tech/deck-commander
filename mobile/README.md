# Commander Mobile (app Android)

App nativo (Kotlin + Jetpack Compose) do Deck Commander. Fala só com a **Commander API v1** do Deck (`dc/api.py`);
as regras são as mesmas do bot do Telegram (nada duplicado).

## O que já funciona (0.1.0, validado num Android real — RG505 — em 28/11/2026)

- Pareamento com código de uso único (`/parear poco` no bot) → token só deste aparelho; `/revogar poco` corta.
- Início: "Continuar jogando" e estado dos aparelhos.
- Biblioteca universal com busca; cópia salva para abrir sem internet.
- Página do jogo: onde está em cada aparelho; ações só quando existem de verdade (instalar no RG505, marcar estado).
- O celular publica o próprio estado (bateria, espaço) para o `/dispositivos`.
- Permissão única: internet. Nada de contatos, fotos, mensagens ou arquivos de outros apps.

Ainda não: instalar no próprio celular, abrir emulador, streaming, saves — próximas versões (ver PLANO_2.0.md).

## Compilar

```
cd mobile
gradlew.bat assembleDebug        (JDK 17; sdk.dir em local.properties)
```
APK: `app/build/outputs/apk/debug/app-debug.apk`

## Ligar o POCO X7 Pro (uma vez só)

1. No celular: instale o **Tailscale** (Play Store) e entre na mesma conta.
2. Ligue o celular no PC por USB, com **Depuração USB** ligada (Configurações → Sobre → toque 7× em "Versão do HyperOS"
   → Configurações adicionais → Opções do desenvolvedor → Depuração USB) e aceite o aviso "Permitir depuração".
3. No PC: `adb install -r mobile\app\build\outputs\apk\debug\app-debug.apk`
4. No Telegram: `/parear poco`. No app: endereço `http://steamdeck:8766` e o código.

Segurança: a API só escuta no IP do Tailscale do Deck (e no próprio Deck). O HTTP sem TLS só é aceito para o nome
do Deck na rede Tailscale, cujo túnel já é cifrado; qualquer outro endereço exige HTTPS.
