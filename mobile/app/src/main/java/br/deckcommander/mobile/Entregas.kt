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

    /** Resultado de uma rodada: quantas confirmou e quantas ainda estão baixando/por baixar. */
    data class Rodada(val feitas: Int, val emAndamento: Int)

    private val trava = Any()

    /** Uma rodada por vez (o periódico e o "agora" do WorkManager podem coincidir). */
    fun processar(ctx: Context, api: Api): Rodada = synchronized(trava) { rodada(ctx, api) }

    private fun rodada(ctx: Context, api: Api): Rodada {
        val locais = Locais(ctx, api)
        val resp = api.entregas()
        if (!resp.optBoolean("ok", true)) throw IllegalStateException(resp.optString("erro", "falha ao listar entregas"))
        val lista = resp.optJSONArray("entregas") ?: return Rodada(0, 0)
        var feitas = 0
        var andamento = 0
        for (i in 0 until lista.length()) {
            val e = lista.getJSONObject(i)
            // um item com problema (rede, espaço) não impede os outros; a intenção fica no Deck e volta na próxima rodada
            try {
            val chave = e.getString("chave")
            val bytes = e.getLong("bytes")
            val pronto = locais.pronto(chave)
            if (pronto != null) {
                if (pronto.length() == bytes && sha256(pronto) == e.getString("sha256")) {
                    val r = api.confirmarEntrega(e.getString("id"), e.getString("sha256"), bytes)
                    if (r.optBoolean("ok")) {
                        feitas++
                        Notificacoes.mostrar(ctx, "${e.optString("titulo")} chegou ao celular (conferido).", false, chave.hashCode())
                    } else andamento++  // sem ok=true do Deck não conta como entregue: confirma de novo depois
                } else {
                    locais.descartar(chave)  // cópia diferente do aprovado: baixa de novo na próxima rodada
                    andamento++
                }
                continue
            }
            andamento++
            if (locais.baixando(chave)) continue
            if (locais.falhou(chave)) locais.descartar(chave)
            if (locais.arquivo(chave) == null) {
                val j = Jogo(chave, e.optString("titulo"), e.optString("console_nome", e.optString("console")), null, false,
                    emptyMap(), bytes, e.optString("extensao"))
                locais.baixar(j)
            }
            } catch (x: Exception) {
                andamento++
            }
        }
        return Rodada(feitas, andamento)
    }
}

class EntregasWorker(ctx: Context, p: WorkerParameters) : CoroutineWorker(ctx, p) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val api = Api(applicationContext)
        if (!api.pareado) return@withContext Result.success()
        try {
            // ainda baixando: volta em 1 min para confirmar logo que o Android terminar (sem esperar os 15 min)
            if (Entregas.processar(applicationContext, api).emAndamento > 0) depois(applicationContext)
            Result.success()
        } catch (e: Exception) { Result.retry() }
    }

    companion object {
        fun depois(ctx: Context) {
            WorkManager.getInstance(ctx).enqueueUniqueWork("entregas-seguinte", ExistingWorkPolicy.KEEP,
                OneTimeWorkRequestBuilder<EntregasWorker>().setInitialDelay(1, TimeUnit.MINUTES).build())
        }

        fun agendar(ctx: Context) {
            val wm = WorkManager.getInstance(ctx)
            wm.enqueueUniquePeriodicWork("entregas", ExistingPeriodicWorkPolicy.KEEP,
                PeriodicWorkRequestBuilder<EntregasWorker>(15, TimeUnit.MINUTES).build())
            wm.enqueueUniqueWork("entregas-agora", ExistingWorkPolicy.REPLACE, OneTimeWorkRequestBuilder<EntregasWorker>().build())
        }
    }
}
