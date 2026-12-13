package br.deckcommander.mobile

import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Environment
import android.os.StatFs
import androidx.core.content.FileProvider
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.URLEncoder

/**
 * Jogos instalados NESTE celular (instalação sob demanda, pedido Mobile §15–§17).
 * - Baixar: gerenciador de downloads do próprio Android (segundo plano, notificação, retoma sozinho, só Wi-Fi por
 *   padrão). O arquivo vai para a pasta do app (Android/data/br.deckcommander.mobile/files/jogos), sem permissão extra.
 * - Abrir: o Android pergunta qual emulador abre o arquivo (PPSSPP, RetroArch, DuckStation…).
 * - Liberar espaço: apaga SÓ o arquivo do jogo neste celular. Save fica no emulador; o jogo continua no catálogo e
 *   nos outros aparelhos.
 */
class Locais(private val ctx: Context, private val api: Api) {
    private val prefs = ctx.getSharedPreferences("locais", Context.MODE_PRIVATE)
    private val pasta: File get() = File(ctx.getExternalFilesDir(null), "jogos").apply { mkdirs() }

    /** Reserva que o Commander nunca usa: fotos, apps e atualizações do sistema continuam com espaço (§16). */
    var reservaGb: Int
        get() = prefs.getInt("reserva_gb", 15)
        set(v) = prefs.edit().putInt("reserva_gb", v).apply()
    var soWifi: Boolean
        get() = prefs.getBoolean("so_wifi", true)
        set(v) = prefs.edit().putBoolean("so_wifi", v).apply()

    private fun indice(): JSONObject = runCatching { JSONObject(prefs.getString("indice", "{}")!!) }.getOrDefault(JSONObject())
    private fun gravar(o: JSONObject) = prefs.edit().putString("indice", o.toString()).apply()

    fun arquivo(chave: String): File? = indice().optJSONObject(chave)?.let { File(it.getString("arquivo")) }?.takeIf { it.exists() }
    fun baixando(chave: String): Boolean = indice().optJSONObject(chave)?.let { situacaoDownload(it.optLong("id")) == "baixando" } ?: false

    fun livreBytes(): Long = StatFs(ctx.getExternalFilesDir(null)!!.path).availableBytes

    /** Confere espaço (tamanho + reserva) e pede ao Android para baixar. Devolve a mensagem para a tela. */
    fun baixar(j: Jogo): String {
        val tam = j.tamanho ?: return "O Deck não informou o tamanho desse jogo; não baixo às cegas."
        val sobra = livreBytes() - reservaGb * 1_000_000_000L
        if (tam > sobra) return "Sem espaço: precisa de ${tam / 1_000_000_000.0} GB e sobram ${"%.1f".format(sobra / 1e9)} GB " +
            "(guardo $reservaGb GB livres para o resto do celular)."
        val nome = j.titulo.replace(Regex("[^\\w .()\\-\\[\\]]"), "_") + extensao(j)
        if (!Api.enderecoPermitido(api.servidor)) return "Endereço do Deck fora do Tailscale: não baixo."
        val req = DownloadManager.Request(Uri.parse(api.servidor + "/v1/arquivo?chave=" + URLEncoder.encode(j.chave, "UTF-8")))
            .addRequestHeader("Authorization", "Bearer " + api.token)
            .setTitle(j.titulo).setDescription("Deck Commander")
            .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
            .setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, "DeckCommander/${pastaConsole(j.console)}/$nome")
            .setAllowedOverMetered(!soWifi).setAllowedOverRoaming(false)
        val id = (ctx.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).enqueue(req)
        val idx = indice()
        idx.put(j.chave, JSONObject().put("id", id).put("titulo", j.titulo).put("console", j.console)
            .put("arquivo", File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS),
                "DeckCommander/${pastaConsole(j.console)}/$nome").path))
        gravar(idx)
        return if (soWifi) "Baixando (só no Wi-Fi). Pode sair do app: o Android continua e avisa quando terminar."
        else "Baixando. Pode sair do app: o Android continua e avisa quando terminar."
    }

    // mesma extensão do arquivo no Deck: emulador do Android reconhece o jogo por ela (falha real 29/11/2026:
    // o Sonic chegou sem ".sms")
    // extensão do arquivo no Deck (vem da API): o emulador reconhece o jogo por ela
    private fun extensao(j: Jogo): String = j.extensao.takeIf { it.length in 2..6 && it.drop(1).all(Char::isLetterOrDigit) } ?: ""

    private fun situacaoDownload(id: Long): String {
        val dm = ctx.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
        dm.query(DownloadManager.Query().setFilterById(id)).use { c ->
            if (!c.moveToFirst()) return "sumiu"
            return when (c.getInt(c.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS))) {
                DownloadManager.STATUS_SUCCESSFUL -> "pronto"
                DownloadManager.STATUS_FAILED -> "falhou"
                else -> "baixando"
            }
        }
    }

    /** "Jogar": abre DIRETO no emulador do console (pedido do dono 29/11/2026). Sem o emulador ou sem jeito de abrir
     *  direto, o Android pergunta qual app usar (nunca um erro mudo). */
    fun abrir(chave: String): Intent? {
        val e = indice().optJSONObject(chave) ?: return null
        val f = File(e.getString("arquivo")).takeIf { it.exists() } ?: return null
        val uri = runCatching { FileProvider.getUriForFile(ctx, ctx.packageName + ".arquivos", f) }.getOrNull()
        val emu = emuladorDe(e.optString("console"))?.let {
            // RetroArch do site oficial lê a pasta Download; o da loja não (falha real 29/11: tela preta, jogo não lido)
            if (it.pacote == RETROARCH && ctx.packageManager.getLaunchIntentForPackage(RETROARCH) == null) it.copy(pacote = RETROARCH_LOJA) else it
        }
        val pm = ctx.packageManager
        if (emu != null && pm.getLaunchIntentForPackage(emu.pacote) != null) {
            val i = when (emu.pacote) {
                RETROARCH, RETROARCH_LOJA -> Intent().setClassName(emu.pacote, "com.retroarch.browser.retroactivity.RetroActivityFuture")
                    .putExtra("ROM", f.path)
                    .putExtra("LIBRETRO", "/data/user/0/${emu.pacote}/cores/${emu.nucleo}_libretro_android.so")
                    .putExtra("CONFIGFILE", "/storage/emulated/0/Android/data/${emu.pacote}/files/retroarch.cfg")
                    .putExtra("QUITFOCUS", "")
                "com.github.stenzek.duckstation" -> Intent().setClassName(emu.pacote, "com.github.stenzek.duckstation.EmulationActivity")
                    .putExtra("bootPath", (uri ?: Uri.fromFile(f)).toString()).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                "org.dolphinemu.dolphinemu" -> Intent().setClassName(emu.pacote, "org.dolphinemu.dolphinemu.ui.main.MainActivity")
                    .putExtra("AutoStartFiles", arrayOf((uri ?: Uri.fromFile(f)).toString())).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                else -> Intent(Intent.ACTION_VIEW).setDataAndType(uri ?: Uri.fromFile(f), "application/octet-stream")
                    .setPackage(emu.pacote).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            // permissão de leitura só deste arquivo, só para este emulador (vale também quando vai como extra)
            uri?.let { ctx.grantUriPermission(emu.pacote, it, Intent.FLAG_GRANT_READ_URI_PERMISSION) }
            if (i.resolveActivity(pm) != null) return i
        }
        return Intent.createChooser(Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/octet-stream")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Abrir com o emulador")
    }

    data class Emulador(val pacote: String, val nucleo: String = "")

    companion object {
        const val RETROARCH = "com.retroarch.aarch64"  // site oficial (retroarch.com): acesso aos arquivos
        const val RETROARCH_LOJA = "com.retroarch"     // Play Store: só lê as pastas dele

        /** Console (nome curto vindo do Deck, ex.: "PS2", "Master System") -> emulador instalado no celular. */
        fun emuladorDe(console: String): Emulador? {
            val c = console.lowercase()
            return when {
                c == "psp" -> Emulador("org.ppsspp.ppsspp")
                c == "ps1" || c == "psx" || c.startsWith("playstation") && !c.contains("2") -> Emulador("com.github.stenzek.duckstation")
                c == "ps2" || c == "playstation 2" -> Emulador("com.armsx2")
                c.contains("gamecube") || c == "wii" -> Emulador("org.dolphinemu.dolphinemu")
                c == "3ds" || c.contains("3ds") -> Emulador("org.azahar_emu.azahar")
                c == "ds" || c.contains("nintendo ds") -> Emulador("me.magnum.melonds")
                c.contains("switch") -> Emulador("dev.eden.eden_emulator")
                c.contains("advance") || c == "gba" -> Emulador(RETROARCH, "mgba")
                c.contains("game boy") || c == "gb" || c == "gbc" -> Emulador(RETROARCH, "gambatte")
                c.contains("super nintendo") || c == "snes" -> Emulador(RETROARCH, "snes9x")
                c == "nes" -> Emulador(RETROARCH, "fceumm")
                c.contains("64") -> Emulador(RETROARCH, "mupen64plus_next_gles3")
                c.contains("mega drive") || c.contains("genesis") || c.contains("master system") || c == "sms" ->
                    Emulador(RETROARCH, "genesis_plus_gx")
                else -> null
            }
        }

        fun pastaConsole(console: String): String = console.replace(Regex("[^\\w ]"), "").trim().ifEmpty { "Outros" }
    }

    /** Apaga só o arquivo deste celular; saves ficam no emulador, o jogo fica no catálogo. */
    fun liberar(chave: String): String {
        val idx = indice()
        val e = idx.optJSONObject(chave) ?: return "Esse jogo não está neste celular."
        val f = File(e.getString("arquivo"))
        val tam = if (f.exists()) f.length() else 0
        f.delete()
        idx.remove(chave); gravar(idx)
        return "Liberado ${"%.1f".format(tam / 1e9)} GB. Seu save continua no emulador e o jogo continua no catálogo."
    }

    /** Arquivo pronto (download terminado) desta chave, para conferir a entrega. */
    fun pronto(chave: String): File? = indice().optJSONObject(chave)?.takeIf { situacaoDownload(it.optLong("id")) == "pronto" }
        ?.let { File(it.getString("arquivo")) }?.takeIf { it.exists() }

    /** Download desta chave falhou ou sumiu (pode pedir de novo). */
    fun falhou(chave: String): Boolean = indice().optJSONObject(chave)?.let { situacaoDownload(it.optLong("id")) in setOf("falhou", "sumiu") } ?: false

    /** Descarta uma cópia que não confere (o DownloadManager apaga o arquivo que ele mesmo criou). */
    fun descartar(chave: String) {
        val idx = indice()
        val e = idx.optJSONObject(chave) ?: return
        runCatching { (ctx.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).remove(e.optLong("id")) }
        runCatching { File(e.getString("arquivo")).delete() }
        idx.remove(chave); gravar(idx)
    }

    /** Jogos realmente presentes, para o /dispositivos e a biblioteca única. */
    fun paraBatimento(): JSONArray {
        val out = JSONArray()
        val idx = indice()
        idx.keys().forEach { k ->
            val e = idx.getJSONObject(k)
            if (File(e.getString("arquivo")).exists())
                out.put(JSONObject().put("titulo", e.getString("titulo")).put("console", e.optString("console"))
                    .put("caminho", e.getString("arquivo")))
        }
        return out
    }
}
