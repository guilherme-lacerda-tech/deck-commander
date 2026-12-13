package br.deckcommander.mobile

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.UUID

/**
 * Cliente da Commander API v1 (dc/api.py no Deck). Mesmas regras do bot do Telegram: o app não decide nada sozinho,
 * só mostra e pede. O token fica no armazenamento privado do app (nenhum outro app lê).
 * O catálogo é guardado em cache (arquivo privado) para abrir sem internet (pedido Mobile §27).
 */
class Api(private val ctx: Context) {
    private val prefs = ctx.getSharedPreferences("commander", Context.MODE_PRIVATE)

    var servidor: String
        get() = prefs.getString("servidor", PADRAO) ?: PADRAO
        set(v) = prefs.edit().putString("servidor", v.trim().trimEnd('/')).apply()

    val token: String? get() = prefs.getString("token", null)
    val nomeAparelho: String? get() = prefs.getString("dispositivo", null)
    val pareado: Boolean get() = token != null

    class Erro(val codigo: Int, msg: String) : Exception(msg)

    companion object {
        // vazio: o dono digita o IP do Deck no Tailscale (funciona com o "Use Tailscale DNS" desligado)
        const val PADRAO = ""

        /** Só o Deck pela rede Tailscale (100.64.0.0/10, *.ts.net, steamdeck) ou o próprio aparelho. */
        fun enderecoPermitido(url: String): Boolean {
            val host = runCatching { URL(url).host }.getOrNull()?.lowercase() ?: return false
            if (host == "steamdeck" || host == "127.0.0.1" || host.endsWith(".ts.net")) return true
            val p = host.split(".").mapNotNull { it.toIntOrNull() }
            return p.size == 4 && p[0] == 100 && p[1] in 64..127 && p.all { it in 0..255 }
        }
    }

    private fun chamar(metodo: String, rota: String, corpo: JSONObject? = null): JSONObject {
        if (!enderecoPermitido(servidor)) {
            throw Erro(0, "Use o endereço do Deck no Tailscale (ex.: http://100.x.x.x:8766; o IP aparece no app do Tailscale)")
        }
        val c = URL(servidor + rota).openConnection() as HttpURLConnection
        c.requestMethod = metodo
        c.connectTimeout = 6000
        c.readTimeout = if (rota.startsWith("/v1/streaming")) 120000 else 20000
        token?.let { c.setRequestProperty("Authorization", "Bearer $it") }
        if (corpo != null) {
            c.doOutput = true
            c.setRequestProperty("Content-Type", "application/json")
            c.setRequestProperty("Idempotency-Key", UUID.randomUUID().toString())
            c.outputStream.use { it.write(corpo.toString().toByteArray()) }
        }
        val codigo = c.responseCode
        val texto = (if (codigo < 400) c.inputStream else c.errorStream)?.bufferedReader()?.use { it.readText() } ?: "{}"
        val json = runCatching { JSONObject(texto) }.getOrDefault(JSONObject())
        if (codigo >= 400) throw Erro(codigo, json.optString("erro", json.optString("mensagem", "erro $codigo")))
        return json
    }

    fun parear(codigo: String): String {
        val r = chamar("POST", "/v1/parear", JSONObject().put("codigo", codigo.trim()))
        prefs.edit().putString("token", r.getString("token")).putString("dispositivo", r.getString("dispositivo")).apply()
        return r.getString("dispositivo")
    }

    fun esquecer() = prefs.edit().remove("token").remove("dispositivo").apply()

    fun dispositivos(): List<Aparelho> {
        val a = chamar("GET", "/v1/dispositivos").getJSONArray("dispositivos")
        return (0 until a.length()).map { Aparelho.de(a.getJSONObject(it)) }
    }

    /** Biblioteca do servidor; sem conexão, a última cópia salva (com aviso na tela). */
    fun biblioteca(q: String = ""): Pair<List<Jogo>, Boolean> {
        val cache = File(ctx.filesDir, "biblioteca.json")
        return try {
            val r = chamar("GET", "/v1/biblioteca?limite=500&q=" + URLEncoder.encode(q, "UTF-8"))
            if (q.isBlank()) cache.writeText(r.toString())
            Jogo.lista(r.getJSONArray("jogos")) to false
        } catch (e: Exception) {
            if (!cache.exists()) throw e
            val todos = Jogo.lista(JSONObject(cache.readText()).getJSONArray("jogos"))
            todos.filter { q.isBlank() || it.titulo.contains(q, ignoreCase = true) } to true
        }
    }

    fun jogo(chave: String): Jogo = Jogo.de(chamar("GET", "/v1/jogo/" + java.net.URLEncoder.encode(chave, "UTF-8").replace("+", "%20")))

    fun oQueJogar(): List<Jogo> = Jogo.lista(chamar("GET", "/v1/oquejogar?n=8").getJSONArray("jogos"))

    fun instalar(chave: String, destino: String): String =
        chamar("POST", "/v1/instalar", JSONObject().put("chave", chave).put("destino", destino)).optString("mensagem")

    /** Acorda o PC e espera o Sunshine (o Deck faz o trabalho). Devolve a mensagem ou lança Erro. */
    fun prepararStreaming(): String = chamar("POST", "/v1/streaming/preparar", JSONObject().put("espera_s", 90)).optString("mensagem")

    fun marcar(chave: String, estado: String): String =
        chamar("POST", "/v1/marcar", JSONObject().put("chave", chave).put("estado", estado)).optString("mensagem")

    fun avisos(desde: Double): JSONObject = chamar("GET", "/v1/web/avisos?desde=$desde")

    /** Entregas pedidas no Commander PARA ESTE celular (o Deck filtra pelo token do aparelho). */
    fun entregas(): JSONObject = chamar("GET", "/v1/entregas")
    fun confirmarEntrega(id: String, sha256: String, bytes: Long): JSONObject =
        chamar("POST", "/v1/entregas/confirmar", JSONObject().put("id", id).put("sha256", sha256).put("bytes", bytes))

    /** Estado deste celular para o /dispositivos do bot (só o que o Android mostra sem permissão especial). */
    fun publicarBatimento(info: JSONObject) {
        val id = nomeAparelho ?: return
        chamar("POST", "/v1/batimento", info.put("id", id))
    }
}

data class Aparelho(val id: String, val nome: String, val online: Boolean, val bateria: Int?, val jogos: Int, val espaco: String) {
    companion object {
        fun de(o: JSONObject): Aparelho {
            val arm = o.optJSONArray("armazenamento") ?: JSONArray()
            val espaco = (0 until arm.length()).joinToString(" · ") {
                val a = arm.getJSONObject(it); "${a.optString("onde")} ${a.optInt("livre_gb")} GB livres"
            }
            return Aparelho(o.optString("id"), o.optString("nome", o.optString("id")), o.optBoolean("online"),
                if (o.isNull("bateria")) null else o.optInt("bateria"), o.optInt("jogos"), espaco)
        }
    }
}

data class Jogo(val chave: String, val titulo: String, val console: String, val estado: String?, val favorito: Boolean,
                val aparelhos: Map<String, String>, val tamanho: Long? = null, val extensao: String = "") {
    companion object {
        fun lista(a: JSONArray) = (0 until a.length()).map { de(a.getJSONObject(it)) }
        fun de(o: JSONObject): Jogo {
            val ap = o.optJSONObject("aparelhos") ?: JSONObject()
            return Jogo(o.getString("chave"), o.getString("titulo"), o.optString("console_nome", o.optString("console")),
                if (o.isNull("estado")) null else o.optString("estado"), o.optBoolean("favorito"),
                ap.keys().asSequence().associateWith { ap.getString(it) },
                if (o.isNull("tamanho")) null else o.optLong("tamanho"), o.optString("extensao"))
        }
    }
}
