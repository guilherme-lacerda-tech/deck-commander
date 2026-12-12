package br.deckcommander.mobile

import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Environment
import android.provider.OpenableColumns
import androidx.work.CoroutineWorker
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.security.MessageDigest
import java.util.UUID

/**
 * Celular <-> Deck respeitando as permissões do Android: o app só lê os arquivos que o dono escolheu no seletor do
 * sistema (Storage Access Framework) e só grava em Download/DeckCommander pelo DownloadManager. Nenhuma permissão
 * de "todos os arquivos". Envio em blocos de 8 MiB com retomada (o Deck diz quanto já chegou) e SHA-256 no fim.
 */
object Envio {
    fun enfileirar(ctx: Context, uris: List<Uri>, fonte: String, caminho: String) {
        for (u in uris) {
            runCatching { ctx.contentResolver.takePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION) }
            val w = OneTimeWorkRequestBuilder<EnvioWorker>().setInputData(workDataOf("uri" to u.toString(), "fonte" to fonte,
                "caminho" to caminho, "id" to UUID.randomUUID().toString().take(12))).build()
            WorkManager.getInstance(ctx).enqueue(w)
        }
    }

    fun baixar(ctx: Context, api: Api, fonte: String, caminho: String, nome: String) {
        val url = api.servidor + "/v1/web/baixar?fonte=" + enc(fonte) + "&caminho=" + enc(caminho)
        val req = DownloadManager.Request(Uri.parse(url)).addRequestHeader("Authorization", "Bearer ${api.token}")
            .setTitle(nome).setDescription("Do Steam Deck").setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS,
                "DeckCommander/" + nome.replace("/", "_")).setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
        (ctx.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).enqueue(req)
    }

    fun enc(s: String): String = URLEncoder.encode(s, "UTF-8").replace("+", "%20")
}

class EnvioWorker(ctx: Context, p: WorkerParameters) : CoroutineWorker(ctx, p) {
    override suspend fun doWork(): Result {
        val ctx = applicationContext
        val api = Api(ctx)
        val uri = Uri.parse(inputData.getString("uri") ?: return Result.failure())
        val fonte = inputData.getString("fonte") ?: return Result.failure()
        val caminho = inputData.getString("caminho") ?: ""
        val id = inputData.getString("id") ?: "celular"
        var nome = "arquivo"; var total = -1L
        ctx.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE), null, null, null)?.use {
            if (it.moveToFirst()) { nome = it.getString(0) ?: nome; total = it.getLong(1) }
        }
        if (total < 0) return Result.failure()
        return try {
            val md = MessageDigest.getInstance("SHA-256")
            ctx.contentResolver.openInputStream(uri)!!.use { ent ->
                val b = ByteArray(1 shl 20); while (true) { val n = ent.read(b); if (n < 0) break; md.update(b, 0, n) }
            }
            val sha = md.digest().joinToString("") { "%02x".format(it) }
            val base = api.servidor + "/v1/web/receber?fonte=" + Envio.enc(fonte) + "&caminho=" + Envio.enc(caminho) +
                "&nome=" + Envio.enc(nome) + "&total=$total&sha256=$sha&id=$id"
            var feito = JSONObject(http(api, "GET", base, null)).optLong("feito")
            ctx.contentResolver.openInputStream(uri)!!.use { ent ->
                var pulou = 0L; while (pulou < feito) { val s = ent.skip(feito - pulou); if (s <= 0) break; pulou += s }
                val buf = ByteArray(8 shl 20)
                while (feito < total) {
                    var n = 0
                    while (n < buf.size) { val r = ent.read(buf, n, buf.size - n); if (r < 0) break; n += r }
                    if (n == 0) break
                    val r = JSONObject(http(api, "PUT", "$base&offset=$feito", buf.copyOf(n)))
                    if (!r.optBoolean("ok", true)) throw IllegalStateException(r.optString("erro"))  // retoma do ponto certo
                    feito = r.optLong("feito", feito + n)
                    setProgress(workDataOf("feito" to feito, "total" to total))
                    if (r.optBoolean("concluido")) break
                }
            }
            Notificacoes.mostrar(ctx, "Enviado ao Deck: $nome (hash conferido)", false, id.hashCode())
            Result.success()
        } catch (e: Exception) {
            if (runAttemptCount >= 10) { Notificacoes.mostrar(ctx, "Não consegui enviar $nome: ${e.message}", true, id.hashCode()); Result.failure() }
            else Result.retry()  // retoma do que o Deck já recebeu
        }
    }

    private fun http(api: Api, metodo: String, url: String, corpo: ByteArray?): String {
        if (!Api.enderecoPermitido(url)) throw IllegalStateException("endereço fora do Tailscale")
        val c = URL(url).openConnection() as HttpURLConnection
        c.requestMethod = metodo; c.connectTimeout = 8000; c.readTimeout = 120000
        c.setRequestProperty("Authorization", "Bearer ${api.token}")
        if (corpo != null) {
            c.doOutput = true; c.setFixedLengthStreamingMode(corpo.size)
            c.setRequestProperty("Content-Type", "application/octet-stream")
            c.outputStream.use { it.write(corpo) }
        }
        val cod = c.responseCode
        val t = (if (cod < 400) c.inputStream else c.errorStream)?.bufferedReader()?.use { it.readText() } ?: "{}"
        if (cod >= 400 && !(cod == 409 && t.contains("feito"))) throw IllegalStateException("erro $cod: $t")
        return t
    }
}
