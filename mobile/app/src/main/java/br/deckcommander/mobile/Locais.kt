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
            .setDestinationInExternalFilesDir(ctx, null, "jogos/" + nome)
            .setAllowedOverMetered(!soWifi).setAllowedOverRoaming(false)
        val id = (ctx.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).enqueue(req)
        val idx = indice()
        idx.put(j.chave, JSONObject().put("id", id).put("titulo", j.titulo).put("console", j.console)
            .put("arquivo", File(pasta, nome).path))
        gravar(idx)
        return if (soWifi) "Baixando (só no Wi-Fi). Pode sair do app: o Android continua e avisa quando terminar."
        else "Baixando. Pode sair do app: o Android continua e avisa quando terminar."
    }

    // mesma extensão do arquivo no Deck: emulador do Android reconhece o jogo por ela (falha real 29/11/2026:
    // o Sonic chegou sem ".sms")
    private fun extensao(j: Jogo): String = j.aparelhos["deck"]?.substringAfterLast('/')?.substringAfterLast('.', "")
        ?.takeIf { it.isNotEmpty() && it.length <= 5 && it.all(Char::isLetterOrDigit) }?.let { ".$it" } ?: ""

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

    fun abrir(chave: String): Intent? {
        val f = arquivo(chave) ?: return null
        val uri = FileProvider.getUriForFile(ctx, ctx.packageName + ".arquivos", f)
        return Intent.createChooser(Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/octet-stream")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Abrir com o emulador")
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
