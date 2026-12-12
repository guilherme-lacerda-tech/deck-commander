package br.deckcommander.mobile

import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import java.net.URL
import kotlin.concurrent.thread

/**
 * Commander Play dentro do app: o MESMO frontend do Deck (dc/play/ servido pela Commander API), numa WebView.
 * O app só acrescenta o que é do celular: o token do pareamento e as ações "Baixar no celular" e "Jogar por
 * streaming". Só abre páginas do próprio Deck (Api.enderecoPermitido); qualquer outro link vai para o navegador.
 */
class PonteApp(private val ctx: Context, private val api: Api, private val telaAcesa: (Boolean) -> Unit = {}) {
    private val ui = Handler(Looper.getMainLooper())
    private fun aviso(msg: String) = ui.post { Toast.makeText(ctx, msg, Toast.LENGTH_LONG).show() }

    @JavascriptInterface
    fun token(): String = api.token ?: ""

    @JavascriptInterface
    fun versao(): String = Atualizador.nomeInstalado(ctx) + " (" + Atualizador.versaoInstalada(ctx) + ")"

    @JavascriptInterface
    fun atualizar() {
        aviso("Procurando versão nova…")
        thread { aviso(runCatching { Atualizador.baixarEInstalar(ctx, api) }.getOrElse { "Não deu: ${it.message}" }) }
    }

    /** Abre o seletor do Android (vários arquivos) e envia ao Deck, na pasta escolhida no Commander. */
    @JavascriptInterface
    fun enviarArquivos(fonte: String, caminho: String) {
        ui.post { Seletor.abrir(fonte, caminho) }
    }

    @JavascriptInterface
    fun baixarArquivo(fonte: String, caminho: String, nome: String) {
        runCatching { Envio.baixar(ctx, api, fonte, caminho, nome) }.onFailure { aviso("Não deu: ${it.message}") }
    }

    /** Vídeo tocando (trailer, cutscene): tela não apaga, como no YouTube. Parou/pausou: volta ao normal. */
    @JavascriptInterface
    fun telaLigada(ligada: Boolean) {
        ui.post { telaAcesa(ligada) }
    }

    @JavascriptInterface
    fun baixarNoCelular(chave: String) {
        aviso("Conferindo o espaço…")
        thread {
            aviso(runCatching { Locais(ctx, api).baixar(api.jogo(chave)) }.getOrElse { "Não deu: ${it.message}" })
        }
    }

    /** "instalado", "baixando" ou "" — para a página mostrar "Jogar no celular" ou o andamento. */
    @JavascriptInterface
    fun noCelular(chave: String): String {
        val l = Locais(ctx, api)
        return when {
            l.arquivo(chave) != null && !l.baixando(chave) -> "instalado"
            l.baixando(chave) -> "baixando"
            else -> ""
        }
    }

    /** Abre o jogo deste celular direto no emulador do console. */
    @JavascriptInterface
    fun jogarNoCelular(chave: String) {
        val i = Locais(ctx, api).abrir(chave)
        if (i == null) {
            aviso("Esse jogo ainda não está neste celular.")
            return
        }
        ui.post { ctx.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
    }

    @JavascriptInterface
    fun jogarStreaming() {
        aviso("Acordando o PC e preparando o streaming (até 90 s)…")
        thread {
            val r = runCatching { api.prepararStreaming() }.getOrElse { "Não deu: ${it.message}" }
            aviso(r)
            ctx.packageManager.getLaunchIntentForPackage("com.limelight")?.let {
                it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK); ctx.startActivity(it)
            } ?: aviso("Instale o Moonlight para jogar por streaming.")
        }
    }
}

@SuppressLint("SetJavaScriptEnabled")
@Composable
fun PlayWeb(api: Api, caminho: String = "/play/", sairDaAba: () -> Unit) {
    val ctx = LocalContext.current
    val web = remember(caminho) {
        WebView(ctx).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            setBackgroundColor(0xFF0A0D12.toInt())
            addJavascriptInterface(PonteApp(ctx.applicationContext, api) { keepScreenOn = it }, "DCApp")
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, req: WebResourceRequest): Boolean {
                    val url = req.url.toString()
                    if (Api.enderecoPermitido(url) && URL(url).host == URL(api.servidor).host) return false
                    runCatching { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
                    return true
                }
            }
            if (Api.enderecoPermitido(api.servidor)) loadUrl(api.servidor + caminho)
        }
    }
    BackHandler {
        web.evaluateJavascript("(typeof voltarApp === 'function') ? voltarApp() : 'sair'") { r ->
            if (r.contains("sair")) sairDaAba()
        }
    }
    DisposableEffect(web) { onDispose { web.keepScreenOn = false } }  // saiu da aba: nunca deixa a tela presa acesa
    AndroidView(factory = { web }, modifier = Modifier.fillMaxSize())
}
