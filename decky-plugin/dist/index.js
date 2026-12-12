// Deck Commander — plugin do Decky (JS puro, sem build).
// Cria atalhos ao vivo com a API interna do Steam (a mesma do "Adicionar jogo não-Steam"), aplica as
// capas, mantém as coleções por console/loja (o TabMaster acompanha coleções ao vivo) e se autocorrige:
// se um atalho que ele criou sumir (ex.: reinício antes de o Steam gravar), ele recria sozinho.
// Se VOCÊ remover um atalho dele pelo Steam (estava lá nesta sessão e sumiu), isso é respeitado: não volta.
// Só remove atalhos criados por ele, e só quando pedido (/remover no bot).
const manifest = {"name":"Deck Commander"};
const conn = window.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit;
if (!conn) {
    throw new Error('[Deck Commander] loader API indisponível');
}
let api;
try {
    api = conn.connect(2, manifest.name);
}
catch {
    api = conn.connect(1, manifest.name);
}
const call = api.call;
const toaster = api.toaster;
const definePlugin = (fn) => (...args) => fn(...args);
const h = SP_REACT.createElement;

// ELibraryAssetType do Steam: 0 capa vertical, 1 fundo (hero), 2 logo, 3 capa horizontal
const ASSET = { p: 0, hero: 1, logo: 2, wide: 3 };
const unquote = (s) => (s || "").replace(/^"(.*)"$/, "$1");
const CYCLE_MS = 10000;
const STARTUP_GRACE_MS = 45000; // o Steam ainda carrega a biblioteca logo depois de ligar

let busy = false;
let timer = null;
let loadedAt = Date.now();
let lastLog = [];
// Trava contra duplicação: game_id -> AppID criado nesta sessão. Só impede criar de novo enquanto aquele
// atalho AINDA existe (jogo removido e baixado de novo na mesma sessão volta normalmente).
const addedThisSession = new Map();
const seenThisSession = new Set();  // AppIDs vistos existindo nesta sessão (sumiu depois = remoção do usuário)

function note(msg) {
    lastLog = [new Date().toLocaleTimeString() + " " + msg, ...lastLog].slice(0, 8);
}

// Pronto = biblioteca carregada (há apps na coleção "todos") e passou a carência de inicialização.
function steamReady() {
    try {
        const all = collectionStore.allAppsCollection || collectionStore.allGamesCollection;
        return Date.now() - loadedAt > STARTUP_GRACE_MS && all && all.allApps && all.allApps.length > 0;
    } catch (e) {
        return false;
    }
}

const exists = (appid) => !!(appid && appStore.GetAppOverviewByAppID(appid));

async function addOne(it) {
    const appid = await SteamClient.Apps.AddShortcut(it.name, unquote(it.exe), unquote(it.start_dir), it.launch_options);
    if (typeof appid !== "number" || !appid) {
        throw new Error("o Steam não devolveu o AppID");
    }
    // garante nome/caminho/opções exatos (o AddShortcut pode derivar o nome do executável)
    SteamClient.Apps.SetShortcutName(appid, it.name);
    SteamClient.Apps.SetShortcutExe(appid, it.exe);
    SteamClient.Apps.SetShortcutStartDir(appid, it.start_dir);
    SteamClient.Apps.SetAppLaunchOptions(appid, it.launch_options);
    for (const [kind, path] of Object.entries(it.art || {})) {
        try {
            const img = await call("read_art", path);
            if (img && ASSET[kind] !== undefined) {
                await SteamClient.Apps.SetCustomArtworkForApp(appid, img.data, img.ext, ASSET[kind]);
            }
        } catch (e) {
            note("capa falhou: " + it.name);
        }
    }
    return appid;
}

async function processQueue() {
    const items = (await call("get_pending")) || [];
    for (const it of items) {
        const prev = addedThisSession.get(it.game_id);
        if (prev && exists(prev)) { // já criado (o registro é que não chegou ao backend): só registra de novo
            try { await call("report", it.game_id, prev, ""); } catch (e) { /* tenta no próximo ciclo */ }
            continue;
        }
        try {
            const appid = await addOne(it);
            addedThisSession.set(it.game_id, appid);
            seenThisSession.add(appid);
            await call("report", it.game_id, appid, "");
            await remember(it);
            retroPendente = 12;  // jogo retrô novo ganha os botões de trás nos próximos ~2 min
            note("adicionado: " + it.name);
            toaster.toast({ title: "Deck Commander", body: it.name + " adicionado à biblioteca" });
        } catch (e) {
            await call("report", it.game_id, 0, String(e));
            note("erro: " + it.name + " — " + e);
        }
    }
}

// Autocorreção: atalho criado por nós que não existe mais no Steam é recriado (uma vez por ciclo).
// guarda o item para a autocorreção (backend novo); com backend antigo apenas ignora
async function remember(it) {
    try { await call("remember_item", it.game_id, it); } catch (e) { /* backend antigo */ }
}

// "Gerenciar → Remover jogo não Steam" no menu do jogo: pergunta NA TELA, como o "Desinstalar" do Steam, se
// apaga os arquivos também (vão para a quarentena por 30 dias). O bot não pergunta de novo pelo Telegram.
async function perguntarApagar(gid, nome) {
    const W = window.DFL || {};
    if (!W.showModal || !W.ConfirmModal) return;  // sem os componentes: o bot pergunta pelo Telegram
    let plano;
    try { plano = await painel("remover", { gid }); } catch (e) { return; }
    if (!plano || !plano.ok) return;
    try { await painel("removido_perguntado", { gid }); } catch (e) { /* o bot pergunta */ }
    W.showModal(SP_REACT.createElement(W.ConfirmModal, {
        strTitle: "Desinstalar " + nome + "?",
        strDescription: "Você tirou o jogo da biblioteca. Quer apagar os arquivos também e liberar o espaço?\n\n"
            + plano.texto.replace(/^Remover[^\n]*\n/, "").replace(/• atalho sai do Steam \(ao vivo\)\n?/, ""),
        strOKButtonText: "Apagar os arquivos",
        strCancelButtonText: "Manter os arquivos",
        onOK: async () => {
            const r = await painel("remover", { gid, confirmar: true });
            toaster.toast({ title: "Deck Commander", body: r && r.ok ? nome + " desinstalado (30 dias na quarentena)"
                : "Não deu para apagar: " + ((r && r.erro) || "erro") });
        },
    }));
}

async function reconcile() {
    let done;
    try { done = (await call("get_done")) || {}; } catch (e) { return; } // backend antigo: sem autocorreção
    for (const [gid, v] of Object.entries(done)) {
        if (!v.appid || !v.item) continue;
        if (exists(v.appid)) { seenThisSession.add(v.appid); continue; }
        if (seenThisSession.has(v.appid)) { // existia há pouco e sumiu: o usuário removeu pelo Steam
            try { await call("mark_removed", gid); note("removido por você: " + v.item.name); } catch (e) { /* backend antigo */ }
            perguntarApagar(gid, v.item.name);
            continue;
        }
        try {
            if (addedThisSession.has("re:" + gid)) continue; // recria no máximo 1x por sessão
            addedThisSession.set("re:" + gid, 0);
            const appid = await addOne(v.item);
            addedThisSession.set(gid, appid);
            seenThisSession.add(appid);
            await call("report", gid, appid, "");
            retroPendente = 12;
            note("recriado: " + v.item.name);
        } catch (e) {
            note("falha ao recriar " + gid + ": " + e);
        }
    }
}

// Jogo que não abriu (o Steam não mostra o motivo): o dc-launch deixa a explicação e ela vira aviso na tela.
async function showLaunchError() {
    let msg;
    try { msg = await call("get_launch_error"); } catch (e) { return; } // backend antigo
    if (msg && typeof msg === "object") {  // aviso com título próprio (ex.: emulador atualizado)
        toaster.toast({ title: msg.title, body: msg.message, duration: 8000 });
        note("aviso: " + msg.message);
    } else if (msg) {
        toaster.toast({ title: "Deck Commander — o jogo não abriu", body: msg, duration: 8000 });
        note("não abriu: " + msg);
    }
}

// Remoções pedidas pelo /remover (só atalhos criados pelo Deck Commander: exe = dc-launch).
async function processRemovals() {
    let list;
    try { list = (await call("get_removals")) || []; } catch (e) { return; } // backend antigo
    for (const r of list) {
        const id = Number(r.appid) >>> 0;  // o AppID pode ter sido guardado com sinal (negativo): normaliza
        let ov = appStore.GetAppOverviewByAppID(id);
        if (!ov && r.name) ov = appStore.allApps.find((a) => a.display_name === r.name && a.app_type === 1073741824) || null;
        try {
            if (!ov) { note("não achei o atalho de " + r.game_id + " para remover (fica na fila)"); continue; }
            SteamClient.Apps.RemoveShortcut(ov.appid);
            seenThisSession.delete(ov.appid);
            await call("removal_done", r.game_id, r.appid);
            note("removido: " + (ov ? ov.display_name : r.game_id));
            if (ov) toaster.toast({ title: "Deck Commander", body: ov.display_name + " removido da biblioteca" });
        } catch (e) {
            note("falha ao remover " + r.game_id + ": " + e);
        }
    }
}

// Coleções do Steam por console/loja. Só ACRESCENTA jogos; nunca remove nada de coleção nenhuma.
async function syncCollections() {
    const spec = (await call("get_collections")) || {};
    const exact = new Set(spec.__exato__ || []);  // coleções que espelham a lista exatamente (ex.: "Em português")
    const ids = {};
    for (const [name, appids] of Object.entries(spec)) {
        if (name.startsWith("__")) continue;
        let col = collectionStore.GetUserCollectionsByName(name)[0];
        if (!col) {
            col = collectionStore.NewUnsavedCollection(name, undefined, []);
            await col.Save();
            col = collectionStore.GetUserCollectionsByName(name)[0] || col;
            note("coleção criada: " + name);
        }
        const missing = appids.filter((a) => !col.apps.has(a)).map((a) => appStore.GetAppOverviewByAppID(a)).filter(Boolean);
        if (missing.length) {
            col.AsDragDropCollection().AddApps(missing);
            await col.Save();
            note(name + ": +" + missing.length);
        }
        if (exact.has(name)) {
            const want = new Set(appids);
            const extra = [...col.apps.keys()].filter((a) => !want.has(a)).map((a) => appStore.GetAppOverviewByAppID(a)).filter(Boolean);
            if (extra.length) {
                col.AsDragDropCollection().RemoveApps(extra);
                await col.Save();
                note(name + ": -" + extra.length);
            }
        }
        ids[name] = col.id;
    }
    await call("set_collection_ids", ids);
}

// Falha real 11/11/2026: a cópia PT-BR do Castlevania virou atalho novo e ficou sem L4/R4/L5/R5 (turbo e salvar
// "pararam"). Depois de ligado uma vez, todo jogo retrô novo ganha o modelo sozinho.
// O backend só devolve jogo que NUNCA recebeu o modelo (layout que você trocar depois é respeitado).
// Bateria (revisão 12/11/2026): antes abria um Python a cada minuto, até jogando. Agora só quando entra atalho
// novo, ao ligar, e uma checagem de segurança a cada 30 min.
// retroPendente = quantos ciclos ainda tentar (o Steam grava o shortcuts.vdf no disco com atraso)
let retroPendente = 1;
let retroConta = 0;
async function retroBotoes() {
    if (retroPendente <= 0 && ++retroConta % 180 !== 0) return;
    if (retroPendente > 0) retroPendente--;
    const r = await call("painel", "retro_jogos", {});
    if (!r || !r.ok || !r.modelo || !(r.appids || []).length) return;
    escolherModelo(r.appids, r.modelo);
    note("botões de trás aplicados em " + r.appids.length + " jogo(s)");
}

async function cycle(force) {
    if (busy || (!force && !steamReady())) return;
    busy = true;
    for (const [label, fn] of [["avisos", showLaunchError], ["remoções", processRemovals], ["fila", processQueue], ["autocorreção", reconcile], ["coleções", syncCollections], ["botões de trás", retroBotoes]]) {
        try {
            await fn();
        } catch (e) {
            note("erro (" + label + "): " + e);
        }
    }
    busy = false;
}

function runningAppId() {
    // jogo aberto agora (o painel do Deck abre por cima do jogo)
    try {
        const r = (window.DFL && window.DFL.Router) || (window.DeckyPluginLoader && window.DeckyPluginLoader.router);
        const a = r && r.MainRunningApp;
        if (a && a.appid) return a.appid;
    } catch (e) { /* sem jogo aberto */ }
    try {
        const apps = window.SteamUIStore && window.SteamUIStore.RunningApps;
        if (apps && apps.length) return apps[0].appid;
    } catch (e) { /* idem */ }
    return null;
}

const NOMES = { bateria: "🔋 Bateria", equilibrado: "⚖️ Equilibrado", qualidade: "✨ Qualidade" };
const NIVEL = (n) => (n === 1 ? "nativo" : n + "x");

function Btn(props) {
    return h("button", {
        className: "DialogButton",
        style: Object.assign({ margin: "2px", padding: "4px 8px", minWidth: "0", fontSize: "12px",
            outline: props.on ? "2px solid #1a9fff" : "none" }, props.style || {}),
        onClick: props.onClick,
    }, props.children);
}

function DesempenhoPanel() {
    const [g, setG] = SP_REACT.useState(null);
    const [adv, setAdv] = SP_REACT.useState(false);
    const [msg, setMsg] = SP_REACT.useState("");
    const load = async () => setG(await call("panel", runningAppId()));
    SP_REACT.useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t); }, []);
    const act = async (fn, ...args) => { setMsg(await call(fn, ...args) || ""); await load(); };
    const row = (t, s) => h("div", { style: Object.assign({ padding: "3px 0", fontSize: "12px" }, s || {}) }, t);
    if (!g) return row("carregando…");
    if (!g.game_id) return row("Abra um jogo (ou jogue um) para ajustar a qualidade dele aqui.");
    const out = [h("div", { style: { fontWeight: "bold", fontSize: "13px", padding: "4px 0" } }, g.title || g.game_id)];
    if (g.live && g.live.message) out.push(row(g.live.message, { color: "#ffb74d", whiteSpace: "pre-wrap" }));
    if (!g.supported) {
        out.push(row("Este console ainda não tem ajuste de qualidade (roda na resolução do emulador)."));
    } else {
        const fase = { subindo: "calibrando: sobe um nível a cada medição lisa", fixo: "calibrado",
            manual: "manual (você escolheu)" }[g.auto_fase] || "calibra na primeira abertura";
        out.push(row("Qualidade: " + (g.override ? NIVEL(g.override) : "padrão") + " — " + fase +
            (g.trava_em ? " · travou em " + NIVEL(g.trava_em) : "")));
        out.push(h("div", null,
            h(Btn, { on: g.auto, onClick: () => act("set_auto", g.game_id) }, "🤖 Automático"),
            h(Btn, { onClick: () => act("calibrate", g.game_id) }, "Calibrar agora")));
    }
    if (g.history && g.history.length) {
        out.push(row("Últimas partidas:", { marginTop: "6px", fontWeight: "bold" }));
        g.history.forEach((t) => out.push(row(t, { whiteSpace: "pre-wrap", opacity: 0.9 })));
    } else {
        out.push(row("Ainda sem medição deste jogo.", { opacity: 0.8 }));
    }
    out.push(h(Btn, { style: { marginTop: "6px" }, onClick: () => setAdv(!adv) }, adv ? "Fechar avançado" : "Avançado…"));
    if (adv) {
        if (g.supported) {
            out.push(row("Fixar manualmente (desliga o automático deste jogo):"));
            out.push(h("div", null, ...g.presets.map((p) => h(Btn, { key: p, on: !g.auto && g.game_preset === p,
                onClick: () => act("set_game_preset", g.game_id, p) }, NOMES[p]))));
            out.push(row("Resolução exata deste jogo:"));
            out.push(h("div", null, ...g.levels.map((n) => h(Btn, { key: n, on: g.override === n,
                onClick: () => act("set_game_level", g.game_id, n) }, NIVEL(n)))));
            out.push(row("Padrão de TODOS os jogos deste console:"));
            out.push(h("div", null, ...g.presets.map((p) => h(Btn, { key: p, on: g.console_preset === p,
                onClick: () => act("set_console_preset", g.console, p) }, NOMES[p]))));
        }
        out.push(h(Btn, { on: g.measure, onClick: () => act("set_measure", !g.measure) },
            g.measure ? "Medir desempenho: ligado" : "Medir desempenho: desligado"));
    }
    if (msg) out.push(row(msg, { color: "#8bc34a" }));
    return h("div", null, ...out);
}

// Situação dos atalhos criados pelo plugin + desempenho do jogo aberto (tela "Biblioteca e desempenho").
function AtalhosPanel() {
    const [st, setSt] = SP_REACT.useState(null);
    const refresh = async () => setSt(await call("get_status"));
    SP_REACT.useEffect(() => { refresh(); }, []);
    const row = (t) => h("div", { style: { padding: "4px 0", fontSize: "13px" } }, t);
    return h("div", { style: { padding: "8px 16px" } },
        row(st ? ("Na fila: " + st.pending + " · na biblioteca: " + st.added) : "carregando…"),
        st && st.errors.length ? row("Com erro: " + st.errors.join(", ")) : null,
        row(steamReady() ? "Steam pronto" : "aguardando o Steam terminar de carregar…"),
        h("button", {
            className: "DialogButton",
            style: { marginTop: "8px" },
            onClick: async () => { await cycle(true); await refresh(); },
        }, "Verificar agora"),
        ...lastLog.map(row),
        h("div", { style: { borderTop: "1px solid #ffffff30", marginTop: "10px", paddingTop: "6px" } },
            h("div", { style: { fontWeight: "bold", fontSize: "14px" } }, "Desempenho e qualidade"),
            h(DesempenhoPanel, null)));
}

// ================================================================================================
// Interface completa (usável só com o controle): cada tela chama dc/painel.py pelo backend (main.py).
// ================================================================================================
const D = window.DFL || {};
const TEM_DFL = !!(D.PanelSection && D.PanelSectionRow && D.ButtonItem && D.ToggleField && D.TextField && D.DropdownItem);

const API_PAINEL = 2;  // contrato com dc/painel.py (OE-13-5): versões diferentes = aviso claro, não erro estranho
async function painel(acao, args) {
    try {
        return (await call("painel", acao, Object.assign({ _api: API_PAINEL }, args || {}))) || { ok: false, erro: "sem resposta do plugin" };
    } catch (e) {
        return { ok: false, erro: "o plugin não respondeu (" + e + ")" };
    }
}

// Visual 2.0 (28/11/2026, pedido do dono: "tirar a cara de IA"): sem emoji em títulos, botões e avisos; textos curtos;
// menu no estilo das telas do próprio Steam (título, uma linha cinza de apoio e seta). Emoji que ainda vier do backend
// é tirado aqui, num lugar só, para todas as telas mudarem juntas.
const RX_EMOJI = /[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{2190}-\u{21FF}\u{2300}-\u{23FF}\u{1F1E6}-\u{1F1FF}\uFE0F\u200D\u20E3]/gu;
const semEmoji = (t) => typeof t === "string" ? t.replace(RX_EMOJI, "").replace(/ {2,}/g, " ").trim() : t;
const COR = { texto: "#dcdedf", apoio: "#8b929a", azul: "#1a9fff", ok: "#5ba32b", aviso: "#d8a03a", erro: "#e0574f",
    trilho: "rgba(255,255,255,0.10)" };
const Sec = (title, ...kids) => h(D.PanelSection, { title: semEmoji(title) }, ...kids.flat(2).filter(Boolean));
const Row = (child, key) => h(D.PanelSectionRow, { key }, child);
// Texto: também é uma "parada" do direcional (Focusable). Sem isso a seta pula de botão em botão e o texto entre
// eles nunca entra na tela. Quebra palavra/caminho comprido em vez de cortar.
const ESTILO_TXT = { fontSize: "13px", whiteSpace: "pre-wrap", overflowWrap: "anywhere", wordBreak: "break-word",
    padding: "4px 2px", lineHeight: "1.4" };
const Txt = (t, style, key) => Row(D.Focusable
    ? h(D.Focusable, { style: Object.assign({}, ESTILO_TXT, style || {}), onActivate: () => {} }, semEmoji(t))
    : h("div", { style: Object.assign({}, ESTILO_TXT, style || {}) }, semEmoji(t)), key);
const Bt = (label, onClick, opts, key) => Row(h(D.ButtonItem, Object.assign({ layout: "below", onClick }, opts || {}), semEmoji(label)), key);
// Item de menu: título, uma linha de apoio e seta (como as listas do próprio Steam)
const Item = (titulo, apoio, onClick, key, destaque) => Row(h(D.ButtonItem, { layout: "below", onClick },
    h("div", { style: { display: "flex", alignItems: "center", width: "100%", textAlign: "left", gap: "10px" } },
        h("div", { style: { flex: 1, minWidth: 0 } },
            h("div", { style: { fontSize: "15px", color: COR.texto } }, titulo,
                destaque ? h("span", { style: { marginLeft: "8px", fontSize: "11px", padding: "1px 6px", borderRadius: "8px",
                    background: COR.aviso, color: "#1b1f24", fontWeight: 600 } }, destaque) : null),
            apoio ? h("div", { style: { fontSize: "12px", color: COR.apoio, marginTop: "2px", whiteSpace: "nowrap",
                overflow: "hidden", textOverflow: "ellipsis" } }, apoio) : null),
        h("div", { style: { color: COR.apoio, fontSize: "18px" } }, "›"))), key);
// Ícone do plugin (SVG na cor do tema, no lugar do emoji): controle simples
const IconePlugin = () => h("svg", { viewBox: "0 0 24 24", width: "1em", height: "1em", fill: "currentColor" },
    h("path", { d: "M7 6h10a5 5 0 0 1 4.9 6l-.9 4.6a2.5 2.5 0 0 1-4.3 1.2L14.6 16H9.4l-2.1 1.8a2.5 2.5 0 0 1-4.3-1.2L2.1 12A5 5 0 0 1 7 6zm0 3v1.5H5.5v1.5H7v1.5h1.5V12H10v-1.5H8.5V9H7zm9.5.5a1 1 0 1 0 0 2 1 1 0 0 0 0-2zm-2 2a1 1 0 1 0 0 2 1 1 0 0 0 0-2z" }));
const Toggle = (label, checked, onChange, description) => Row(h(D.ToggleField, { label, checked: !!checked, onChange, description }));
const Campo = (label, value, onChange, opts) => Row(h(D.TextField, Object.assign({ label, value: value || "",
    onChange: (e) => onChange(e.target.value) }, opts || {})));
// Rótulo numa linha e a lista embaixo, com a largura toda: ao lado do rótulo o painel cortava o nome ("God of …",
// visto no Deck 14/11/2026; "childrenLayout" não é aceito pela lista do Decky e espremia o rótulo).
// (medido no Deck: a lista é um BUTTON.DialogButton dentro de 4 DIVs; o nome fica em .DialogDropDown_CurrentDisplay)
const CSS_LISTA = ".dc-lista *{max-width:100%;min-width:0;box-sizing:border-box}" +
    ".dc-lista .DialogDropDown_CurrentDisplay{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}";
const Lista = (label, opcoes, sel, onChange) => Row(h("div", { className: "dc-lista", style: { width: "100%", minWidth: 0 } },
    h("style", null, CSS_LISTA),
    h("div", { style: { fontSize: "14px", padding: "6px 0 2px" } }, label),
    h(D.DropdownItem, { rgOptions: opcoes, selectedOption: sel, strDefaultLabel: "Escolha…",
        onChange: (o) => onChange(o.data), childrenContainerWidth: "max" })));
// Barra de progresso própria: o texto aparece inteiro (a do Steam corta com "…")
const Barra = (pct, texto, resto, key) => {
    const tem = pct !== null && pct !== undefined;
    const linhas = [h("div", { key: "t", style: { display: "flex", gap: "8px", fontSize: "14px", color: COR.texto } },
        h("span", { style: { flex: 1, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" } }, semEmoji(texto)),
        tem ? h("span", { style: { color: COR.apoio } }, pct + "%") : null)];
    if (tem) linhas.push(h("div", { key: "b", style: { height: "4px", background: COR.trilho, borderRadius: "2px",
        margin: "6px 0 4px" } }, h("div", { style: { width: Math.max(0, Math.min(100, pct)) + "%", height: "100%",
        background: COR.azul, borderRadius: "2px" } })));
    if (resto) linhas.push(h("div", { key: "r", style: { fontSize: "12px", color: COR.apoio } }, semEmoji(resto)));
    return Txt(linhas, null, key);
};
const Qr = (src) => src ? Row(h("img", { src, style: { width: "220px", height: "220px", display: "block",
    margin: "6px auto", imageRendering: "pixelated", background: "#fff" } })) : null;
const Msg = (m) => m ? Txt(m.erro ? m.erro : m.texto, { color: m.erro ? COR.erro : COR.ok }) : null;
const Carregando = (d) => !d ? Txt("Carregando…", { color: COR.apoio }) : (!d.ok ? Txt(d.erro, { color: COR.erro }) : null);

function confirmar(titulo, texto, okTxt, onOK) {
    if (!D.showModal || !D.ConfirmModal) { onOK(); return; }
    D.showModal(h(D.ConfirmModal, { strTitle: titulo, strDescription: texto, strOKButtonText: okTxt || "Confirmar",
        strCancelButtonText: "Cancelar", onOK }));
}

// Dados de uma ação (recarrega a cada `cada` ms enquanto a tela está aberta)
function useDados(acao, args, cada) {
    const [d, setD] = SP_REACT.useState(null);
    const vivo = SP_REACT.useRef(true);
    const carregar = async () => { const r = await painel(acao, args); if (vivo.current) setD(r); return r; };
    SP_REACT.useEffect(() => {
        vivo.current = true;
        carregar();
        const t = cada ? setInterval(carregar, cada) : null;
        return () => { vivo.current = false; if (t) clearInterval(t); };
    }, []);
    return [d, carregar];
}

// Executa uma ação com mensagem de resultado; trava os botões enquanto roda
function useAcao(recarregar) {
    const [msg, setMsg] = SP_REACT.useState(null);
    const [ocupado, setOcupado] = SP_REACT.useState(false);
    const fazer = async (acao, args) => {
        setOcupado(true);
        setMsg({ texto: "Aguarde…" });
        const r = await painel(acao, args);
        setOcupado(false);
        setMsg(r.ok ? { texto: r.texto || "Feito." } : { erro: r.erro });
        if (recarregar) await recarregar();
        return r;
    };
    return [msg, ocupado, fazer, setMsg];
}

const semAcento = (s) => (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
const filtrar = (jogos, busca) => {
    const q = semAcento(busca).split(/\s+/).filter(Boolean);
    return jogos.filter((j) => { const t = semAcento(j.titulo + " " + j.console); return q.every((w) => t.includes(w)); });
};
const opcoesJogos = (jogos) => jogos.slice(0, 150).map((j) => ({ data: j.gid, label: j.titulo + " (" + j.console + ")" }));

// ---- 1. Início / Status -------------------------------------------------------------------------
// ---- Ícones: desenhados para o painel, 24x24, traço 1.6, mesma geometria (nada de emoji) ---------------------------
const ICONES = {
    download: "M12 4v11M7.5 10.5 12 15l4.5-4.5M5 19.5h14",
    traducao: "M4 6h9M8.5 4v2M6 6c.8 3.3 3.2 6 6.5 7.5M11 6c-.8 3.3-3.2 6-6.5 7.5M13 20l3.5-8 3.5 8M14.2 17.5h4.6",
    alerta: "M12 4.5 20.5 19h-17L12 4.5zM12 10v4M12 16.6v.1",
    partida: "M7.5 8h9a4.5 4.5 0 0 1 4.4 5.4l-.6 3a2 2 0 0 1-3.5.8L15 15H9l-1.8 2.2a2 2 0 0 1-3.5-.8l-.6-3A4.5 4.5 0 0 1 7.5 8zM8 10.5v3M6.5 12h3M15.5 11.2v.1M17.5 13v.1",
    aparelhos: "M3.5 7h12v10h-12zM18 9.5h2.5v7H18M7.5 20h4",
    atualizar: "M19.5 12a7.5 7.5 0 1 1-2.2-5.3M19.5 4.5v4.5H15",
    retro: "M12 4v8M9.5 4.5h5M12 12a5 5 0 0 0-5 5v1.5h10V17a5 5 0 0 0-5-5zM5 20.5h14",
    cheats: "M14.5 4.5 19.5 9.5M5 19l9.5-9.5M12.5 7l4.5 4.5M5 5v2M4 6h2M17.5 16v2M16.5 17h2",
    saves: "M5 4.5h11l3 3V19.5H5zM8 4.5V9h7V4.5M8 19.5v-5h8v5",
    detonado: "M5 5.5A2 2 0 0 1 7 3.5h12v14H7a2 2 0 0 0-2 2zM5 19.5a2 2 0 0 0 2 2h12M9 7.5h6M9 10.5h4",
    qualidade: "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",
    musica: "M9 17.5V6l10-2v11.5M9 17.5a2.5 2.5 0 1 1-2.5-2.5A2.5 2.5 0 0 1 9 17.5zM19 15.5a2.5 2.5 0 1 1-2.5-2.5 2.5 2.5 0 0 1 2.5 2.5z",
    buscar: "M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.5 15.5 20 20",
    biblioteca: "M4.5 5h3v14h-3zM9.5 5h3v14h-3zM14.5 6l2.9-.8 3.6 13.5-2.9.8z",
    transferir: "M4 8.5h13M13.5 5l3.5 3.5-3.5 3.5M20 15.5H7M10.5 12 7 15.5l3.5 3.5",
    desinstalar: "M4.5 6.5h15M9.5 6.5V4.5h5v2M6.5 6.5l1 13h9l1-13M10 10.5v6M14 10.5v6",
    pc: "M3.5 5h17v11h-17zM9 20h6M12 16v4",
    conquistas: "M7.5 4.5h9v4a4.5 4.5 0 0 1-9 0zM7.5 6H4.5a3 3 0 0 0 3 4M16.5 6h3a3 3 0 0 1-3 4M12 13v3.5M8.5 20h7M9.5 16.5h5V20h-5z",
    telegram: "M20.5 4.5 3.5 11l6 2.2M20.5 4.5 17.5 19.5l-8-6.3M20.5 4.5 9.5 13.2V18l2.8-2.6",
    familia: "M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3.5 19.5a5.5 5.5 0 0 1 11 0M16 11a2.5 2.5 0 1 0 0-5M17 14a4.5 4.5 0 0 1 3.5 4.5",
    saude: "M3.5 12h4l2-4.5 3.5 9 2-4.5h5.5",
    resumo: "M4.5 6h15v14h-15zM4.5 10h15M8.5 4v4M15.5 4v4M8 13.5h3M8 16.5h6",
    explorar: "M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17zM15.5 8.5l-2 5-5 2 2-5z",
    desejos: "M12 4.5l2.3 4.8 5.2.7-3.8 3.6.9 5.2L12 16.4l-4.6 2.4.9-5.2L4.5 10l5.2-.7z",
    viagem: "M4.5 8h15v11h-15zM9 8V5.5h6V8M4.5 12.5h15",
    sistema: "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 3.5v2.2M12 18.3v2.2M3.5 12h2.2M18.3 12h2.2M6 6l1.6 1.6M16.4 16.4 18 18M6 18l1.6-1.6M16.4 7.6 18 6",
    voltar: "M15 5l-7 7 7 7",
    seta: "M9.5 6l6 6-6 6",
};
const Ic = (nome, cor, tam) => h("svg", { viewBox: "0 0 24 24", width: tam || 20, height: tam || 20, fill: "none",
    stroke: cor || "currentColor", strokeWidth: 1.6, strokeLinecap: "round", strokeLinejoin: "round",
    style: { flex: "none", display: "block" }, "aria-hidden": true }, h("path", { d: ICONES[nome] || ICONES.sistema }));

// Estilo do painel: foco do controle = placa clara invertida (como os botões do Steam), números tabulares
const CSS_PAINEL = `
.dc-ev{display:flex;align-items:center;gap:12px;padding:9px 10px;margin:0 -10px;border-radius:4px;position:relative;color:${COR.texto}}
.dc-ev .dc-t{font-size:14px;line-height:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dc-ev .dc-m{font-size:12px;line-height:16px;color:${COR.apoio};white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dc-ev .dc-v{font-size:13px;font-variant-numeric:tabular-nums;color:${COR.apoio};flex:none}
.dc-ev .dc-bar{position:absolute;left:42px;right:10px;bottom:2px;height:2px;background:${COR.trilho};border-radius:1px;overflow:hidden}
.dc-ev .dc-bar i{display:block;height:100%;background:${COR.azul}}
.dc-grid{display:grid;grid-template-columns:1fr 1fr;gap:6px;width:100%}
.dc-tile{display:flex;align-items:center;gap:10px;min-height:44px;padding:0 10px;border-radius:4px;background:rgba(255,255,255,.06);color:${COR.texto};font-size:13px;line-height:16px}
.dc-tile span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dc-ev.gpfocus,.dc-tile.gpfocus,.dc-head.gpfocus{background:#dcdedf;color:#0e141b}
.dc-ev.gpfocus .dc-m,.dc-ev.gpfocus .dc-v{color:#3d4450}
.dc-ev:focus,.dc-tile:focus,.dc-head:focus{outline:none}
.dc-head{display:flex;align-items:center;gap:8px;padding:6px 10px;margin:0 -10px;border-radius:4px;color:${COR.texto};font-size:15px;font-weight:600}
`;
const Estilo = () => h("style", null, CSS_PAINEL);

// Linha de evento da lista "Agora": ícone, título, detalhe, valor à direita, barra de 2 px colada na base
const Evento = (k, o) => Row(h(D.Focusable || "div", {
    className: "dc-ev", onActivate: o.abrir || (() => {}), onClick: o.abrir || undefined,
},
    Ic(o.icone, o.cor || COR.apoio),
    h("div", { style: { flex: 1, minWidth: 0 } },
        h("div", { className: "dc-t" }, semEmoji(o.titulo)),
        o.detalhe ? h("div", { className: "dc-m" }, semEmoji(o.detalhe)) : null),
    o.valor !== undefined && o.valor !== null ? h("div", { className: "dc-v" }, o.valor) : null,
    o.pct !== undefined && o.pct !== null ? h("div", { className: "dc-bar" }, h("i", { style: { width: Math.max(0, Math.min(100, o.pct)) + "%" } })) : null), k);

const Tile = (k, icone, nome, abrir, destaque) => h(D.Focusable || "div", { key: k, className: "dc-tile", onActivate: abrir, onClick: abrir },
    Ic(icone, destaque ? COR.aviso : null), h("span", null, nome));
const Grade = (tiles, key) => Row(h("div", { className: "dc-grid" }, tiles), key);

function TelaInicio({ ir }) {
    const [d, recarregar] = useDados("status", {}, 10000);
    const [diag, setDiag] = SP_REACT.useState(null);
    const [msg, ocupado, fazer] = useAcao(recarregar);
    const [ctx] = useDados("contexto", { appid: runningAppId() }, 15000);
    const modo = ctx && ctx.ok ? ctx.modo : "nenhum";
    const UTEIS = { switch: ["detonado", "traducao", "qualidade", "atalhos"], retro: ["retro", "cheats", "detonado", "saves"],
        emulador: ["retro", "saves", "detonado", "qualidade"], pc: ["pc", "qualidade", "musica"] };
    const NOMES = { retro: "Retrô", cheats: "Cheats", saves: "Saves", detonado: "Detonado", qualidade: "Qualidade",
        musica: "Música", buscar: "Buscar jogos", downloads: "Downloads", atalhos: "Biblioteca", transferir: "Transferir",
        desinstalar: "Desinstalar", pc: "Jogos do PC", traducao: "Tradução", conquistas: "Conquistas", telegram: "Telegram",
        familia: "Família", saude: "Aparelhos", resumo: "Resumo", desejos: "Desejos", rg505: "Do RG505", explorar: "Explorar", viagem: "Viagem", vault: "Vault" };
    const ICONE = { retro: "retro", cheats: "cheats", saves: "saves", detonado: "detonado", qualidade: "qualidade",
        musica: "musica", buscar: "buscar", downloads: "download", atalhos: "biblioteca", transferir: "transferir",
        desinstalar: "desinstalar", pc: "pc", traducao: "traducao", conquistas: "conquistas", telegram: "telegram",
        familia: "familia", saude: "saude", resumo: "resumo", desejos: "desejos", rg505: "aparelhos", explorar: "explorar", viagem: "viagem", vault: "biblioteca" };
    const GRUPOS = [["Jogar", ["retro", "cheats", "saves", "detonado", "qualidade", "musica"]],
        ["Biblioteca", ["explorar", "buscar", "downloads", "vault", "atalhos", "rg505", "transferir", "desinstalar", "pc"]],
        ["Ecossistema", ["saude", "resumo", "desejos", "viagem", "traducao", "conquistas", "telegram", "familia"]]];
    const perguntas = d && d.ok && d.perguntas ? d.perguntas : 0;
    const doJogo = UTEIS[modo];
    const tiles = (ks) => ks.map((k) => Tile("t" + k, ICONE[k], NOMES[k], () => ir(k), k === "traducao" && perguntas > 0));

    // Lista "Agora": só o que está acontecendo de verdade, na ordem do que pede ação primeiro
    const ev = [];
    if (d && d.ok) {
        if (d.safe_mode) ev.push(Evento("safe", { icone: "alerta", cor: COR.aviso, titulo: "Modo seguro ligado",
            detalhe: "Downloads e automações parados" + (d.safe_motivo ? " · " + d.safe_motivo : "") }));
        if (d.atualizacao) ev.push(Evento("upd", { icone: "atualizar", cor: COR.azul, titulo: "Atualização disponível",
            detalhe: d.atualizacao.resumo, valor: ocupado ? "…" : "Atualizar", abrir: () => !ocupado && fazer("atualizar") }));
        (d.aparelhos || []).filter((a) => a.problemas && a.problemas.length).forEach((a) => ev.push(Evento("ap" + a.id,
            { icone: "alerta", cor: COR.aviso, titulo: a.nome, detalhe: a.problemas[0], abrir: () => ir("saude") })));
        if (perguntas) ev.push(Evento("perg", { icone: "traducao", cor: COR.aviso, titulo: "Tradução esperando você",
            detalhe: perguntas + (perguntas > 1 ? " perguntas" : " pergunta"), abrir: () => ir("traducao") }));
        if (d.erro_downloads) ev.push(Evento("erdl", { icone: "alerta", cor: COR.aviso, titulo: "Downloads sem resposta", detalhe: d.erro_downloads }));
        d.downloads.filter((x) => !x.concluido).forEach((x) => ev.push(Evento("d" + x.hash, { icone: "download", cor: COR.azul,
            titulo: x.nome, detalhe: x.estado + (x.eta_min ? " · faltam ~" + x.eta_min + " min" : ""), valor: (x.pct || 0) + "%",
            pct: x.pct, abrir: () => ir("downloads") })));
        if (d.downloads_pausados_energia) ev.push(Evento("en", { icone: "download", titulo: "Downloads esperando a tomada", detalhe: d.motivo_energia }));
        d.traducoes.forEach((t) => ev.push(Evento("tr" + t.op, { icone: "traducao", cor: COR.azul, titulo: t.titulo,
            detalhe: "Tradução · " + t.status + (t.eta ? " · " + t.eta : ""), valor: t.pct !== null && t.pct !== undefined ? t.pct + "%" : null,
            pct: t.pct, abrir: () => ir("traducao") })));
        if (d.ultima_partida && d.ultima_partida.title) {
            const u = d.ultima_partida;
            ev.push(Evento("up", { icone: "partida", cor: u.verdict === "liso" ? COR.ok : COR.apoio, titulo: u.title,
                detalhe: "Última partida" + (u.minutos ? " · " + Math.round(u.minutos) + " min" : "") + (u.watts_avg ? " · " + u.watts_avg + " W" : ""),
                valor: u.fps_avg ? Math.round(u.fps_avg) + " fps" : null }));
        }
        const ligados = (d.aparelhos || []).filter((a) => a.online).map((a) => a.nome.replace("Anbernic ", ""));
        const espaco = d.espaco.map((e) => (/interna/.test(e.onde) ? "Interno" : /SD/.test(e.onde) ? "SD" : e.onde) + " " + e.livre_gb + " GB").join(" · ");
        ev.push(Evento("deck", { icone: "aparelhos", titulo: "Steam Deck" + (ligados.length ? " + " + ligados.join(", ") : ""),
            detalhe: espaco + " livres", valor: d.bateria !== null && d.bateria !== undefined ? d.bateria + "%" : null, abrir: () => ir("saude") }));
    }
    let diagRows = null;
    if (diag && diag !== "carregando") {
        diagRows = diag.ok
            ? [Txt(diag.problemas.length ? diag.problemas.length + (diag.problemas.length > 1 ? " pontos para ver" : " ponto para ver")
                : "Tudo certo em " + diag.total + " verificações.", { color: diag.problemas.length ? COR.aviso : COR.ok }, "dgt")]
                .concat(diag.problemas.map((p, i) => Evento("dg" + i, { icone: "alerta", cor: COR.aviso, titulo: p.problema,
                    detalhe: p.detalhe + (p.acao ? " — " + p.acao : "") })))
            : Txt(diag.erro, { color: COR.erro });
    }
    return h("div", null, h(Estilo),
        doJogo ? Sec((ctx && ctx.titulo) || "Jogo aberto", Grade(tiles(doJogo), "gj")) : null,
        Sec("Agora", !d ? Txt("Carregando…", { color: COR.apoio }) : (!d.ok ? Txt(d.erro, { color: COR.erro }) : ev), Msg(msg)),
        GRUPOS.map(([t, ks]) => Sec(t, Grade(tiles(ks.filter((k) => !doJogo || !doJogo.includes(k))), "g" + t))),
        Sec("Sistema",
            Bt(diag === "carregando" ? "Verificando…" : "Diagnóstico", async () => { setDiag("carregando"); setDiag(await painel("diagnostico")); },
                { disabled: diag === "carregando" }),
            diagRows,
            d && d.ok ? Toggle("Modo seguro", d.safe_mode, (v) => confirmar(v ? "Ligar o modo seguro?" : "Desligar o modo seguro?",
                v ? "Para os downloads e as automações (nada é apagado). Use se algo estiver dando errado."
                  : "Religa os downloads e as automações.", v ? "Ligar" : "Desligar",
                () => fazer("safe_mode", { ligar: v })), "Pausa as automações sem apagar nada") : null));
}

// ---- Buscar e baixar pelo painel (2.0 §35, melhoria 10): mesma busca do bot; o download é feito pelo bot -------------
function TelaBuscar() {
    const [texto, setTexto] = SP_REACT.useState("");
    const [res, setRes] = SP_REACT.useState(null);
    const [busy, setBusy] = SP_REACT.useState(false);
    const [msg, setMsg] = SP_REACT.useState(null);
    const buscar = async () => {
        setBusy(true); setMsg(null); setRes(null);
        const r = await painel("buscar", { texto });
        setBusy(false);
        if (r.ok) setRes(r); else setMsg({ erro: r.erro });
    };
    const baixar = (x) => confirmar("Baixar no Deck?", x.titulo + (x.tamanho ? " (" + x.tamanho + ")" : "") +
        (x.pacote ? "\n\nÉ um pacote com vários jogos." : "") + "\n\nAntes de começar confiro se cabe no disco.", "Baixar",
        async () => { const r = await painel("buscar_baixar", { i: x.i }); setMsg(r.ok ? { texto: r.texto } : { erro: r.erro }); });
    return h("div", null,
        Sec("Buscar jogos",
            Campo("Nome do jogo (ex.: god psp)", texto, setTexto),
            Bt(busy ? "Buscando… (até 30 s)" : "Buscar", buscar, { disabled: busy || texto.trim().length < 2 }),
            Msg(msg)),
        res ? Sec(res.resultados.length ? res.resultados.length + " resultado(s)" : "Nada encontrado",
            res.fontes ? Txt(res.fontes, { color: COR.apoio, fontSize: "12px" }, "fontes") : null,
            res.resultados.map((x) => Item(x.titulo, [x.console, x.tamanho, x.fonte, x.ptbr ? "PT-BR" : ""].filter(Boolean).join(" · "),
                x.tem ? () => setMsg({ texto: "Esse já está na sua biblioteca." }) : () => baixar(x), "r" + x.i,
                x.tem ? "Você tem" : (x.pacote ? "Pacote" : null)))) : null);
}

// ---- Telas 2.0: saúde, resumo, desejos e viagem (mesmas funções do bot) ----------------------------------------------
const Linhas = (t, key) => Txt((t || "").split("\n").filter((l) => l.trim()).map((l, i) =>
    h("div", { key: i, style: { color: /^(⚠️|•\s*sem|Backup: nenhum)/.test(l.trim()) ? COR.aviso : COR.texto,
        fontSize: l.startsWith("  ") || l.startsWith("•") ? "13px" : "14px", padding: "1px 0" } }, semEmoji(l))), null, key);

function TelaSaude() {
    const [d, recarregar] = useDados("saude");
    return h("div", null, Sec("Saúde dos aparelhos", Carregando(d), d && d.ok ? Linhas(d.texto, "s") : null,
        Bt("Conferir de novo", recarregar)));
}

function TelaResumo() {
    const [d] = useDados("resumo", { dias: 7 });
    return h("div", null, Sec("Resumo da semana", Carregando(d), d && d.ok ? Linhas(d.texto, "r") : null,
        Txt("Chega no Telegram todo domingo às 20h.", { color: COR.apoio, fontSize: "12px" })));
}

function TelaDesejos() {
    const [d, recarregar] = useDados("desejos");
    const [novo, setNovo] = SP_REACT.useState("");
    const [msg, ocupado, fazer] = useAcao(recarregar);
    return h("div", null,
        Sec("Lista de desejos",
            Txt("Confiro 1x por dia e aviso no Telegram quando aparecer fonte ou versão em português.", { color: COR.apoio, fontSize: "12px" }),
            Campo("Jogo (ex.: ghost of sparta psp)", novo, setNovo),
            Bt("Adicionar", () => { fazer("desejos_mudar", { texto: novo }); setNovo(""); }, { disabled: ocupado || novo.trim().length < 2 }),
            Msg(msg)),
        d && d.ok && d.itens.length ? Sec("Na lista", d.itens.map((t, i) => Item(t, "Tocar para tirar da lista",
            () => confirmar("Tirar da lista?", t, "Tirar", () => fazer("desejos_mudar", { texto: t, tirar: true })), "d" + i))) : null);
}

// ---- Explorar: a vitrine ("minha Netflix de jogos"). Nada entra na biblioteca até apertar Baixar ----------
const PRATELEIRAS = [{ data: "aparelhos", label: "Nos seus aparelhos" }, { data: "melhores", label: "Mais bem avaliados" },
    { data: "desejos", label: "Lista de desejos" }];

function FichaJogo({ x, voltar }) {
    const [d, setD] = SP_REACT.useState(null);
    const [fontes, setFontes] = SP_REACT.useState(null);
    const [msg, setMsg] = SP_REACT.useState(null);
    const [busy, setBusy] = SP_REACT.useState(false);
    SP_REACT.useEffect(() => { painel("vitrine_detalhes", { ref: x.ref, titulo: x.titulo, console: x.console }).then(setD); }, []);
    const agir = async () => {
        setBusy(true); setMsg(null);
        const r = await painel("vitrine_baixar", { ref: x.ref });
        setBusy(false);
        if (!r.ok) { setMsg({ erro: r.erro }); return; }
        if (r.resultados) setFontes(r); else setMsg({ texto: r.texto });
    };
    const baixar = (f) => confirmar("Baixar no Deck?", f.titulo + (f.tamanho ? " (" + f.tamanho + ")" : "") + "\n\nFonte: " + f.fonte +
        "\nAntes de começar confiro se cabe no disco.", "Baixar",
        async () => { const r = await painel("buscar_baixar", { i: f.i }); setMsg(r.ok ? { texto: r.texto } : { erro: r.erro }); });
    const sub = [d && d.console, d && d.onde && d.onde.length ? "Em: " + d.onde.join(", ") : null].filter(Boolean).join(" · ");
    return h("div", null,
        Sec("",
            d && d.capa ? Row(h("img", { src: d.capa, style: { width: "150px", display: "block", margin: "4px auto 8px",
                borderRadius: "4px", boxShadow: "0 6px 18px rgba(0,0,0,.45)" } }), "capa") : null,
            Txt(h("div", null, h("div", { style: { fontSize: "16px", fontWeight: 600, lineHeight: 1.25 } }, x.titulo),
                sub ? h("div", { style: { fontSize: "12px", color: COR.apoio, marginTop: "2px" } }, sub) : null), null, "tit"),
            !d ? Txt("Carregando capa e resumo…", { color: COR.apoio, fontSize: "12px" }) : null,
            d && d.tem ? Txt("Você já tem este jogo no Deck.", { color: COR.ok, fontSize: "13px" }) :
                (x.pode === false ? Txt("O Deck ainda não abre este console.", { color: COR.aviso, fontSize: "13px" }) :
                    d ? Bt(busy ? "Procurando… (até 30 s)" : d.acao, agir, { disabled: busy }) : null),
            Msg(msg),
            Bt("Voltar para a lista", voltar)),
        d && d.sobre ? Sec("Sobre", Txt(d.sobre.texto, { fontSize: "13px", lineHeight: 1.45 }),
            Txt("Fonte: " + d.sobre.fonte, { color: COR.apoio, fontSize: "11px" })) : null,
        d && d.ok && !d.sobre ? Sec("Sobre", Txt("Não achei um resumo deste jogo.", { color: COR.apoio, fontSize: "12px" })) : null,
        fontes ? Sec(fontes.resultados.length ? "Onde baixar" : "Nenhuma fonte encontrou este jogo",
            fontes.fontes ? Txt(fontes.fontes, { color: COR.apoio, fontSize: "12px" }, "fontes") : null,
            fontes.resultados.slice(0, 15).map((f) => Item(f.titulo, [f.console, f.tamanho, f.fonte, f.ptbr ? "PT-BR" : ""].filter(Boolean).join(" · "),
                f.tem ? () => setMsg({ texto: "Esse já está na sua biblioteca." }) : () => baixar(f), "f" + f.i,
                f.tem ? "Você tem" : (f.pacote ? "Pacote" : null)))) : null);
}

function TelaExplorar() {
    const [pr, setPr] = SP_REACT.useState("aparelhos");
    const [cons, setCons] = SP_REACT.useState("ps2");
    const [genero, setGenero] = SP_REACT.useState("");
    const [filtro, setFiltro] = SP_REACT.useState("");
    const [d, setD] = SP_REACT.useState(null);
    const [aberto, setAberto] = SP_REACT.useState(null);
    const carregar = async (p, c, g) => { setD(null); setD(await painel("vitrine", { prateleira: p, console: c, genero: g })); };
    SP_REACT.useEffect(() => { carregar(pr, cons, genero); }, [pr, cons]);
    if (aberto) return h(FichaJogo, { x: aberto, voltar: () => setAberto(null) });
    const q = filtro.trim().toLowerCase();
    const itens = d && d.ok ? d.itens.filter((x) => !q || x.titulo.toLowerCase().includes(q)) : [];
    return h("div", null,
        Sec("",
            Txt("Navegue e abra um jogo para ver do que se trata. Só entra na biblioteca quando você apertar Baixar.",
                { color: COR.apoio, fontSize: "12px" }),
            Lista("Prateleira", PRATELEIRAS, pr, setPr),
            pr === "melhores" && d && d.consoles ? Lista("Console", d.consoles, cons, setCons) : null,
            pr === "melhores" ? Campo("Gênero (opcional: rpg, luta, terror, corrida…)", genero, setGenero) : null,
            pr === "melhores" && genero.trim() ? Bt("Filtrar por gênero", () => carregar(pr, cons, genero)) : null,
            d && d.ok && d.itens.length > 8 ? Campo("Procurar nesta prateleira", filtro, setFiltro) : null,
            !d ? Txt(pr === "melhores" ? "Buscando os mais bem avaliados…" : "Carregando…", { color: COR.apoio }) :
                (!d.ok ? Txt(d.erro, { color: COR.erro }) : null)),
        d && d.ok ? Sec(itens.length ? itens.length + " jogo(s)" : "Nada aqui",
            itens.slice(0, 60).map((x, i) => Item(x.titulo, [x.console_nome, x.info].filter(Boolean).join(" · "),
                () => setAberto(x), "v" + i, x.tem ? "Você tem" : null)),
            itens.length > 60 ? Txt("+" + (itens.length - 60) + ": use a busca da prateleira", { color: COR.apoio, fontSize: "12px" }) : null) : null);
}

function TelaRG505() {
    const [d, recarregar] = useDados("rg505_jogos");
    const [filtro, setFiltro] = SP_REACT.useState("");
    const [console_, setConsole] = SP_REACT.useState("todos");
    const [msg, ocupado, fazer] = useAcao(recarregar);
    const itens = d && d.ok ? d.itens : [];
    const consoles = [...new Set(itens.map((x) => x.console_nome))].sort();
    const q = filtro.trim().toLowerCase();
    const vis = itens.filter((x) => (console_ === "todos" || x.console_nome === console_) && (!q || x.titulo.toLowerCase().includes(q)));
    const apoio = (x) => x.pedido === "pendente" || x.pedido === "copiando" ? "Vindo para o Deck…" :
        x.pedido === "erro" ? "Falhou: tocar para tentar de novo" : !x.abre ? "O Deck ainda não abre este console" : x.console_nome;
    return h("div", null,
        Sec("Só no RG505", Carregando(d),
            Txt(itens.length ? `${itens.length} jogos estão no RG505 e não no Deck. Tocar traz a cópia pelo PC, com o RG505 ligado; depois aparece na biblioteca (e fica disponível para o celular).`
                : "Todo jogo do RG505 já está no Deck.", { color: COR.apoio, fontSize: "12px" }),
            itens.length ? Lista("Console", [{ data: "todos", label: "Todos" }, ...consoles.map((c) => ({ data: c, label: c }))], console_, setConsole) : null,
            itens.length ? Campo("Procurar", filtro, setFiltro) : null,
            Msg(msg)),
        vis.length ? Sec(console_ === "todos" ? "Jogos" : console_, vis.slice(0, 60).map((x, i) => Item(x.titulo, apoio(x),
            () => x.abre && x.pedido !== "pendente" && x.pedido !== "copiando" &&
                confirmar("Trazer para o Deck?", x.titulo, "Trazer", () => fazer("rg505_trazer", { titulo: x.titulo })), "r" + i)),
            vis.length > 60 ? Txt(`+${vis.length - 60}: use o filtro`, { color: COR.apoio, fontSize: "12px" }) : null) : null);
}

function TelaViagem() {
    const [d, recarregar] = useDados("viagem");
    const [dias, setDias] = SP_REACT.useState("3");
    const [jogos, setJogos] = SP_REACT.useState("");
    const [res, setRes] = SP_REACT.useState(null);
    const preparar = async () => { setRes({ texto: "Conferindo…" }); const r = await painel("viagem", { dias: parseInt(dias) || 3, jogos }); setRes(r); recarregar(); };
    const fim = async () => { const r = await painel("viagem", { fim: true }); setRes(r); recarregar(); };
    return h("div", null, Sec("Modo viagem",
        d && d.ok && d.ativa ? Txt("Ativo: atualizações automáticas pausadas até a volta.", { color: COR.aviso }) : null,
        Campo("Dias fora", dias, (v) => setDias(v.replace(/\D/g, "").slice(0, 2))),
        Campo("Jogos (opcional, separados por vírgula)", jogos, setJogos),
        Bt("Preparar o Deck", preparar),
        d && d.ok && d.ativa ? Bt("Voltei: desligar o modo viagem", fim) : null,
        res && res.texto ? Linhas(res.texto, "v") : null));
}

function TelaCheats() {
    const [lista] = useDados("cheats_jogos");
    const [gid, setGid] = SP_REACT.useState(null);
    const [d, setD] = SP_REACT.useState(null);
    const [marcados, setMarcados] = SP_REACT.useState(new Set());
    const [msg, setMsg] = SP_REACT.useState(null);
    const abrir = async (g) => {
        setGid(g); setMsg(null); setD(null);
        const r = await painel("cheats", { gid: g });
        setD(r);
        if (r.ok) setMarcados(new Set(r.cheats.filter((c) => c.ativo).map((c) => c.i)));
    };
    const alternar = (i) => { const n = new Set(marcados); n.has(i) ? n.delete(i) : n.add(i); setMarcados(n); };
    const salvar = async () => { const r = await painel("cheats", { gid, ativos: [...marcados] }); setMsg(r.ok ? { texto: r.texto } : { erro: r.erro }); };
    return h("div", null,
        Sec("Cheats (jogos retrô)", Carregando(lista),
            lista && lista.ok ? Lista("Jogo", lista.jogos.map((j) => ({ data: j.gid, label: j.titulo })), gid, abrir) : null,
            Txt("Vale na próxima vez que o jogo abrir. Nomes vêm da base do RetroArch.", { color: COR.apoio, fontSize: "12px" })),
        d ? Sec("Escolha", !d.ok ? Txt(d.erro, { color: COR.aviso }) :
            [d.cheats.slice(0, 80).map((c) => Toggle(c.nome, marcados.has(c.i), () => alternar(c.i))),
             Bt("Salvar", salvar), Msg(msg)]) : null);
}


// ---- 2. Telegram --------------------------------------------------------------------------------
function TelaTelegram() {
    const [d, recarregar] = useDados("telegram");
    const [passo, setPasso] = SP_REACT.useState(null);  // null | {botfather} | {parear}
    const [token, setToken] = SP_REACT.useState("");
    const [msg, ocupado, fazer, setMsg] = useAcao();
    const salvarToken = async () => {
        const t = token;
        setToken("");  // o token não fica guardado na tela
        const r = await fazer("telegram_token", { token: t });
        if (r.ok) { setPasso({ parear: r }); setMsg({ texto: "✅ Bot @" + r.usuario + " configurado." }); recarregar(); }
    };
    const out = [];
    if (!d || !d.ok) out.push(Carregando(d));
    else {
        out.push(Txt(d.configurado ? ("Bot: " + (d.usuario ? "@" + d.usuario + " ✅" : "configurado (sem internet para conferir)"))
            : "Bot: ainda não configurado."));
        out.push(Txt("Celular ligado ao bot: " + (d.pareado ? "sim ✅" : "não") + (d.codigo_aberto ? " · código de pareamento aberto" : "")));
    }
    out.push(Bt(d && d.configurado ? "Configurar outro bot" : "Configurar bot", async () => {
        setMsg(null);
        const r = await painel("telegram_botfather");
        setPasso(r.ok ? { botfather: r } : null);
        if (!r.ok) setMsg({ erro: r.erro });
    }, { disabled: ocupado }));
    if (d && d.configurado) {
        out.push(Bt("Ligar um celular ao bot (QR)", async () => {
            const r = await fazer("telegram_parear");
            if (r.ok) { setPasso({ parear: r }); setMsg(null); }
        }, { disabled: ocupado }));
    }
    if (passo && passo.botfather) {
        out.push(Txt("PASSO 1 de 2 — criar o bot", { fontWeight: "bold" }));
        out.push(Qr(passo.botfather.qr));
        out.push(Txt(passo.botfather.passos));
        out.push(Campo("Token do bot", token, setToken, { bIsPassword: true, description: "Aperte A no campo para abrir o teclado" }));
        out.push(Bt("Salvar token", salvarToken, { disabled: ocupado || token.length < 20 }));
    }
    if (passo && passo.parear) {
        out.push(Txt("PASSO 2 de 2 — ligar o SEU celular", { fontWeight: "bold" }));
        out.push(Qr(passo.parear.qr));
        out.push(Txt(passo.parear.texto));
        out.push(Bt("Já toquei em INICIAR — conferir", async () => { await recarregar(); }));
    }
    out.push(Msg(msg));
    return Sec("Telegram", out);
}

// ---- 3. Downloads -------------------------------------------------------------------------------
function TelaDownloads() {
    const [d, recarregar] = useDados("downloads", {}, 10000);
    const [dups, setDups] = SP_REACT.useState(null);
    const [msg, ocupado, fazer] = useAcao(recarregar);
    const procurar = async () => { setDups({ carregando: true }); setDups(await painel("duplicados")); };
    const alvo = (it) => (it.hash ? { hash: it.hash, nome: it.titulo } : { gid: it.gid });
    const remover = async (it) => {
        const plano = await painel("remover", alvo(it));
        if (!plano.ok) { await fazer("remover", alvo(it)); return; }  // mostra o erro
        confirmar("Remover?", plano.texto, "Remover", async () => {
            await fazer("remover", Object.assign({ confirmar: true }, alvo(it)));
            procurar();
        });
    };
    if (!d || !d.ok) return Sec("Downloads", Carregando(d));
    const out = [];
    if (d.erro_downloads) out.push(Txt("⚠️ " + d.erro_downloads, { color: "#ffb74d" }));
    if (!d.downloads.length) out.push(Txt("Nenhum download na lista."));
    d.downloads.forEach((x) => {
        out.push(Barra(x.pct, x.nome, x.estado + (x.eta_min ? " · faltam ~" + x.eta_min + " min" : "")
            + (x.velocidade_kb ? " · " + x.velocidade_kb + " KB/s" : ""), "b" + x.hash));
        if (!x.concluido) out.push(Bt(x.pausado ? "▶ Retomar este" : "⏸ Pausar este",
            () => fazer(x.pausado ? "downloads_retomar" : "downloads_pausar", { hash: x.hash }), { disabled: ocupado }, "a" + x.hash));
    });
    if (d.downloads.some((x) => !x.concluido)) {
        out.push(Bt("⏸ Pausar todos", () => fazer("downloads_pausar"), { disabled: ocupado }));
        out.push(Bt("▶ Retomar todos", () => fazer("downloads_retomar"), { disabled: ocupado }));
    }
    if (d.downloads.some((x) => x.concluido)) out.push(Bt("🧹 Limpar concluídos da lista", () => confirmar(
        "Limpar a lista de downloads?", "Tira da lista os downloads que já terminaram e já estão na biblioteca. "
        + "Os jogos NÃO são apagados.", "Limpar", () => fazer("downloads_limpar")), { disabled: ocupado }, "limpar"));
    out.push(Toggle("Baixar fora da tomada", d.bateria_permitida, (v) => fazer("bateria", { permitir: v }),
        "Abaixo de " + d.bateria_minima + "% sempre pausa"));
    out.push(Msg(msg));
    const rep = [Bt(dups && dups.carregando ? "Procurando…" : "Procurar jogos repetidos", procurar, { disabled: !!(dups && dups.carregando) })];
    if (dups && dups.ok) {
        rep.push(Txt(dups.texto));
        dups.itens.forEach((it, i) => rep.push(Bt("🗑 Remover: " + it.titulo, () => remover(it), { disabled: ocupado }, "r" + i)));
        if (dups.itens.length) rep.push(Txt("Os arquivos ficam 30 dias na quarentena antes de sumir.", { opacity: 0.8 }));
    } else if (dups && dups.erro) rep.push(Txt("⚠️ " + dups.erro, { color: "#ff8a80" }));
    return h("div", null, Sec("Downloads", out), Sec("Repetidos", rep));
}

// ---- 4. Tradução --------------------------------------------------------------------------------
function TelaTraducao() {
    const [d, recarregar] = useDados("traducao", {}, 15000);
    const [msg, ocupado, fazer] = useAcao(recarregar);
    if (!d || !d.ok) return Sec("Tradução", Carregando(d));
    const per = d.perguntas.length ? Sec("Perguntas", d.perguntas.map((p) => [
        Txt("🧩 " + p.texto, null, "t" + p.op),
        Bt("Sim, traduzir", () => fazer("traducao_responder", { op: p.op, sim: true }), { disabled: ocupado }, "s" + p.op),
        Bt("Não", () => fazer("traducao_responder", { op: p.op, sim: false }), { disabled: ocupado }, "n" + p.op)])) : null;
    const tar = Sec("Tarefas", d.tarefas.length ? d.tarefas.map((t) => [
        Txt(t.linha, null, "l" + t.op),
        t.pode_parar ? Bt("⏹ Parar " + t.titulo, () => confirmar("Parar a tradução?", "O que já foi traduzido fica guardado; "
            + "dá para retomar depois de onde parou.", "Parar", () => fazer("traducao_parar", { op: t.op })), { disabled: ocupado }, "p" + t.op) : null,
        t.pode_retomar ? Bt("▶ Retomar " + t.titulo, () => fazer("traducao_retomar", { op: t.op }), { disabled: ocupado }, "r" + t.op) : null,
    ]).concat([Bt("🧹 Limpar histórico", () => confirmar("Limpar o histórico de traduções?",
        "Tira da lista as tarefas que já acabaram (concluídas, falhas, recusadas). As traduções instaladas continuam "
        + "e nada que esteja rodando ou esperando você é tocado.", "Limpar", () => fazer("traducao_limpar")),
        { disabled: ocupado }, "limpar")]) : Txt("Nenhuma tradução ainda."));
    const jogos = Sec("Não traduzidos", d.nao_traduzidos.length
        ? d.nao_traduzidos.map((j) => Bt("Traduzir: " + j.titulo + " (" + j.console + ")", () => fazer("traduzir", { gid: j.gid }),
            { disabled: ocupado }, j.gid))
        : Txt("Nenhum jogo esperando tradução: tudo em português, traduzido, na fila ou sem tradutor automático."));
    return h("div", null,
        Sec("Tradução",
            Toggle("Traduzir sozinho", d.automatica, (v) => fazer("traducao_automatica", { ligar: v }),
                "Jogo novo que não está em português entra na fila"),
            Msg(msg)),
        per, tar, jogos);
}

// ---- 5. PC --------------------------------------------------------------------------------------
function TelaPC() {
    const [d, recarregar] = useDados("pc");
    const [f, setF] = SP_REACT.useState(null);
    const [msg, ocupado, fazer] = useAcao(recarregar);
    SP_REACT.useEffect(() => {
        if (d && d.ok && !f) setF({ host_casa: d.host_casa, rede_casa: d.rede_casa, mac: d.mac,
            host_tailscale: d.host_tailscale, porteiro: d.porteiro, codigo: "" });
    }, [d]);
    if (!d || !d.ok || !f) return Sec("PC", Carregando(d));
    const set = (k) => (v) => setF(Object.assign({}, f, { [k]: v }));
    return h("div", null,
        Sec("PC",
            Bt("📡 Testar conexão", () => fazer("pc_testar"), { disabled: ocupado }),
            Bt("⏰ Acordar PC", () => fazer("pc_acordar"), { disabled: ocupado }),
            Bt("📺 Jogar na TV (PC na TV)", () => confirmar("Pôr o PC na TV?", "Acorda o PC e muda a imagem dele para a TV "
                + "(só em casa). Para voltar à mesa, use o botão de energia do PC ou o atalho de sempre.", "Pôr na TV",
                () => fazer("pc_tv")), { disabled: ocupado }),
            Bt("🔄 Sincronizar jogos do PC", () => fazer("pc_sincronizar"), { disabled: ocupado }),
            Msg(msg)),
        Sec("Configuração do PC",
            Campo("IP do PC em casa", f.host_casa, set("host_casa"), { description: "ex.: 192.168.0.10" }),
            Campo("Rede de casa", f.rede_casa, set("rede_casa"), { description: "começo do IP, ex.: 192.168.0." }),
            Campo("MAC do PC", f.mac, set("mac"), { description: "ex.: AA:BB:CC:DD:EE:FF (para acordar em casa)" }),
            Campo("IP da Tailscale", f.host_tailscale, set("host_tailscale"), { description: "para jogar fora de casa (opcional)" }),
            Campo("Porteiro (opcional)", f.porteiro, set("porteiro"), { description: "aparelho que acorda o PC, ex.: http://…/acordar" }),
            Campo("Código do porteiro", f.codigo, set("codigo"), { bIsPassword: true,
                description: d.codigo_definido ? "já definido (deixe vazio para manter)" : "opcional" }),
            Bt("💾 Salvar", () => fazer("pc_salvar", f), { disabled: ocupado })),
        Sec("Jogos do PC (" + d.jogos.length + ")", d.jogos.length ? Txt(d.jogos.map((j) => "• " + j).join("\n"))
            : Txt("Nenhum ainda. Com o PC acordado, toque em Sincronizar.")),
        Sec("Fire TV Stick (jogar o PC em outra casa)",
            Txt("No Fire: instale Tailscale (mesma conta) e Moonlight. No Moonlight, adicione o PC pelo IP abaixo; "
                + "ele mostra um PIN de 4 números para digitar no Sunshine do PC (https://localhost:47990 → PIN)."),
            Txt("IP do PC para o Moonlight: " + (d.host_tailscale || "configure o IP da Tailscale acima"), { fontWeight: "bold" }),
            Txt("Guia completo no celular:"), Qr(d.guia_qr)));
}

// ---- 6. Transferências --------------------------------------------------------------------------
// Um sentido da transferência: busca, escolha, "o que vai junto" (tamanho, emulador do outro lado) e confirmar
function BlocoTransferir({ titulo, jogos, preparar, enviar, botao, pergunta, explica, vazio, recarregar }) {
    const [busca, setBusca] = SP_REACT.useState("");
    const [gid, setGid] = SP_REACT.useState(null);
    const [prep, setPrep] = SP_REACT.useState(null);
    const [msg, ocupado, fazer] = useAcao(recarregar);
    const achados = filtrar(jogos, busca);
    const escolher = async (g) => { setGid(g); setPrep({ carregando: true }); setPrep(await painel(preparar, { gid: g })); };
    if (!jogos.length) return Sec(titulo, Txt(vazio));
    return Sec(titulo,
        Campo("Buscar jogo", busca, setBusca, { description: achados.length + " jogo(s)" }),
        Lista("Jogo", opcoesJogos(achados), gid, escolher),
        prep && prep.carregando ? Txt("Vendo o que vai junto…") : null,
        prep && prep.ok ? [Txt("Tamanho: " + prep.tamanho + " em " + prep.arquivos + " arquivos", { fontWeight: "bold" }, "pt"),
            Txt(prep.resumo, { opacity: 0.9 }, "pr"),
            Bt(botao, () => confirmar(pergunta.replace("{jogo}", prep.titulo), explica, "Confirmar",
                () => fazer(enviar, { gid })), { disabled: ocupado }, "pe")] : null,
        prep && prep.erro ? Txt("⚠️ " + prep.erro, { color: "#ff8a80" }) : null,
        Msg(msg));
}

function TelaTransferir() {
    const [d, recarregar] = useDados("transferir", {}, 20000);
    if (!d || !d.ok) return Sec("Transferir jogos", Carregando(d));
    return h("div", null,
        h(BlocoTransferir, { key: "dp", titulo: "Do Deck para o PC", jogos: d.jogos, preparar: "transferir_preparar",
            enviar: "transferir_enviar", botao: "📦 Enviar pro PC", pergunta: "Enviar {jogo} para o PC?",
            explica: "O PC acorda, busca e copia sozinho (confere cada arquivo; instala o emulador no PC se faltar; nada é apagado no Deck).",
            vazio: "Nenhum jogo na biblioteca do Deck.", recarregar }),
        h(BlocoTransferir, { key: "pd", titulo: "Do PC para o Deck", jogos: d.jogos_pc || [], preparar: "trazer_preparar",
            enviar: "trazer_enviar", botao: "📥 Trazer pro Deck", pergunta: "Trazer {jogo} do PC?",
            explica: "O PC acorda e envia sozinho (confere cada arquivo; instala o emulador no Deck se faltar; backup do que já existir; nada é apagado no PC).",
            vazio: "A lista de jogos do PC ainda não chegou (ela vem quando o PC liga).", recarregar }),
        Sec("Fila", d.fila.length ? d.fila.map((e, i) => Txt("• " + (e.direcao === "pc->deck" ? "📥 " : "📦 ") + e.titulo
            + ": " + e.status, null, "f" + i)) : Txt("Nenhuma transferência pedida.")));
}

// ---- 7. Qualidade e controles -------------------------------------------------------------------
// Melhorias dos próprios emuladores (nada é baixado; a ROM não muda) + shaders à noite
function Melhorias() {
    const [d, recarregar] = useDados("melhorias");
    const [msg, ocupado, fazer] = useAcao(recarregar);
    if (!d || !d.ok) return Sec("Melhorias", Carregando(d));
    const nomes = { widescreen: "Tela cheia 16:9", sem_entrelacamento: "Sem tremido (entrelaçamento)" };
    return Sec("Melhorias (dos próprios emuladores)",
        d.emuladores.length ? d.emuladores.map((e) => Object.keys(e.opcoes).map((o) =>
            Toggle(e.nome + ": " + nomes[o], e.opcoes[o], (v) => fazer("melhorias_definir", { emulador: e.emulador, opcao: o, ligar: v }))))
            : Txt("Abra PS1, PS2 ou GameCube uma vez para o emulador criar a configuração."),
        Txt("16:9 usa os patches que o PCSX2/DuckStation/Dolphin já trazem; em alguns jogos a imagem pode esticar — é só desligar.",
            { opacity: 0.8 }),
        Toggle("Shaders à noite", d.shaders_noite, (v) => fazer("melhorias_definir", { shaders_noite: v }),
            "De madrugada, na tomada e sem jogo: abre cada jogo novo ~1 min para não engasgar na 1ª vez"),
        Msg(msg));
}

// Jogos que são de outro programa (EmuDeck/RetroDECK): o usuário escolhe por console o que entra na Steam
const BibliotecaOutros = (b, fazer) => {
    if (!b || !b.outro_gerenciador) return null;
    const fora = b.fora_por_console || {}, imp = b.importar || {}, nomes = b.labels || {};
    const consoles = Array.from(new Set(Object.keys(fora).concat(Object.keys(imp).filter((c) => imp[c]))));
    return Sec("Jogos do " + b.outro_gerenciador,
        [Txt("Os jogos que já estavam no " + b.outro_gerenciador + " não entram sozinhos na biblioteca da Steam "
            + "(os arquivos continuam onde estão). Escolha os consoles que você quer ver nas abas:", { opacity: 0.8 }, "bh")]
            .concat(consoles.length ? consoles.map((c) => Bt((imp[c] ? "Tirar da biblioteca: " : "Trazer para a biblioteca: ")
                + (nomes[c] || c) + (fora[c] ? " (" + fora[c] + " jogos)" : ""),
                () => fazer("biblioteca_importar", { console: c, ligar: !imp[c] }), {}, "b" + c))
                : [Txt("Nenhum jogo de outro programa encontrado.", null, "bn")]));
};

// Ports nativos (jogos que a comunidade transformou em programa de PC) e outros jogos não-Steam: escolher a aba
function PortsNativos() {
    const [d, recarregar] = useDados("ports");
    const [msg, ocupado, fazer] = useAcao(recarregar);
    const [nome, setNome] = SP_REACT.useState(null);
    if (!d || !d.ok) return Sec("Ports nativos e jogos não-Steam", Carregando(d));
    if (!d.jogos.length) return Sec("Ports nativos e jogos não-Steam",
        Txt("Nenhum jogo não-Steam além dos do Deck Commander. Port nativo (jogo que a comunidade fez para PC): "
            + "adicione na Steam como jogo não-Steam e ele aparece aqui para você escolher a aba do console.", { opacity: 0.8 }));
    const j = d.jogos.find((x) => x.nome === nome);
    return Sec("Ports nativos e jogos não-Steam",
        Txt("Escolha o jogo e a aba de console em que ele deve aparecer (ex.: um port nativo de um jogo de Switch).",
            { opacity: 0.8 }, "ph"),
        Lista("Jogo", d.jogos.map((x) => ({ data: x.nome, label: x.nome + (x.console ? " — " + x.console : "") })), nome, setNome),
        j ? Lista("Aba", [{ data: "", label: "(nenhuma)" }].concat(d.consoles.map((c) => ({ data: c.id, label: c.label }))),
            j.console, (c) => fazer("ports_definir", { nome: j.nome, console: c })) : null,
        Msg(msg));
}

// ---- Conquistas (RetroAchievements) -----------------------------------------------------------------
function TelaConquistas() {
    const [d, recarregar] = useDados("conquistas");
    const [msg, ocupado, fazer] = useAcao(recarregar);
    const [usuario, setUsuario] = SP_REACT.useState("");
    const [chave, setChave] = SP_REACT.useState("");
    if (!d || !d.ok) return Sec("Conquistas", Carregando(d));
    if (!d.ligado) return h("div", null,
        Sec("Ligar sua conta do RetroAchievements",
            Txt("Mostra aqui o progresso dos seus jogos retrô e quais você já masterizou (todas as conquistas no "
                + "hardcore). Precisa do seu usuário e da sua Web API Key: no site retroachievements.org → Settings → "
                + "Keys → Web API Key. A chave só lê o seu progresso; não entra na sua conta.", { opacity: 0.85 }, "ci"),
            Campo("Usuário do RetroAchievements", usuario, setUsuario),
            Campo("Web API Key", chave, setChave, { bIsPassword: true }),
            Bt(ocupado ? "Conferindo…" : "Ligar", () => fazer("conquistas_salvar", { usuario, chave }),
                { disabled: ocupado || !usuario || !chave }, "cs"),
            Msg(msg)),
        Sec("Para ganhar conquistas",
            Txt("Entre na sua conta UMA vez dentro de cada emulador (modo Desktop): RetroArch → Configurações → "
                + "Conquistas; DuckStation, PCSX2, PPSSPP e Dolphin → Configurações → Conquistas (Achievements).",
                { opacity: 0.85 })));
    const jogos = d.jogos || [];
    return h("div", null,
        Sec("🏆 " + d.usuario,
            d.erro ? Txt("⚠️ " + d.erro, { color: "#ffb74d" }) : null,
            d.aviso ? Txt("⚠️ " + d.aviso, { color: "#ffb74d" }) : null,
            !d.erro ? Txt(d.pontos + " pontos (" + d.pontos_reais + " reais)" + (d.posicao ? " · posição " + d.posicao : "")
                + " · " + d.masterizados + " jogo(s) masterizado(s)") : null),
        Sec("Jogos recentes", jogos.length
            ? jogos.map((j) => Barra(j.pct, (j.masterizado ? "👑 " : j.completo ? "✅ " : "") + j.titulo,
                j.console + " · " + Math.max(j.feitos, j.hardcore) + "/" + j.total + " conquistas"
                + (j.hardcore ? " · hardcore " + j.hardcore : "") + (j.ultimo ? " · jogado em " + j.ultimo : ""), "j" + j.id))
            : Txt("Nenhum jogo com conquistas ainda. Entre na conta dentro do emulador e jogue.")),
        Sec("Conta", Bt("Desligar a conta deste Deck", () => fazer("conquistas_sair"), { disabled: ocupado }, "cx"), Msg(msg)));
}

function TelaQualidade() {
    const [d, recarregar] = useDados("qualidade", {}, 10000);
    const [busca, setBusca] = SP_REACT.useState("");
    const [gid, setGid] = SP_REACT.useState(null);
    const [msg, ocupado, fazer] = useAcao(recarregar);
    if (!d || !d.ok) return Sec("Qualidade", Carregando(d));
    const achados = filtrar(d.jogos, busca);
    const j = d.jogos.find((x) => x.gid === gid);
    const faltam = d.controles.filter((c) => !c.ok);
    return h("div", null,
        d.ao_vivo && d.ao_vivo.message ? Sec("Alerta de desempenho", Txt(d.ao_vivo.message, { color: "#ffb74d" })) : null,
        Sec("Perfil de imagem (todos os jogos)",
            Lista("Perfil", Object.keys(d.perfis || {}).map((k) => ({ data: k, label: d.perfis[k] })), d.perfil,
                (k) => fazer("perfil_definir", { perfil: k })),
            Txt("Vale ao abrir o jogo (com o jogo aberto, feche e abra de novo).", { opacity: 0.8 })),
        (d.emuladores || []).length ? Sec("Emulador de cada console",
            [Txt("Qual emulador abre os jogos de cada console (vale a partir do próximo jogo):", { opacity: 0.8 }, "eh")]
                .concat(d.emuladores.map((e) => e.opcoes.length > 1
                    ? Lista(e.label, e.opcoes.map((n) => ({ data: n, label: n })), e.atual,
                        (n) => fazer("emulador_definir", { console: e.console, nome: n }))
                    : Txt(e.label + ": " + e.atual, null, "e" + e.console))).concat([Msg(msg)])) : null,
        BibliotecaOutros(d.biblioteca, fazer),
        h(PortsNativos, { key: "ports" }),
        Sec("Qualidade por jogo",
            Campo("Buscar jogo", busca, setBusca, { description: achados.length + " jogo(s)" }),
            Lista("Jogo", opcoesJogos(achados), gid, setGid),
            j ? Lista("Resolução", j.niveis.map((n) => ({ data: n, label: n })), j.atual,
                (n) => fazer("qualidade_definir", { gid: j.gid, nivel: n })) : null,
            j ? Txt("Agora: " + j.atual + ". Vale a partir da próxima vez que abrir o jogo.") : null,
            Txt("Jogo pesado ou com gráfico estranho: escolha nativo. Padrão = o do console.", { opacity: 0.8 }),
            Msg(msg)),
        h(Melhorias, { key: "mel" }),
        Sec("Botões A / B / X / Y", (d.layouts || []).length
            ? [Txt("Escolha como os botões funcionam em cada console:", null, "lh")].concat((d.layouts || []).map((l) =>
                Lista(l.emulador, Object.keys(l.opcoes).map((k) => ({ data: k, label: l.opcoes[k] })), l.atual,
                    (m) => fazer("controle_definir", { id: l.id, modo: m }))))
            : Txt("Nenhum emulador com escolha de botões aberto ainda (abra um jogo de Switch uma vez).")),
        Sec("Controles", faltam.length
            ? [Txt("Estes emuladores precisam que você escolha o controle UMA vez (no modo Desktop: abra o emulador → "
                + "Controles → escolha o controle do Deck):", null, "ch")].concat(faltam.map((c, i) => Txt("⚠️ " + c.emulador, null, "c" + i)))
            : Txt("✅ Todos os emuladores já reconhecem o controle.")));
}

// ---- 8. Desinstalar jogos (como o "Desinstalar" do Steam: sai da biblioteca e libera o espaço) ---------------
function TelaDesinstalar() {
    const [d, recarregar] = useDados("desinstalar_lista");
    const [busca, setBusca] = SP_REACT.useState("");
    const [gid, setGid] = SP_REACT.useState(null);
    const [msg, ocupado, fazer] = useAcao(recarregar);
    const desinstalar = async (g) => {
        const plano = await painel("remover", { gid: g });
        if (!plano.ok) { await fazer("remover", { gid: g }); return; }  // mostra o erro
        confirmar("Desinstalar?", plano.texto, "Desinstalar", async () => {
            await fazer("remover", { gid: g, confirmar: true });
            setGid(null);
        });
    };
    if (!d || !d.ok) return Sec("Desinstalar jogos", Carregando(d));
    const achados = filtrar(d.jogos, busca);
    const j = d.jogos.find((x) => x.gid === gid);
    const lixo = d.tirados.filter((t) => !t.substituido);
    return h("div", null,
        Sec("Desinstalar jogos",
            Txt("Tira o jogo da biblioteca e libera o espaço. Por segurança os arquivos ficam 30 dias na quarentena "
                + "(dá para desfazer) e depois somem sozinhos.", { opacity: 0.85 }),
            Campo("Buscar jogo", busca, setBusca, { description: achados.length + " jogo(s)" }),
            Lista("Jogo", opcoesJogos(achados), gid, setGid),
            j ? Bt("🗑️ Desinstalar " + j.titulo, () => desinstalar(j.gid), { disabled: ocupado }, "d") : null,
            Msg(msg)),
        Sec("Tirados do Steam, mas ainda ocupando espaço", lixo.length
            ? lixo.map((t) => [
                Txt(t.titulo + " (" + t.console + ")", null, "t" + t.gid),
                Bt("🗑️ Apagar os arquivos", () => desinstalar(t.gid), { disabled: ocupado }, "a" + t.gid),
                Bt("↩ Trazer de volta para a biblioteca", () => fazer("devolver", { gid: t.gid }), { disabled: ocupado }, "v" + t.gid)])
            : Txt("Nenhum: tudo que você tirou do Steam já foi apagado.")),
        h(SugestoesEspaco, { desinstalar, fazer, ocupado }));
}

// Sugestões: jogos grandes que você não joga há 3+ meses (calcula só quando você pede: pode levar ~1 min)
function SugestoesEspaco({ desinstalar, fazer, ocupado }) {
    const [s, setS] = SP_REACT.useState(null);
    const ver = async () => { setS("carregando"); setS(await painel("espaco_sugestoes")); };
    return Sec("Liberar espaço",
        !s ? Bt("🔎 Ver jogos parados há 3+ meses", ver, null, "ver")
            : s === "carregando" ? Txt("Calculando tamanhos… (até 1 min)")
            : !s.ok ? Txt("⚠️ " + s.erro, { color: "#ff8a80" })
            : !s.itens.length ? Txt("✅ Nenhum jogo grande parado há mais de 3 meses.")
            : s.itens.map((it) => [
                Txt(it.texto, null, "s" + it.gid),
                Bt("📦 Levar para o PC", () => fazer("transferir_enviar", { gid: it.gid }), { disabled: ocupado }, "p" + it.gid),
                Bt("🗑️ Desinstalar", () => desinstalar(it.gid), { disabled: ocupado }, "d" + it.gid)]));
}

// ---- 10. Família (Deck do irmão: catálogo com magnet + tradução pronta) --------------------------------
function TelaFamilia() {
    const [d, recarregar] = useDados("familia", {}, 15000);
    const [msg, ocupado, fazer] = useAcao(recarregar);
    const [nome, setNome] = SP_REACT.useState("");
    const [alvo, setAlvo] = SP_REACT.useState("");
    const [busca, setBusca] = SP_REACT.useState("");
    const [gid, setGid] = SP_REACT.useState(null);
    if (!d || !d.ok) return Sec("Família", Carregando(d));
    const config = Sec("Configurar o par",
        Campo("Nome dele", nome || d.par, setNome),
        Campo("Endereço do Deck dele (deck@IP da Tailscale)", alvo || d.alvo, setAlvo),
        Bt("Guardar", () => fazer("familia_salvar", { nome: nome || d.par, alvo: alvo || d.alvo }), { disabled: ocupado }),
        Txt("Sua chave (mande para ele colar no bot dele com /familia autorizar):\n" + d.chave, { fontSize: "11px" }));
    if (!d.configurado) return h("div", null, Sec("Família", Txt("Ligue o seu Deck ao do seu irmão para ver os jogos "
        + "dele e puxar jogo + tradução pronta (o jogo baixa pelo link do torrent; a tradução vem pronta).")), config, Sec("", Msg(msg)));
    const achados = filtrar(d.jogos, busca);
    const j = d.jogos.find((x) => x.gid === gid);
    return h("div", null,
        Sec("Família — " + d.par,
            Txt(d.online ? "🟢 Online" : "⚫ Offline — peça para ele ligar o Deck"),
            Bt("🔄 Atualizar lista dele", () => fazer("familia_atualizar"), { disabled: ocupado || !d.online }),
            Campo("Buscar jogo", busca, setBusca, { description: achados.length + " jogo(s)" }),
            Lista("Jogo", opcoesJogos(achados), gid, setGid),
            j ? Txt((j.magnet ? "⬇️ baixa pelo link do torrent" : "sem link de download") + (j.tem_traducao ? " · 🇧🇷 tradução pronta" : "")) : null,
            j ? Bt("👪 Puxar jogo + tradução", () => fazer("familia_puxar", { gid: j.gid }), { disabled: ocupado || !d.online }) : null,
            Msg(msg)),
        Sec("Pedidos", d.pedidos.length ? d.pedidos.map((p) => Txt("• " + p.titulo + ": " + p.status, null, "pd" + p.gid))
            : Txt("Nenhum pedido ainda.")),
        config);
}

// ---- 9. Música (Spotify + volume do jogo × música) -----------------------------------------------
function TelaMusica() {
    const [d, recarregar] = useDados("musica", {}, 5000);
    const [msg, ocupado, fazer] = useAcao(recarregar);
    const [nome, setNome] = SP_REACT.useState("");
    const [link, setLink] = SP_REACT.useState("");
    if (!d || !d.ok) return Sec("Música", Carregando(d));
    const t = d.tocando;
    const vol = (tipo, rotulo) => d.volume[tipo] === null || d.volume[tipo] === undefined
        ? Txt(rotulo + ": nada tocando agora.", { opacity: 0.8 }, "v" + tipo)
        : Row(h(D.SliderField, { label: rotulo, value: d.volume[tipo], min: 0, max: 150, step: 5, showValue: true,
            onChange: (v) => fazer("musica_volume", { tipo, pct: v }) }), "v" + tipo);
    const sp = d.spotify || {};
    const conta = sp.conectado
        ? Sec("Spotify do Deck", Txt("✅ Conta conectada: " + (sp.playlists || []).length + " playlist(s) suas abaixo. "
            + "Tocam pelo Spotify oficial aberto escondido, inclusive com o jogo aberto."),
            Bt("🔄 Atualizar lista de playlists", () => fazer("musica_conectar", {}), { disabled: ocupado }, "atl"))
        : sp.login
        ? Sec("Entrar no Spotify (uma vez)",
            Txt("Leia o QR com a câmera do celular (ou mande /musica conectar no Telegram e toque no link) e toque em Confirmar. "
                + "Código: " + (sp.login.code || "")),
            Qr(sp.login.qr),
            Txt(sp.login.url, { opacity: 0.8 }), Msg(msg))
        : Sec("Spotify sem abrir o app",
            Txt("Toque em Conectar para ver as SUAS playlists aqui: mostro um QR para você entrar na conta pelo celular "
                + "(uma vez só; ninguém vê sua senha). Precisa do Spotify instalado no Deck e de Premium."),
            Bt("🔗 Conectar Spotify", () => fazer("musica_conectar", {}), { disabled: ocupado }, "con"), Msg(msg));
    return h("div", null,
        conta,
        Sec("Tocando agora",
            Txt(t && t.titulo ? (t.estado === "Playing" ? "▶ " : "⏸ ") + t.titulo + (t.artista ? " — " + t.artista : "")
                : sp.conectado ? "Nada tocando. Escolha uma playlist abaixo." : "Nada tocando. Toque em ⏯ para abrir o Spotify."),
            Bt("⏯ Tocar / pausar", () => fazer("musica_midia", { acao: "tocar_pausar" }), { disabled: ocupado }, "pp"),
            Bt("⏭ Próxima", () => fazer("musica_midia", { acao: "proxima" }), { disabled: ocupado }, "nx"),
            Bt("⏮ Anterior", () => fazer("musica_midia", { acao: "anterior" }), { disabled: ocupado }, "pv"),
            Msg(msg)),
        Sec("Volume", D.SliderField ? [vol("jogo", "🎮 Jogo"), vol("musica", "🎵 Música")] : Txt("Volume: atualize o Decky.")),
        (d.minhas || []).length ? Sec("Suas playlists",
            d.minhas.map((pl) => Bt("🎵 " + pl.nome, () => fazer("musica_playlist", pl), { disabled: ocupado }, "m" + pl.uri))) : null,
        Sec("Playlists rápidas",
            d.playlists.length ? d.playlists.map((pl) => [
                Bt("🎵 " + pl.nome, () => fazer("musica_playlist", pl), { disabled: ocupado }, "p" + pl.nome),
                Bt("✖ tirar " + pl.nome, () => fazer("musica_salvar", { remover: pl.nome }), { disabled: ocupado }, "x" + pl.nome)])
                : Txt("Nenhuma ainda. No Spotify: playlist → Compartilhar → Copiar link, e cole abaixo."),
            Campo("Nome (ex.: Foco)", nome, setNome),
            Campo("Link da playlist", link, setLink),
            Bt("＋ Guardar playlist", async () => { await fazer("musica_salvar", { nome, uri: link }); setNome(""); setLink(""); },
                { disabled: ocupado || !nome || !link }, "add")));
}

// ---- 10. Retrô (0.8): botões de trás, turbo, voltar no tempo, filtros de tela -----------------------
// escolhe o modelo "Deck Commander Retro" nos jogos, ao vivo (o Steam só lê o layout salvo quando reinicia)
function escolherModelo(appids, modelo) {
    let n = 0;
    for (const appid of appids || []) {
        for (let i = 0; i < 4; i++) {
            try { SteamClient.Input.SetSelectedConfigForApp(appid, i, modelo, false, 0); if (i === 0) n++; } catch (e) { /* controle ausente */ }
        }
    }
    return n;
}

function TelaRetro() {
    const [d, recarregar] = useDados("retro", {}, 0);
    const [msg, ocupado, fazer0, setMsg] = useAcao(recarregar);
    const fazer = async (acao, args) => {
        const r = await fazer0(acao, args);
        if (r && r.ok && r.modelo) {
            const n = escolherModelo(r.appids, r.modelo);
            setMsg({ texto: r.texto + " Layout aplicado agora em " + n + " jogo(s)." });
        }
        return r;
    };
    if (!d || !d.ok) return Sec("Retrô", Carregando(d));
    const aberto = !!runningAppId();
    return h("div", null,
        Sec("Botões de trás",
            Txt(d.aplicado
                ? "✅ Ligados: L4 salva · R4 carrega o Save1 · L5 abre o histórico no PS2 (↑/↓ e A) ou volta no tempo nos compatíveis · R5 liga/desliga o turbo (um toque) " + (d.turbo || 2) + "x."
                : "Desligados. Ligue para usar os botões de trás do Deck: salvar/carregar estado, histórico ou voltar no tempo e turbo."),
            Txt("Vale para: " + (d.emuladores.join(", ") || "nenhum emulador encontrado") + ". Jogo aberto: feche e abra de novo para valer.", { opacity: 0.8 }),
            Bt(d.aplicado ? "🔄 Aplicar de novo (jogos novos)" : "🕹️ Ligar botões de trás", () => fazer("retro_definir", { turbo: d.turbo || 2 }), { disabled: ocupado }, "on"),
            [2, 3, 4].map((x) => Bt("⏩ Turbo " + x + "x" + (d.turbo === x ? " ✓" : ""), () => fazer("retro_definir", { turbo: x }), { disabled: ocupado }, "t" + x)),
            d.aplicado ? Bt("↩️ Desfazer (voltar as configurações de antes)", () => fazer("retro_definir", { desfazer: true }), { disabled: ocupado }, "undo") : null,
            Msg(msg)),
        Sec("Continuar de onde parou",
            Txt(d.continuar
                ? "✅ Ligado: ao abrir o jogo de novo, ele começa no ponto salvo (salvo ao apertar o botão Steam, antes do Deck dormir e a cada 10 min)."
                : "Desligado: os jogos abrem do começo."),
            Txt("Vale para PS1, PS2, PSP, GameCube/Wii e RetroArch. Switch, Wii U e Xbox 360 não têm save rápido: neles, use o descanso do Deck (botão de ligar).", { opacity: 0.8 }),
            Bt(d.continuar ? "Desligar" : "Ligar", () => fazer("continuar_definir", { ligar: !d.continuar }), { disabled: ocupado }, "cont")),
        aberto && d.rebobina ? Sec("Voltar no tempo (jogo aberto)",
            [5, 10, 30].filter((s) => s <= d.rebobina).map((s) => Bt("⏪ Voltar " + s + " s", () => fazer("voltar_tempo", { segundos: s }), { disabled: ocupado }, "v" + s)),
            Txt("O mesmo que segurar o L5.", { opacity: 0.8 })) : null,
        Sec("Filtros de tela (RetroArch)",
            Txt(d.filtros ? "✅ Ligados: TV de tubo (CRT) nos consoles de mesa, grade de LCD nos portáteis." : "Desligados: imagem pura."),
            Bt(d.filtros ? "Desligar filtros" : "Ligar filtros", () => fazer("retro_definir", { filtros: !d.filtros, agora: aberto }), { disabled: ocupado }, "flt")));
}

// As cópias são feitas antes de cada sessão. Restaurar sempre salva o estado atual primeiro e
// exige o jogo fechado: assim um toque não troca arquivos enquanto o emulador ainda os mantém em memória.
function TelaSaves() {
    const [d, setD] = SP_REACT.useState(null);
    const [msg, setMsg] = SP_REACT.useState(null);
    const [ocupado, setOcupado] = SP_REACT.useState(false);
    const carregar = async (args) => { const r = await painel("saves_copias", args || {}); setD(r); return r; };
    SP_REACT.useEffect(() => { carregar({}); }, []);
    const voltar = (c) => confirmar("Voltar para esta cópia?",
        "O save ativo será guardado antes. Depois abra o jogo de novo para carregar a cópia escolhida.", "Restaurar", async () => {
            setOcupado(true); setMsg({ texto: "restaurando…" });
            const r = await painel("saves_voltar", { gid: d.gid, n: c.n });
            setOcupado(false); setMsg(r.ok ? { texto: r.texto } : { erro: r.erro });
            await carregar({ gid: d.gid });
        });
    if (!d || !d.ok) return Sec("Cópias de save", Carregando(d));
    return h("div", null,
        Sec("Cópias automáticas", Txt("O Deck Commander guarda até 5 cópias antes de cada sessão. Escolha uma para voltar; a cópia atual é guardada antes, então nada se perde."),
            d.jogos.length ? Lista("Jogo", d.jogos.map((j) => ({ data: j.gid, label: j.titulo })), d.gid, (gid) => carregar({ gid })) : null,
            !d.jogos.length ? Txt("Ainda não há cópias. A primeira é criada automaticamente antes de abrir um jogo.") : null),
        d.copias.length ? Sec("Escolha um dos " + d.copias.length + " pontos de " + d.titulo,
            d.copias.map((c) => Bt("↩ Copia " + c.n + " — " + c.quando + " (" + c.arquivos + " arquivo" + (c.arquivos === 1 ? "" : "s") + ")",
                () => voltar(c), { disabled: ocupado || d.jogo_aberto }, "save" + c.n)),
            d.jogo_aberto ? Txt("Feche o jogo para restaurar: isso impede que o emulador sobrescreva a cópia.", { color: "#ffcf70" }) : null,
            Msg(msg)) : null);
}

// ---- Detonado por capítulo (fonte licenciada, traduzido) ----------------------------------------------------------
function TelaVault() {
    const [d, recarregar] = useDados("vault", {}, 15000);
    const [caminhos, setCaminhos] = SP_REACT.useState("");
    const [procedencia, setProcedencia] = SP_REACT.useState("");
    const [msg, ocupado, fazer] = useAcao(recarregar);
    const confirmarVault = (x) => confirmar("Confirmar procedência?", "Esta declaração não ignora integridade, DRM ou compatibilidade técnica.", "Confirmar",
        () => fazer("vault", { confirmar: x.id, procedencia }));
    return h("div", null,
        Sec("Commander Vault", Txt("Registre seus dumps autorizados. A confirmação administrativa e a validação técnica ficam separadas; somente itens aptos são encaminhados ao Commander Port.", { color: COR.apoio, fontSize: "12px" }),
            Campo("Arquivo ou pasta (separe vários por ;)", caminhos, setCaminhos),
            Bt("Registrar e validar", () => fazer("vault", { caminhos }), { disabled: ocupado || !caminhos.trim() }),
            Msg(msg)),
        d && d.ok && d.itens.length ? Sec("Registros", d.itens.slice().reverse().map((x) => {
            const t = x.tecnico || {}, a = x.administrativo || {}, e = x.encaminhamento || {};
            return h("div", { key: x.id }, Txt((a.confirmado ? "Confirmado" : "Aguardando confirmação") + " · " + x.nome + "\n" +
                x.id + " · hash " + (x.identidade || "").slice(0, 12) + " · técnico: " + (t.apto ? "apto" : (t.motivo || "pendente")) + " · " + (e.estado || "não encaminhado")),
                !a.confirmado ? h("div", null, Campo("Procedência de " + x.nome, procedencia, setProcedencia), Bt("Confirmar e encaminhar", () => confirmarVault(x), { disabled: ocupado || !procedencia.trim() })) : null,
                Bt("Revalidar", () => fazer("vault", { revalidar: x.id }), { disabled: ocupado }));
        })) : (d && d.ok ? Txt("Nenhum dump registrado.", { color: COR.apoio }) : Carregando(d)));
}

function TelaDetonado() {
    const [d, setD] = SP_REACT.useState(null);
    const [cap, setCap] = SP_REACT.useState(null);
    const [nome, setNome] = SP_REACT.useState("");
    const abrir = async (gid, n) => {
        const r = await painel("detonado_capitulo", { gid, n });
        setCap(r.ok ? Object.assign({ n }, r) : { erro: r.erro || "não deu agora" });
        if (r.ok && r.preparando) setTimeout(() => carregar({ gid }), 5000);
    };
    const carregar = async (args) => {
        setD(null); setCap(null);
        const r = await painel("detonado", args || {});
        setD(r);
        if (r.ok && r.preparando) setTimeout(() => carregar({ gid: r.gid }), 5000);
        if (r.ok && !r.preparando && r.capitulos && r.capitulos.length) abrir(r.gid, r.atual || 0);
    };
    SP_REACT.useEffect(() => { carregar({}); }, []);
    if (!d || !d.ok) return Sec("Detonado", Carregando(d));
    const total = (d.capitulos || []).length;
    return h("div", null,
        Sec("Jogo", Lista("Jogo", d.jogos.map((j) => ({ data: j.gid, label: j.titulo })), d.gid, (g) => carregar({ gid: g })),
            !d.gid ? Txt("Escolha o jogo (com um jogo aberto, ele já vem escolhido).") : null,
            d.preparando ? Txt("⏳ Preparando o detonado completo em português para funcionar sem internet. A tela atualiza sozinha.") : null,
            d.indisponiveis ? Txt("⚠️ " + d.indisponiveis + " parte(s) não foram publicadas pela fonte; as demais estão prontas offline em português.") : null,
            d.erro ? Txt("⚠️ " + d.erro) : null,
            d.erro ? Campo("Nome exato do jogo na fonte", nome, setNome) : null,
            d.erro ? Bt("Procurar com esse nome", () => carregar({ gid: d.gid, nome }), { disabled: !nome }, "nm") : null),
        total ? Sec("Onde você está", Lista("Parte", d.capitulos.map((c) => ({ data: c.n, label: (c.n + 1) + ". " + c.label })),
            cap ? cap.n : d.atual, (n) => abrir(d.gid, n))) : null,
        cap && cap.preparando ? Sec("Detonado", Txt("⏳ " + cap.texto)) : null,
        cap && cap.erro ? Sec("Detonado", Txt("⚠️ " + cap.erro)) : null,
        cap && !cap.erro && !cap.preparando ? Sec((cap.n + 1) + "/" + total + " · " + cap.titulo,
            (cap.paragrafos || []).map((t, i) => Txt(t, null, "p" + i)),
            Bt("◀ Parte anterior", () => abrir(d.gid, Math.max(0, cap.n - 1)), { disabled: cap.n === 0 }, "ant"),
            Bt("Próxima parte ▶", () => abrir(d.gid, Math.min(total - 1, cap.n + 1)), { disabled: cap.n >= total - 1 }, "prox"),
            Txt("Fonte: " + (d.fonte_nome || "StrategyWiki") + " (" + d.jogo + "), licença " + (d.licenca || "CC BY-SA") + " — traduzido pela IA do Deck Commander.", { opacity: 0.6 }, "fonte")) : null);
}

const TELAS = { cheats: TelaCheats, saude: TelaSaude, resumo: TelaResumo, desejos: TelaDesejos, rg505: TelaRG505, explorar: TelaExplorar, viagem: TelaViagem, buscar: TelaBuscar, vault: TelaVault, detonado: TelaDetonado, telegram: TelaTelegram, downloads: TelaDownloads, traducao: TelaTraducao, pc: TelaPC, musica: TelaMusica, familia: TelaFamilia,
    transferir: TelaTransferir, qualidade: TelaQualidade, desinstalar: TelaDesinstalar, atalhos: AtalhosPanel, retro: TelaRetro, saves: TelaSaves,
    conquistas: TelaConquistas };

const TITULOS = { buscar: "Buscar jogos", cheats: "Cheats", saude: "Aparelhos", resumo: "Resumo da semana",
    desejos: "Lista de desejos", rg505: "Só no RG505", explorar: "Explorar jogos", viagem: "Modo viagem", detonado: "Detonado", telegram: "Telegram", downloads: "Downloads",
    traducao: "Tradução", pc: "Jogos do PC", musica: "Música", familia: "Família", transferir: "Transferir",
    qualidade: "Qualidade e controles", desinstalar: "Desinstalar", atalhos: "Biblioteca e desempenho", retro: "Retrô",
    saves: "Saves", conquistas: "Conquistas", vault: "Commander Vault" };

function Panel() {
    const [tela, setTela] = SP_REACT.useState(null);
    // Dentro de uma tela do painel, o botão B e a seta "←" do topo chamam o "fechar plugin" do próprio Decky
    // (deckyState.closeActivePlugin). Enquanto uma tela está aberta, esse "fechar" volta ao menu do Deck
    // Commander; no menu (ou ao sair do painel) o comportamento original do Decky volta.
    SP_REACT.useEffect(() => {
        const st = window.DeckyPluginLoader && window.DeckyPluginLoader.deckyState;
        if (!st || !tela) return undefined;
        st.closeActivePlugin = () => setTela(null);   // propriedade da instância cobre a do protótipo
        if (st.notifyUpdate) st.notifyUpdate();       // o Decky religa os botões com a função nova
        return () => {
            delete st.closeActivePlugin;
            if (st.notifyUpdate) st.notifyUpdate();
        };
    }, [tela]);
    if (!TEM_DFL) return h(AtalhosPanel, null);  // Decky sem os componentes: só o painel antigo
    if (!tela || !TELAS[tela]) return h(TelaInicio, { ir: setTela });
    return h("div", null,
        h(Estilo), h(D.PanelSection, null, h(D.PanelSectionRow, null, h(D.Focusable || "div", { className: "dc-head",
            onActivate: () => setTela(null), onClick: () => setTela(null) }, Ic("voltar"), h("span", null, TITULOS[tela] || "Início")))),
        h(TELAS[tela], null));
}

// Continuar de onde parou (13/11/2026): a Steam fecha o emulador 0,2 s depois do "Sair do jogo" (medido), então o
// ponto é salvo ANTES — ao apertar o botão Steam / "…" com jogo aberto e quando o Deck vai dormir.
let ultimoPonto = 0;
function pontoContinuar(motivo) {
    if (!runningAppId()) return;
    if (motivo !== "descanso" && Date.now() - ultimoPonto < 60000) return;  // menu aberto e fechado: 1 por minuto
    ultimoPonto = Date.now();
    call("salvar_continuar", motivo).then((r) => note("continuar: " + r)).catch(() => {});
}
function registrarContinuar() {
    const regs = [];
    try { regs.push(SteamClient.System.UI.RegisterForSystemKeyEvents(() => pontoContinuar("botão Steam"))); } catch (e) { }
    try { regs.push(SteamClient.User.RegisterForPrepareForSystemSuspendProgress(() => pontoContinuar("descanso"))); } catch (e) { }
    return regs;
}

var index = definePlugin(() => {
    loadedAt = Date.now();
    timer = setInterval(() => cycle(false), CYCLE_MS);
    const regsContinuar = registrarContinuar();
    return {
        name: "Deck Commander",
        titleView: h("div", null, "Deck Commander"),
        content: h(Panel, null),
        icon: h(IconePlugin, null),
        onDismount() {
            clearInterval(timer);
            regsContinuar.forEach((r) => { try { r && r.unregister && r.unregister(); } catch (e) { } });
        },
    };
});

export { index as default };
