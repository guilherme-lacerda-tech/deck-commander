package br.deckcommander.mobile

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.app.NotificationCompat
import androidx.core.content.FileProvider
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.concurrent.TimeUnit

/**
 * Atualização pelo próprio app: o Deck publica o APK (dc/app_android.py) em /app/commander.apk com versão e SHA-256
 * em /app/android.json. O app compara com a versão instalada, baixa, confere o hash e entrega ao instalador do
 * Android (o dono confirma na tela do sistema). Mesma assinatura = instala por cima, sem perder nada.
 */
object Atualizador {
    fun versaoInstalada(ctx: Context): Long {
        val p = ctx.packageManager.getPackageInfo(ctx.packageName, 0)
        return if (Build.VERSION.SDK_INT >= 28) p.longVersionCode else @Suppress("DEPRECATION") p.versionCode.toLong()
    }

    fun nomeInstalado(ctx: Context): String = ctx.packageManager.getPackageInfo(ctx.packageName, 0).versionName ?: "?"

    /** Manifesto publicado, só se for mais novo que o instalado. */
    fun novidade(ctx: Context, api: Api): JSONObject? {
        if (!Api.enderecoPermitido(api.servidor)) return null
        val c = URL(api.servidor + "/app/android.json").openConnection() as HttpURLConnection
        c.connectTimeout = 6000; c.readTimeout = 15000
        if (c.responseCode != 200) return null
        val j = JSONObject(c.inputStream.bufferedReader().use { it.readText() })
        return if (j.optLong("versionCode") > versaoInstalada(ctx)) j else null
    }

    /** Baixa, confere o SHA-256 e abre o instalador. Devolve a mensagem para a tela. */
    fun baixarEInstalar(ctx: Context, api: Api): String {
        val info = novidade(ctx, api) ?: return "Este app já está na versão mais nova (${nomeInstalado(ctx)})."
        if (Build.VERSION.SDK_INT >= 26 && !ctx.packageManager.canRequestPackageInstalls()) {
            ctx.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + ctx.packageName))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            return "Permita “instalar apps desconhecidos” para o Deck Commander e toque em Atualizar de novo."
        }
        val pasta = File(ctx.cacheDir, "atualizacao").apply { mkdirs(); listFiles()?.forEach { it.delete() } }
        val apk = File(pasta, "deck-commander-${info.optString("versionName")}.apk")
        val c = URL(api.servidor + "/app/commander.apk").openConnection() as HttpURLConnection
        c.connectTimeout = 6000; c.readTimeout = 60000
        val md = MessageDigest.getInstance("SHA-256")
        c.inputStream.use { ent -> apk.outputStream().use { sai ->
            val buf = ByteArray(1 shl 16)
            while (true) { val n = ent.read(buf); if (n < 0) break; md.update(buf, 0, n); sai.write(buf, 0, n) }
        } }
        val sha = md.digest().joinToString("") { "%02x".format(it) }
        if (sha != info.optString("sha256")) { apk.delete(); return "Download corrompido (hash diferente). Tente de novo." }
        val uri = FileProvider.getUriForFile(ctx, "br.deckcommander.mobile.arquivos", apk)
        ctx.startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/vnd.android.package-archive")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK))
        return "Instalando ${info.optString("versionName")}…"
    }
}

/** Notificações: o mesmo histórico de avisos do Telegram (/v1/web/avisos) + versão nova do app. A cada 15 min. */
class AvisosWorker(ctx: Context, p: WorkerParameters) : CoroutineWorker(ctx, p) {
    override suspend fun doWork(): Result {
        val ctx = applicationContext
        val api = Api(ctx)
        if (!api.pareado) return Result.success()
        val prefs = ctx.getSharedPreferences("commander", Context.MODE_PRIVATE)
        return try {
            val desde = prefs.getFloat("avisos_desde", 0f).toDouble().takeIf { it > 0 } ?: (System.currentTimeMillis() / 1000.0 - 3600)
            val r = api.avisos(desde)
            val lista = r.getJSONArray("avisos")
            for (i in 0 until lista.length()) {
                val a = lista.getJSONObject(i)
                Notificacoes.mostrar(ctx, a.optString("texto"), a.optBoolean("urgente"), (a.optDouble("ts") * 1000).toLong().toInt())
            }
            prefs.edit().putFloat("avisos_desde", r.optDouble("agora", desde).toFloat()).apply()
            Atualizador.novidade(ctx, api)?.let {
                val v = it.optString("versionName")
                if (prefs.getString("app_avisado", "") != v) {
                    Notificacoes.mostrar(ctx, "Nova versão do app ($v): abra o app → Aparelhos → Atualizar.", false, 7)
                    prefs.edit().putString("app_avisado", v).apply()
                }
            }
            Result.success()
        } catch (e: Exception) { Result.retry() }
    }

    companion object {
        fun agendar(ctx: Context) = WorkManager.getInstance(ctx).enqueueUniquePeriodicWork("avisos",
            ExistingPeriodicWorkPolicy.KEEP, PeriodicWorkRequestBuilder<AvisosWorker>(15, TimeUnit.MINUTES).build())
    }
}

object Notificacoes {
    private const val CANAL = "fabrica"
    private const val URGENTE = "urgente"
    fun mostrar(ctx: Context, texto: String, urgente: Boolean, id: Int) {
        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(NotificationChannel(CANAL, "Commander", NotificationManager.IMPORTANCE_DEFAULT))
            nm.createNotificationChannel(NotificationChannel(URGENTE, "Commander — urgente", NotificationManager.IMPORTANCE_HIGH))
        }
        val abrir = PendingIntent.getActivity(ctx, 0, Intent(ctx, MainActivity::class.java).putExtra("aba", "avisos"),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val n = NotificationCompat.Builder(ctx, if (urgente) URGENTE else CANAL)
            .setSmallIcon(android.R.drawable.stat_notify_sync).setContentTitle(if (urgente) "Commander — atenção" else "Commander")
            .setContentText(texto).setStyle(NotificationCompat.BigTextStyle().bigText(texto))
            .setGroup("commander").setAutoCancel(true).setContentIntent(abrir).build()
        runCatching { nm.notify(id, n) }  // sem permissão de notificação: silencioso
    }
}
