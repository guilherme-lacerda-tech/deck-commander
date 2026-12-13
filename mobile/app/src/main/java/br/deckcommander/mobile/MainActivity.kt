package br.deckcommander.mobile

import android.content.Context
import android.os.BatteryManager
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.os.StatFs
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

private val Fundo = Color(0xFF0E141B)
private val Cartao = Color(0xFF1B2733)
private val Azul = Color(0xFF1A9FFF)
private val Apoio = Color(0xFF8B929A)
private val Texto = Color(0xFFDCDEDF)

private val ESTADOS = linkedMapOf("jogando" to "Em andamento", "quero" to "Quero jogar", "pausado" to "Pausado",
    "zerado" to "Concluído", "abandonado" to "Abandonado", "arquivado" to "Arquivado")
private val SITUACAO = mapOf("instalado" to "Instalado", "disponivel_para_instalar" to "Pode instalar",
    "compatibilidade_duvidosa" to "Pode instalar (desempenho varia)", "incompativel" to "Não roda",
    "compatibilidade_desconhecida" to "Compatibilidade desconhecida")
private val NOMES = mapOf("deck" to "Steam Deck", "rg505" to "RG505", "pc" to "PC")

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // app aberto = tela acesa (pedido 29/11: esperando download, vendo cutscene). Saiu do app: o Android libera.
        window.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val api = Api(applicationContext)
        Seletor.lancador = registerForActivityResult(androidx.activity.result.contract.ActivityResultContracts.OpenMultipleDocuments()) { uris ->
            val (f, c) = Seletor.destino ?: return@registerForActivityResult
            if (uris.isNotEmpty()) {
                Envio.enfileirar(applicationContext, uris, f, c)
                android.widget.Toast.makeText(this, "${uris.size} arquivo(s) na fila de envio ao Deck", android.widget.Toast.LENGTH_LONG).show()
            }
        }
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 1)
        AvisosWorker.agendar(applicationContext)
        EntregasWorker.agendar(applicationContext)
        setContent {
            MaterialTheme(colorScheme = darkColorScheme(primary = Azul, background = Fundo, surface = Cartao,
                onBackground = Texto, onSurface = Texto)) {
                Surface(Modifier.fillMaxSize(), color = Fundo) { App(api) }
            }
        }
    }
}

private fun batimento(ctx: Context): JSONObject {
    val bm = ctx.getSystemService(Context.BATTERY_SERVICE) as BatteryManager
    val st = StatFs(Environment.getDataDirectory().path)
    return JSONObject().put("nome", "${Build.MANUFACTURER} ${Build.MODEL}").put("so", "Android ${Build.VERSION.RELEASE}")
        .put("tipo", "celular").put("versao_agente", "mobile-" + Atualizador.nomeInstalado(ctx))
        .put("bateria", bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY))
        .put("armazenamento", JSONArray().put(JSONObject().put("onde", "Interno")
            .put("livre_gb", st.availableBytes / 1_000_000_000).put("total_gb", st.totalBytes / 1_000_000_000)))
        .put("jogos", Locais(ctx, Api(ctx)).paraBatimento())  // só o que está de verdade neste celular
}

@Composable
fun App(api: Api) {
    var pareado by remember { mutableStateOf(api.pareado) }
    if (!pareado) Pareamento(api) { pareado = true } else Principal(api) { api.esquecer(); pareado = false }
}

@Composable
fun Pareamento(api: Api, pronto: () -> Unit) {
    var servidor by remember { mutableStateOf(api.servidor) }
    var codigo by remember { mutableStateOf("") }
    var msg by remember { mutableStateOf("") }
    val escopo = rememberCoroutineScope()
    Column(Modifier.fillMaxSize().imePadding().verticalScroll(rememberScrollState()).padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Text("Deck Commander", fontSize = 28.sp, fontWeight = FontWeight.Bold, color = Texto)
        Text("Para ligar este celular: no Telegram, mande /parear poco ao bot e digite o código aqui. " +
            "O celular precisa estar no Tailscale.", color = Apoio)
        OutlinedTextField(servidor, { servidor = it }, label = { Text("Endereço do Deck") }, placeholder = { Text("http://100.x.x.x:8766") }, singleLine = true,
            modifier = Modifier.fillMaxWidth())
        OutlinedTextField(codigo, { codigo = it.filter(Char::isDigit).take(6) }, label = { Text("Código de 6 dígitos") },
            singleLine = true, modifier = Modifier.fillMaxWidth())
        Button(onClick = {
            api.servidor = servidor
            escopo.launch {
                msg = "Conectando…"
                msg = try {
                    withContext(Dispatchers.IO) { api.parear(codigo) }; pronto(); ""
                } catch (e: Exception) { "Não deu: ${e.message}" }
            }
        }, enabled = codigo.length == 6) { Text("Parear") }
        if (msg.isNotEmpty()) Text(msg, color = Apoio)
    }
}

@Composable
fun Principal(api: Api, sair: () -> Unit) {
    val ctx = androidx.compose.ui.platform.LocalContext.current
    var aba by remember { mutableIntStateOf(0) }
    var aberto by remember { mutableStateOf<Jogo?>(null) }
    LaunchedEffect(Unit) { withContext(Dispatchers.IO) { runCatching { api.publicarBatimento(batimento(ctx)) } } }
    aberto?.let { j -> BackHandler { aberto = null }; PaginaJogo(api, j) { aberto = null }; return }
    Column(Modifier.fillMaxSize().statusBarsPadding()) {  // sem isso as abas ficavam sob a barra de status (Android 16)
        TabRow(selectedTabIndex = aba, containerColor = Fundo, contentColor = Texto) {
            listOf("Play", "Commander", "Aparelhos").forEachIndexed { i, t ->  // Commander = mesmas telas do Commander Web (paridade)
                Tab(selected = aba == i, onClick = { aba = i }, text = { Text(t) })
            }
        }
        when (aba) {
            0 -> PlayWeb(api) { (ctx as? android.app.Activity)?.moveTaskToBack(true) }
            1 -> PlayWeb(api, "/web/") { aba = 0 }
            else -> Aparelhos(api, sair)
        }
    }
}

@Composable
fun <T> carregar(chave: Any, bloco: suspend () -> T): Triple<T?, String?, () -> Unit> {
    var dado by remember(chave) { mutableStateOf<T?>(null) }
    var erro by remember(chave) { mutableStateOf<String?>(null) }
    var vez by remember(chave) { mutableIntStateOf(0) }
    LaunchedEffect(chave, vez) {
        erro = null
        try { dado = withContext(Dispatchers.IO) { bloco() } } catch (e: Exception) { erro = e.message ?: "sem conexão" }
    }
    return Triple(dado, erro, { vez++ })
}

@Composable
fun Inicio(api: Api, abrir: (Jogo) -> Unit) {
    val (sug, erro, _) = carregar("inicio") { api.oQueJogar() }
    val (aps, _, _) = carregar("inicio-ap") { api.dispositivos() }
    LazyColumn(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        item { Text("Continuar jogando", fontSize = 20.sp, fontWeight = FontWeight.Bold, color = Texto) }
        item {
            when {
                erro != null -> Text("Sem conexão com o Deck ($erro). A Biblioteca mostra a última cópia salva.", color = Apoio)
                sug == null -> Text("Carregando…", color = Apoio)
                else -> LazyRow(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    items(sug) { j -> CapaJogo(j) { abrir(j) } }
                }
            }
        }
        item { Text("Aparelhos", fontSize = 20.sp, fontWeight = FontWeight.Bold, color = Texto) }
        items(aps ?: emptyList()) { a -> LinhaAparelho(a) }
    }
}

@Composable
fun CapaJogo(j: Jogo, onClick: () -> Unit) {
    Column(Modifier.width(150.dp).height(190.dp).background(Cartao, RoundedCornerShape(10.dp)).clickable(onClick = onClick)
        .padding(12.dp), verticalArrangement = Arrangement.SpaceBetween) {
        Text(j.console, color = Azul, fontSize = 12.sp, fontWeight = FontWeight.Bold)
        Text(j.titulo, color = Texto, fontSize = 15.sp, maxLines = 4, overflow = TextOverflow.Ellipsis)
        Text(j.estado?.let { ESTADOS[it] } ?: "", color = Apoio, fontSize = 12.sp)
    }
}

@Composable
fun Biblioteca(api: Api, abrir: (Jogo) -> Unit) {
    var busca by remember { mutableStateOf("") }
    val (r, erro, _) = carregar(busca) { api.biblioteca(busca) }
    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp)) {
        OutlinedTextField(busca, { busca = it }, label = { Text("Buscar na biblioteca") }, singleLine = true,
            modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp))
        when {
            erro != null -> Text("Sem conexão e sem cópia salva: $erro", color = Apoio)
            r == null -> Text("Carregando…", color = Apoio)
            else -> {
                val (jogos, doCache) = r
                Text((if (doCache) "Sem conexão: mostrando a última cópia salva · " else "") + "${jogos.size} jogos",
                    color = Apoio, fontSize = 12.sp)
                LazyColumn(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    items(jogos, key = { it.chave }) { j -> LinhaJogo(j) { abrir(j) } }
                }
            }
        }
    }
}

@Composable
fun LinhaJogo(j: Jogo, onClick: () -> Unit) {
    Row(Modifier.fillMaxWidth().background(Cartao, RoundedCornerShape(8.dp)).clickable(onClick = onClick).padding(12.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(j.titulo, color = Texto, maxLines = 1, overflow = TextOverflow.Ellipsis)
            val onde = j.aparelhos.filterValues { it == "instalado" }.keys.joinToString(" + ") { NOMES[it] ?: it }
            Text("${j.console} · ${onde.ifEmpty { "só no catálogo" }}" + (j.estado?.let { " · ${ESTADOS[it]}" } ?: ""),
                color = Apoio, fontSize = 12.sp, maxLines = 1)
        }
        Text("›", color = Apoio, fontSize = 20.sp)
    }
}

@Composable
fun PaginaJogo(api: Api, j: Jogo, voltar: () -> Unit) {
    var msg by remember { mutableStateOf("") }
    val escopo = rememberCoroutineScope()
    fun fazer(bloco: () -> String) = escopo.launch {
        msg = "Aguarde…"
        msg = try { withContext(Dispatchers.IO) { bloco() } } catch (e: Exception) { e.message ?: "erro" }
    }
    LazyColumn(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { TextButton(onClick = voltar) { Text("‹ Voltar") } }
        item { Text(j.titulo, fontSize = 24.sp, fontWeight = FontWeight.Bold, color = Texto) }
        item { Text(j.console + (j.estado?.let { " · ${ESTADOS[it]}" } ?: ""), color = Apoio) }
        item { Text("Onde está", fontWeight = FontWeight.Bold, color = Texto) }
        items(j.aparelhos.entries.toList()) { (ap, sit) ->
            Row(Modifier.fillMaxWidth().background(Cartao, RoundedCornerShape(8.dp)).padding(12.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(NOMES[ap] ?: ap, color = Texto)
                    Text(SITUACAO[sit] ?: sit, color = Apoio, fontSize = 12.sp)
                }
                // Só a ação que existe de verdade: mandar do Deck para o RG505 (o PC copia quando ele estiver ligado)
                if (ap == "rg505" && sit != "instalado" && sit != "incompativel" && j.aparelhos["deck"] == "instalado") {
                    Button(onClick = { fazer { api.instalar(j.chave, "rg505") } }) { Text("Instalar") }
                }
            }
        }
        item { NesteCelular(api, j) { msg = it } }
        if (j.console == "PC" || j.aparelhos["pc"] == "instalado") item {
            val ctx = androidx.compose.ui.platform.LocalContext.current
            Column(Modifier.fillMaxWidth().background(Cartao, RoundedCornerShape(8.dp)).padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Streaming do PC", color = Texto, fontWeight = FontWeight.Bold)
                Text("O jogo roda no PC; nada é baixado no celular. Use Wi-Fi.", color = Apoio, fontSize = 12.sp)
                Button(onClick = {
                    fazer {
                        val r = api.prepararStreaming()
                        ctx.packageManager.getLaunchIntentForPackage("com.limelight")?.let { ctx.startActivity(it); r }
                            ?: "$r Instale o Moonlight (Play Store) para jogar."
                    }
                }) { Text("Jogar por streaming") }
            }
        }
        item { Text("Marcar como", fontWeight = FontWeight.Bold, color = Texto) }
        item {
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(ESTADOS.entries.toList()) { (k, v) ->
                    FilterChip(selected = j.estado == k, onClick = { fazer { api.marcar(j.chave, k) } }, label = { Text(v) })
                }
            }
        }
        if (msg.isNotEmpty()) item { Text(msg, color = Azul) }
    }
}

@Composable
fun NesteCelular(api: Api, j: Jogo, avisar: (String) -> Unit) {
    val ctx = androidx.compose.ui.platform.LocalContext.current
    val locais = remember { Locais(ctx, api) }
    var vez by remember { mutableIntStateOf(0) }
    val arquivo = remember(vez) { locais.arquivo(j.chave) }
    val baixando = remember(vez) { locais.baixando(j.chave) }
    val pode = j.aparelhos.values.any { it == "instalado" } && j.aparelhos["deck"] == "instalado"
    Column(Modifier.fillMaxWidth().background(Cartao, RoundedCornerShape(8.dp)).padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Neste celular", color = Texto, fontWeight = FontWeight.Bold)
        when {
            arquivo != null -> {
                Text("Instalado · ${"%.1f".format(arquivo.length() / 1e9)} GB", color = Apoio, fontSize = 12.sp)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = { locais.abrir(j.chave)?.let { ctx.startActivity(it) } }) { Text("Jogar") }
                    OutlinedButton(onClick = { avisar(locais.liberar(j.chave)); vez++ }) { Text("Liberar espaço") }
                }
            }
            baixando -> Text("Baixando… o Android avisa quando terminar.", color = Apoio, fontSize = 12.sp)
            pode && j.tamanho != null -> Button(onClick = { avisar(locais.baixar(j)); vez++ }) {
                Text("Baixar neste celular (${"%.1f".format(j.tamanho / 1e9)} GB)")
            }
            else -> Text("Para baixar aqui, o jogo precisa estar no Deck como um arquivo só.", color = Apoio, fontSize = 12.sp)
        }
    }
}

@Composable
fun LinhaAparelho(a: Aparelho) {
    Column(Modifier.fillMaxWidth().background(Cartao, RoundedCornerShape(8.dp)).padding(12.dp)) {
        Text(a.nome + if (a.online) " — ligado" else " — desligado", color = if (a.online) Texto else Apoio)
        Text("${a.jogos} jogos" + (a.bateria?.let { " · bateria $it%" } ?: "") +
            (if (a.espaco.isNotEmpty()) " · ${a.espaco}" else ""), color = Apoio, fontSize = 12.sp)
    }
}

@Composable
fun Aparelhos(api: Api, sair: () -> Unit) {
    val (aps, erro, recarregar) = carregar("aparelhos") { api.dispositivos() }
    LazyColumn(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (erro != null) item { Text("Sem conexão: $erro", color = Apoio) }
        items(aps ?: emptyList()) { LinhaAparelho(it) }
        item { Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = recarregar) { Text("Atualizar") }
            OutlinedButton(onClick = sair) { Text("Desparear este celular") }
        } }
        item { AtualizarApp(api) }
        item { Text("Este celular: ${api.nomeAparelho} · servidor ${api.servidor}", color = Apoio, fontSize = 12.sp) }
    }
}

object Seletor {
    var lancador: androidx.activity.result.ActivityResultLauncher<Array<String>>? = null
    var destino: Pair<String, String>? = null
    fun abrir(fonte: String, caminho: String) { destino = fonte to caminho; lancador?.launch(arrayOf("*/*")) }
}

@Composable
fun AtualizarApp(api: Api) {
    val ctx = androidx.compose.ui.platform.LocalContext.current
    var msg by remember { mutableStateOf("Versão ${Atualizador.nomeInstalado(ctx)}") }
    val escopo = rememberCoroutineScope()
    Column(Modifier.fillMaxWidth().background(Cartao, RoundedCornerShape(8.dp)).padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("App", color = Texto, fontWeight = FontWeight.Bold)
        Text(msg, color = Apoio, fontSize = 12.sp)
        Button(onClick = { escopo.launch { msg = "Procurando…"; msg = withContext(Dispatchers.IO) {
            runCatching { Atualizador.baixarEInstalar(ctx, api) }.getOrElse { "Não deu: ${it.message}" } } } }) { Text("Atualizar app") }
    }
}
