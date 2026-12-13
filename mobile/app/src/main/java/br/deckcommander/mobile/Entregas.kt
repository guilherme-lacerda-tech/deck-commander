package br.deckcommander.mobile

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.security.MessageDigest
import java.util.concurrent.TimeUnit

/**
 * Entregas pedidas no Commander para ESTE celular (destino "Celular" na confirmação do download).
 * Roda no WorkManager, fora da thread principal: busca as entregas, baixa do Deck pelo DownloadManager e só confirma
 * depois de calcular o SHA-256 do arquivo gravado. Arquivo diferente é descartado e baixado de novo.
 */
object Entregas {
    fun sha256(f: File): String {
        val md = MessageDigest.getInstance("SHA-256")
        f.inputStream().use { s ->
            val buf = ByteArray(1 shl 20)
            while (true) { val n = s.read(buf); if (n < 0) break; md.update(buf, 0, n) }
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }

    /** Uma rodada. Devolve quantas entregas confirmou. */
    fun processar(ctx: Context, api: Api): Int {
        val locais = Locais(ctx, api)
        val lista = api.entregas().optJSONArray("entregas") ?: return 0
        var feitas = 0
        for (i in 0 until lista.length()) {
            val e = lista.getJSONObject(i)
            val chave = e.getString("chave")
            val bytes = e.getLong("bytes")
            val pronto = locais.pronto(chave)
            if (pronto != null) {
                if (pronto.length() == bytes && sha256(pronto) == e.getString("sha256")) {
                    val r = api.confirmarEntrega(e.getString("id"), e.getString("sha256"), bytes)
                    if (r.optBoolean("ok")) {
                        feitas++
                        Notificacoes.mostrar(ctx, "${e.optString("titulo")} chegou ao celular (conferido).", false, chave.hashCode())
                    }
                } else {
                    locais.descartar(chave)  // cópia diferente do aprovado: baixa de novo na próxima rodada
                }
                continue
            }
            if (locais.baixando(chave)) continue
            if (locais.falhou(chave)) locais.descartar(chave)
            if (locais.arquivo(chave) == null) {
                val j = Jogo(chave, e.optString("titulo"), e.optString("console_nome", e.optString("console")), null, false,
                    emptyMap(), bytes, e.optString("extensao"))
                locais.baixar(j)
            }
        }
        return feitas
    }
}

class EntregasWorker(ctx: Context, p: WorkerParameters) : CoroutineWorker(ctx, p) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val api = Api(applicationContext)
        if (!api.pareado) return@withContext Result.success()
        try { Entregas.processar(applicationContext, api); Result.success() } catch (e: Exception) { Result.retry() }
    }

    companion object {
        fun agendar(ctx: Context) {
            val wm = WorkManager.getInstance(ctx)
            wm.enqueueUniquePeriodicWork("entregas", ExistingPeriodicWorkPolicy.KEEP,
                PeriodicWorkRequestBuilder<EntregasWorker>(15, TimeUnit.MINUTES).build())
            wm.enqueueUniqueWork("entregas-agora", ExistingWorkPolicy.REPLACE, OneTimeWorkRequestBuilder<EntregasWorker>().build())
        }
    }
}
