/* Commander Play — frontend (sem build). Fala só com a Commander API do próprio aparelho.
   Navegação: setas/direcional/analógico movem o foco pela geometria da tela; A abre; B volta; Y = Minha lista;
   LB/RB trocam de aba. Ao voltar de uma página, o foco volta exatamente para o cartão de onde você saiu. */
"use strict";

const LOCAL = ["127.0.0.1", "localhost"].includes(location.hostname);
let TOKEN = null;
const APP = typeof window.DCApp !== "undefined" ? window.DCApp : null;  // dentro do app do celular
try { TOKEN = APP ? APP.token() : localStorage.getItem("dc-token"); } catch (e) { TOKEN = null; }
if (APP) document.documentElement.classList.add("no-app");

async function api(caminho, corpo) {
  const h = { "Content-Type": "application/json" };
  if (LOCAL) h["X-DC-Local"] = "1";
  if (TOKEN) h["Authorization"] = "Bearer " + TOKEN;
  const r = await fetch(caminho, corpo ? { method: "POST", headers: h, body: JSON.stringify(corpo) } : { headers: h });
  let d = {};
  try { d = await r.json(); } catch (e) { d = { erro: "resposta inválida" }; }
  if (!r.ok && !d.erro) d.erro = "erro " + r.status;
  return d;
}

const $ = (s, el) => (el || document).querySelector(s);
const el = (tag, attrs, ...filhos) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "dados") Object.assign(e.dataset, v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const f of filhos.flat(Infinity)) if (f !== null && f !== undefined && f !== false) e.append(f.nodeType ? f : String(f));
  return e;
};
const imgUrl = (x, tipo) => "/v1/play/imagem?" + new URLSearchParams({ titulo: x.titulo, tipo: tipo || "capa", gid: x.gid || "" });

function aviso(texto, erro) {
  const a = $("#aviso");
  a.textContent = texto; a.className = "aviso" + (erro ? " erro" : ""); a.hidden = false;
  clearTimeout(aviso.t); aviso.t = setTimeout(() => { a.hidden = true; }, erro ? 6000 : 3500);
}

// ---------------------------------------------------------------------------------------------- cartões e fileiras
function cartao(x) {
  const capa = el("div", { class: "capa" }, el("div", { class: "sem-capa" }, x.titulo));
  const img = el("img", { alt: "", loading: "lazy", decoding: "async" });
  img.addEventListener("load", () => { img.classList.add("ok"); capa.querySelector(".sem-capa")?.remove(); });
  img.addEventListener("error", () => img.remove());
  img.src = imgUrl(x);
  capa.append(img);
  const novo = String(x.ref || "").startsWith("busca:") && !x.tem;
  const selo = x.estado === "proximo" ? "Próximo" : x.tem ? "Você tem" : novo ? "Novo" : x.favorito ? "Favorito" : null;
  if (selo) capa.append(el("span", { class: "selo" }, selo));
  let espera;
  return el("button", { class: "cartao f", onclick: () => abrirPagina(x), dados: { titulo: x.titulo },
    onfocus: () => { espera = setTimeout(() => fichaCache(x), 350); }, onblur: () => clearTimeout(espera) },
    capa, el("div", { class: "nome" }, x.titulo),
    el("div", { class: "sub" }, [x.console_nome, x.info].filter(Boolean).join(" · ")),
    x.roda ? el("div", { class: "roda" + (x.roda === "Só Steam Deck" ? " so-deck" : "") }, x.roda) : null);
}

function montarFileira(f, alvo) {
  const trilho = el("div", { class: "trilho" });
  const sec = el("section", { class: "fileira", id: "fil-" + f.id }, el("h2", null, f.titulo),
    f.motivo ? el("p", { class: "motivo" }, f.motivo) : null, trilho);
  const preencher = (itens) => {
    trilho.replaceChildren(...itens.map(cartao));
    if (!itens.length) trilho.replaceWith(el("p", { class: "vazio" }, "Nada aqui por enquanto."));
  };
  if (f.lazy) {
    trilho.append(el("p", { class: "carregando" }, "Carregando…"));
    sec.dataset.lazy = f.id;
  } else preencher(f.itens);
  sec._preencher = preencher;
  alvo.append(sec);
  return sec;
}

// fileiras que dependem da internet: só quando chegam perto da tela (nada de carregar o catálogo inteiro)
const observador = new IntersectionObserver((ents) => {
  for (const e of ents) {
    if (!e.isIntersecting) continue;
    const sec = e.target; observador.unobserve(sec);
    api("/v1/play/fileira?id=" + encodeURIComponent(sec.dataset.lazy)).then((d) => {
      if (d.erro) { sec.querySelector(".trilho").replaceWith(el("p", { class: "falha" }, "Fonte fora do ar agora: " + d.erro)); return; }
      sec._preencher(d.itens || []);
    });
  }
}, { rootMargin: "600px 0px" });

// ---------------------------------------------------------------------------------------------- início
let HOME = null;
async function carregarInicio() {
  const fil = $("#fileiras");
  fil.replaceChildren(el("p", { class: "carregando" }, "Carregando sua biblioteca…"));
  HOME = await api("/v1/play/home");
  if (HOME.erro) { fil.replaceChildren(el("p", { class: "falha" }, "Não consegui falar com o Deck Commander: " + HOME.erro)); return; }
  fil.replaceChildren();
  for (const f of HOME.fileiras) {
    const s = montarFileira(f, fil);
    if (f.lazy) observador.observe(s);
  }
  montarDestaque(HOME.destaque);
  focarPrimeiro();
}

async function montarDestaque(x) {
  const d = $("#destaque");
  if (!x) { d.replaceChildren(); d.style.minHeight = "0"; return; }
  const fundo = el("div", { class: "fundo" });
  const img = new Image();
  img.onload = () => { fundo.style.backgroundImage = `url("${img.src}")`; fundo.classList.add("ok"); };
  img.src = imgUrl(x, "fundo");
  const sin = el("p", { class: "sinopse" }, "");
  const meta = el("div", { class: "meta" }, [x.console_nome, x.info].filter(Boolean).map((m) => el("span", null, m)));
  d.replaceChildren(fundo, el("div", { class: "conteudo" },
    el("div", { class: "rotulo-sobre" }, x.ultima ? "Continue jogando" : "Destaque"),
    el("h1", null, x.titulo), meta, sin,
    el("div", { class: "botoes" },
      x.gid && !APP ? el("button", { class: "btn principal f", onclick: () => jogar(x) }, x.ultima ? "Continuar" : "Jogar") : null,
      el("button", { class: "btn f", onclick: () => abrirPagina(x) }, "Ver detalhes"))));
  const j = await api("/v1/play/jogo?" + new URLSearchParams({ ref: x.ref, titulo: x.titulo, console: x.console || "" }));
  if (j.sobre) sin.textContent = j.sobre.texto;
}

async function jogar(x) {
  const r = await api("/v1/play/acao", { acao: "jogar", gid: x.gid, ref: x.ref, titulo: x.titulo });
  aviso(r.ok ? "Abrindo " + x.titulo + "…" : r.erro, !r.ok);
}

// ---------------------------------------------------------------------------------------------- minha lista
async function carregarLista() {
  const alvo = $("#lista-fileiras");
  if (!HOME) HOME = await api("/v1/play/home");
  alvo.replaceChildren();
  const todas = (HOME.fileiras || []);
  const pegar = (id) => (todas.find((f) => f.id === id) || { itens: [] }).itens;
  const minha = pegar("minha_lista");
  const grupos = [["Próximos", minha.filter((x) => x.estado === "proximo")],
    ["Quero jogar", minha.filter((x) => x.estado === "quero")],
    ["Quero jogar de novo", minha.filter((x) => x.estado === "rejogar")],
    ["Favoritos", minha.filter((x) => x.favorito)],
    ["Jogando", pegar("continuar")], ["Zerados", pegar("zerados")]];
  for (const [t, itens] of grupos) if (itens.length) montarFileira({ id: "l-" + t, titulo: t, itens }, alvo);
  if (!alvo.children.length) alvo.append(el("p", { class: "vazio" }, "Sua lista está vazia. Abra um jogo e aperte Y (ou “Quero jogar”)."));
  focarPrimeiro();
}

// ---------------------------------------------------------------------------------------------- descoberta rápida
let PILHA_D = [], POS_D = 0, FEITAS = [];
async function carregarDescobrir() {
  const sw = $("#swipe");
  if (!PILHA_D.length) {
    sw.replaceChildren(el("p", { class: "carregando" }, "Separando jogos que você ainda não conhece…"));
    const d = await api("/v1/play/descobrir");
    if (d.erro) { sw.replaceChildren(el("p", { class: "falha" }, d.erro)); return; }
    PILHA_D = d.itens || []; POS_D = 0;
  }
  mostrarCarta();
}
async function mostrarCarta() {
  const sw = $("#swipe");
  const x = PILHA_D[POS_D];
  if (!x) { sw.replaceChildren(el("p", { class: "vazio" }, "Você viu todos de hoje. Amanhã tem mais.")); return; }
  const poster = el("img", { class: "poster", alt: "", src: imgUrl(x) });
  poster.addEventListener("error", () => poster.removeAttribute("src"));
  const sin = el("p", { class: "sinopse" }, "Carregando a sinopse…");
  const escolher = (estado, txt) => async () => {
    const r = await api("/v1/play/acao", { acao: "marcar", estado, ref: x.ref, titulo: x.titulo, console: x.console });
    if (!r.ok) { aviso(r.erro, true); return; }
    if (estado === "quero") aviso(x.titulo + " entrou na sua lista.");
    FEITAS.push(x); POS_D++; HOME = null; mostrarCarta();
  };
  const desfazer = async () => {
    const y = FEITAS.pop(); if (!y) return;
    await api("/v1/play/acao", { acao: "marcar", estado: "limpar", ref: y.ref, titulo: y.titulo, console: y.console });
    POS_D = Math.max(0, POS_D - 1); mostrarCarta();
  };
  sw.replaceChildren(el("div", null, poster), el("div", null,
    el("div", { class: "motivo-grande" }, x.motivo || ""),
    el("h1", null, x.titulo),
    el("div", { class: "meta" }, [x.console_nome, x.info].filter(Boolean).map((m) => el("span", null, m))),
    x.roda ? el("div", { class: "roda-pagina" }, "Roda em: " + x.roda + (x.roda.includes("*") ? "  (* depende do jogo)" : "")) : null,
    sin,
    el("div", { class: "botoes" },
      el("button", { class: "btn principal f", onclick: escolher("quero") }, "Quero jogar"),
      el("button", { class: "btn f", onclick: escolher("talvez") }, "Talvez depois"),
      el("button", { class: "btn f", onclick: escolher("sem_interesse") }, "Não tenho interesse"),
      el("button", { class: "btn f", onclick: () => abrirPagina(x) }, "Ver mais"),
      FEITAS.length ? el("button", { class: "btn f", onclick: desfazer }, "Desfazer") : null),
    el("p", { class: "contador" }, `${POS_D + 1} de ${PILHA_D.length} · nada é baixado aqui`)));
  sw.querySelector(".btn.principal").focus();
  const j = await fichaCache(x);
  if (PILHA_D[POS_D] === x) sin.textContent = j.sobre ? j.sobre.texto : "Sem sinopse confiável deste jogo.";
  for (const y of PILHA_D.slice(POS_D + 1, POS_D + 3)) { fichaCache(y); new Image().src = imgUrl(y); }
}

const FICHAS = new Map();
const chaveRef = x => JSON.stringify([x.ref || "", x.console || ""]);
function fichaCache(x) {
  const k = chaveRef(x);
  if (!FICHAS.has(k)) {
    const pedido = api("/v1/play/jogo?" + new URLSearchParams({ ref: x.ref, titulo: x.titulo, console: x.console || "" }))
      .then(r => { if (r.erro && FICHAS.get(k) === pedido) FICHAS.delete(k); return r; })
      .catch(() => { if (FICHAS.get(k) === pedido) FICHAS.delete(k); return { erro: "Conexão interrompida" }; });
    FICHAS.set(k, pedido);
  }
  return FICHAS.get(k);
}

// ---------------------------------------------------------------------------------------------- o que jogar agora
const AG = { tempo: "", intencao: "" };
async function carregarAgora() {
  const d = await api("/v1/play/agora?" + new URLSearchParams(AG));
  if (d.erro) { $("#agora-res").replaceChildren(el("p", { class: "falha" }, d.erro)); return; }
  const chips = (alvo, opcoes, chave) => $(alvo).replaceChildren(...Object.entries(opcoes).map(([k, t]) =>
    el("button", { class: "chip f" + (AG[chave] === k ? " on" : ""), onclick: () => { AG[chave] = AG[chave] === k ? "" : k; carregarAgora(); } }, t)));
  const foco = document.activeElement && document.activeElement.textContent;
  chips("#tempos", d.tempos, "tempo");
  chips("#intencoes", d.intencoes, "intencao");
  const res = $("#agora-res"); res.replaceChildren();
  montarFileira({ id: "agora", titulo: d.itens.length ? "Sugestões para agora" : "Nada combina com isso agora",
    motivo: d.aviso || "Do que combina mais para o que combina menos", itens: d.itens }, res);
  const mesmo = [...document.querySelectorAll("#agora .chip")].find((c) => c.textContent === foco);
  (mesmo || document.querySelector("#agora .chip"))?.focus();
}

// ---------------------------------------------------------------------------------------------- perfil (§14)
async function carregarPerfil() {
  const c = $("#perfil-corpo");
  const d = await api("/v1/play/perfil");
  if (d.erro) { c.replaceChildren(el("p", { class: "falha" }, d.erro)); return; }
  const salvar = async (mud) => { await api("/v1/play/perfil", mud); HOME = null; carregarPerfil(); };
  const w = d.pesos;
  const manual = !!d.perfil.pesos_manuais;
  const linha = (t, nome) => {
    const v = w[t] || 0;
    const pct = Math.round(((v + 3) / 6) * 100);
    const ajustar = (delta) => salvar({ pesos_manuais: Object.assign({}, w, { [t]: Math.max(-3, Math.min(3, v + delta)) }) });
    return el("div", { class: "traco" },
      el("div", { class: "traco-nome" }, nome),
      el("div", { class: "traco-barra" }, el("div", { class: "traco-meio" }), el("div", { class: "traco-ponto", style: `left:${pct}%` })),
      el("div", { class: "traco-txt" }, v >= 1 ? "gosta" : v <= -1 ? "evita" : "tanto faz"),
      el("button", { class: "chip f", onclick: () => ajustar(-0.5), "aria-label": "menos " + nome }, "−"),
      el("button", { class: "chip f", onclick: () => ajustar(0.5), "aria-label": "mais " + nome }, "+"));
  };
  const desc = d.perfil.descoberta;
  c.replaceChildren(...[
    el("h2", null, "Seu perfil"),
    el("p", { class: "apoio" }, `Aprendido de ${d.avaliados} avaliação(ões) suas e do que você marca. ` +
      `${d.com_dna_ia} jogos já têm características estimadas pela IA local; ${d.com_generos} têm gêneros do Wikidata. ` +
      "Nada disso sai da sua casa."),
    el("h3", null, manual ? "Do seu jeito (ajustado à mão)" : "O que eu aprendi"),
    el("div", { class: "tracos" }, Object.entries(d.tracos).map(([t, n]) => linha(t, n))),
    manual ? el("div", { class: "botoes", style: "margin-top:.8em" }, el("button", { class: "btn f", onclick: () => salvar({ pesos_manuais: null }) }, "Voltar ao aprendido")) : null,
    el("h3", null, "Spoilers"),
    el("div", { class: "chips" }, el("button", { class: "chip f" + (d.perfil.sem_spoilers ? " on" : ""),
      onclick: () => { SEM_SPOILERS = !d.perfil.sem_spoilers; salvar({ sem_spoilers: !d.perfil.sem_spoilers }); } },
      d.perfil.sem_spoilers ? "Sem spoilers: ligado (sinopse curta)" : "Sem spoilers: desligado")),
    el("h3", null, "Quanto arriscar fora do seu gosto nas recomendações?"),
    el("div", { class: "chips" }, [[10, "Pouco"], [30, "Médio"], [60, "Muito"]].map(([v, t]) =>
      el("button", { class: "chip f" + (desc === v ? " on" : ""), onclick: () => salvar({ descoberta: v }) }, t)))].filter(Boolean));
  c.querySelector(".chip")?.focus();
}

// ---------------------------------------------------------------------------------------------- ports nativos
async function carregarNative() {
  const corpo = $("#native-corpo");
  corpo.replaceChildren(el("p", { class: "carregando" }, "Carregando ports nativos…"));
  const dados = await api("/v1/play/native");
  if (dados.erro) { corpo.replaceChildren(el("p", { class: "falha" }, dados.erro)); return; }
  const instalar = (p) => el("button", { class: "btn f", onclick: async () => {
    if (!window.confirm("Instalar esta edição experimental no Deck? Ela não será a opção padrão de jogar.")) return;
    const r = await api("/v1/play/acao", { acao: "instalar_native_experimental", projeto: p.id, confirmar: true });
    aviso(r.texto || r.erro || "ok", !r.ok);
  } }, "Instalar experimental no Deck");
  const projetos = (dados.projetos || []).map((p) => el("section", { class: "secao native-projeto" },
    el("h2", null, p.titulo),
    el("p", null, `${p.origem === "comunidade" ? "Port da comunidade" : "Port automático"} · ${p.edicao}`),
    el("p", { class: "apoio" }, `Estado: ${p.estado} · revisão: ${p.revisao || "não informada"}`),
    p.etapas_comprovadas?.length ? el("p", { class: "apoio" }, `Comprovado: ${p.etapas_comprovadas.length} etapa(s).`) : null,
    p.bloqueios?.length ? el("p", { class: "apoio" }, `Bloqueios: ${p.bloqueios.length}.`) : null,
    p.estado === "EXPERIMENTAL" ? el("p", { class: "apoio" }, "Experimental: não substitui a forma padrão de jogar.") : null,
    p.pode_instalar_experimental ? instalar(p) : null,
    !p.pode_jogar ? el("p", { class: "apoio" }, "Sem botão de jogar até a certificação.") : null));
  corpo.replaceChildren(el("h1", null, "Ports nativos"),
    el("p", { class: "apoio" }, "Status dos ports sem alterar sua biblioteca padrão."),
    ...(projetos.length ? projetos : [el("p", { class: "vazio" }, "Nenhum port nativo cadastrado.")]));
  focarPrimeiro();
}

// ---------------------------------------------------------------------------------------------- busca
let tBusca;
// Uma busca só (pedido 12/12): biblioteca + catálogo público + bibliotecas cadastradas, chegando aos poucos.
// Sem "Procurar fora da biblioteca" e sem ficha inventada com o texto digitado.
$("#q").addEventListener("input", () => {
  clearTimeout(tBusca);
  tBusca = setTimeout(async () => {
    const q = $("#q").value.trim();
    const alvo = $("#busca-res");
    if (q.length < 2) { alvo.replaceChildren(); return; }
    alvo.replaceChildren(el("p", { class: "apoio", style: "margin:1em var(--margem)" }, "Procurando…"));
    const d = await api("/v1/play/buscar?q=" + encodeURIComponent(q));
    if ($("#q").value.trim() !== q) return;
    alvo.replaceChildren();
    if (d.corrigido) alvo.append(el("p", { class: "apoio", style: "margin:.6em var(--margem)" }, "Mostrando resultados para “" + d.corrigido + "”"));
    if ((d.itens || []).length) montarFileira({ id: "busca", titulo: "Jogos", itens: d.itens }, alvo);
    const sec = el("div", { class: "secao", style: "margin:1em var(--margem)" }, el("h3", null, "Nas suas bibliotecas"),
      el("p", { class: "apoio" }, "Consultando suas bibliotecas…"));
    alvo.append(sec);
    buscarBibliotecas(q, sec, alvo, d).catch((e) => sec.replaceChildren(el("h3", null, "Nas suas bibliotecas"), el("p", { class: "apoio" }, "Falhou: " + e.message)));
  }, 450);
});

// Pesquisa nas bibliotecas (13/12): cada fonte aparece quando responde, dá para cancelar, filtrar por região/idioma
// e pedir as próximas páginas de uma fonte (nada some em silêncio: "Carregar mais … (60 de 142)").
async function buscarBibliotecas(q, sec, alvo, d) {
  const filtros = { regiao: "", idioma: "", sem_demo: false };
  let r = { fontes: {}, jogos: [], relacionados: [], pendentes: [] }, job = null, parar = false;
  const ainda = () => $("#q").value.trim() === q && !parar;
  const passa = (o) => (!filtros.regiao || (o.regiao || "").includes(filtros.regiao))
    && (!filtros.idioma || (o.idiomas || []).includes(filtros.idioma))
    && (!filtros.sem_demo || !["demo", "beta", "protótipo"].includes(o.tipo_edicao));
  const filtra = (gs) => (gs || []).map((g) => Object.assign({}, g, { ofertas: g.ofertas.filter(passa) })).filter((g) => g.ofertas.length);
  const cartao = (g) => el("button", { class: "item f",
    onclick: () => abrirPagina({ ref: "busca:" + g.titulo, titulo: g.titulo, console: g.plataforma, console_nome: "" }) },
    el("div", null, g.titulo), el("div", { class: "sub" }, [g.plataforma ? g.plataforma.toUpperCase() : "",
      g.ofertas.length + (g.ofertas.length > 1 ? " versões" : " versão"), g.ofertas.map((o) => o.biblioteca_nome).filter((v, i, a) => a.indexOf(v) === i).join(", ")].filter(Boolean).join(" · ")));
  const chips = (rot, mapa, chave) => Object.keys(mapa || {}).length > 1 ? el("div", { class: "chips-filtro" }, el("span", { class: "apoio" }, rot + ":"),
    ...Object.entries(mapa).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([k, n]) => el("button", { class: "chip f" + (filtros[chave] === k ? " on" : ""),
      onclick: () => { filtros[chave] = filtros[chave] === k ? "" : k; desenhar(); } }, k + " (" + n + ")"))) : null;
  const desenhar = () => {
    const jogos = filtra(r.jogos), rel = filtra(r.relacionados), fac = r.facetas || {};
    const fontes = Object.entries(r.fontes || {}), pend = r.pendentes || [];
    const mais = fontes.filter(([, f]) => f.mais).map(([bid, f]) => el("button", { class: "btn f", onclick: async (ev) => {
      ev.currentTarget.disabled = true; ev.currentTarget.textContent = "Carregando " + f.nome + "…";
      const x = await api("/v1/play/bibliotecas_mais", { biblioteca: bid, termo: r.termo || q, msg_id: f.mais.msg_id, desde: f.mais.desde });
      if (!x.ok) return aviso(x.erro || "Não consegui carregar mais.", true);
      const n = await api("/v1/play/bibliotecas?q=" + encodeURIComponent(q));
      if (ainda()) { r = n; desenhar(); }
    } }, "Carregar mais de " + f.nome + " (" + f.n + (f.total ? " de " + f.total : "") + ")"));
    const situacao = fontes.filter(([, f]) => !f.pendente && f.ok === false).map(([, f]) => f.nome + ": " + (f.erro || "sem resposta"));
    sec.replaceChildren(el("h3", null, "Nas suas bibliotecas"),
      pend.length ? el("p", { class: "apoio" }, "Consultando " + pend.join(", ") + "… ",
        job ? el("button", { class: "chip f", onclick: () => { parar = true; api("/v1/play/bibliotecas_cancelar", { id: job }).catch(() => {}); } }, "Cancelar") : null) : null,
      chips("Região", fac.regioes, "regiao"), chips("Idioma", fac.idiomas, "idioma"),
      Object.keys(fac.edicoes || {}).length ? el("button", { class: "chip f" + (filtros.sem_demo ? " on" : ""),
        onclick: () => { filtros.sem_demo = !filtros.sem_demo; desenhar(); } }, "Sem demos") : null,
      jogos.length ? el("div", { class: "lista-fontes" }, jogos.slice(0, 30).map(cartao))
        : pend.length ? null : el("p", { class: "apoio" }, fontes.length ? "Nenhuma biblioteca tem esse jogo." : "Nenhuma biblioteca cadastrada (Commander → Bibliotecas)."),
      rel.length ? dobra("Relacionados (" + rel.length + ")", el("div", { class: "lista-fontes" }, rel.map(cartao))) : null,
      ...mais, situacao.length ? el("p", { class: "apoio" }, situacao.join(" · ")) : null);
  };
  const ini = await api("/v1/play/bibliotecas?progressivo=1&q=" + encodeURIComponent(q));
  if (!ini.id) { r = ini; desenhar(); }
  else {
    job = ini.id;
    while (ainda()) {
      const e = await api("/v1/play/bibliotecas_estado?id=" + job);
      if (!ainda()) break;
      if (!e.ok) { sec.replaceChildren(el("h3", null, "Nas suas bibliotecas"), el("p", { class: "apoio" }, e.erro || "Falhou.")); return; }
      r = e; desenhar();
      if (e.terminada) break;
      await new Promise((ok) => setTimeout(ok, 1000));
    }
    if (!ainda() && !r.terminada) api("/v1/play/bibliotecas_cancelar", { id: job }).catch(() => {});
  }
  if (ainda() && !(d.itens || []).length && !(r.jogos || []).length && !(r.pendentes || []).length)
    alvo.prepend(el("p", { class: "falha", style: "margin:1em var(--margem)" }, "Não encontrei “" + q + "”. Confira o nome ou tente parte dele."));
}

// ---------------------------------------------------------------------------------------------- página do jogo
let VOLTA = null;
const PILHA = [];
async function abrirPagina(x) {
  if (!$("#pagina").hidden && PILHA.length) PILHA.push(x); else { PILHA.length = 0; PILHA.push(x);
    VOLTA = { foco: document.activeElement, scroll: window.scrollY }; }
  const p = $("#pagina");
  p.hidden = false; p.scrollTop = 0;
  p.replaceChildren(el("div", { class: "corpo" }, el("div"), el("p", { class: "carregando" }, "Carregando " + x.titulo + "…")));
  // 1º o que já está no Deck (instantâneo); a sinopse/ficha que faltar chega em seguida sem tirar o seu foco
  const q = new URLSearchParams({ ref: x.ref, titulo: x.titulo, console: x.console || "" });
  const completo = FICHAS.get(chaveRef(x));
  const j = completo ? await completo : await api("/v1/play/jogo?" + q + "&rapido=1");
  if (p.hidden || PILHA[PILHA.length - 1] !== x) return;
  if (j.erro) { p.replaceChildren(el("div", { class: "corpo" }, el("div"), el("p", { class: "falha" }, j.erro))); return; }
  renderPagina(Object.assign({}, x, j));
  if (!j.completo) {
    const cheio = await fichaCache(x);
    if (p.hidden || PILHA[PILHA.length - 1] !== x || cheio.erro || !cheio.completo) return;
    const focaveisAntes = [...p.querySelectorAll(".f")];
    const i = focaveisAntes.indexOf(document.activeElement);
    const rolagem = p.scrollTop;
    renderPagina(Object.assign({}, x, cheio));
    p.scrollTop = rolagem;
    const depois = [...p.querySelectorAll(".f")];
    if (i >= 0 && depois[i]) depois[i].focus({ preventScroll: true });
  }
}

function fecharPagina() {
  const p = $("#pagina");
  if (p.hidden) return false;
  if (PILHA.length > 1) { PILHA.pop(); const ant = PILHA.pop(); abrirPagina(ant); return true; }
  PILHA.length = 0;
  p.hidden = true; p.replaceChildren();
  if (VOLTA) { window.scrollTo(0, VOLTA.scroll); if (VOLTA.foco && document.contains(VOLTA.foco)) VOLTA.foco.focus({ preventScroll: true }); }
  return true;
}

function renderPagina(j) {
  const p = $("#pagina");
  const fundo = el("div", { class: "fundo" });
  const bg = new Image(); bg.onload = () => { fundo.style.backgroundImage = `url("${bg.src}")`; }; bg.src = imgUrl(j, "fundo");
  const poster = el("img", { class: "poster", alt: "", src: imgUrl(j) });
  poster.addEventListener("error", () => { poster.removeAttribute("src"); });
  const f = j.ficha || {};
  const meta = [j.console_nome, f.ano, (f.generos || []).slice(0, 3).join(", ")].filter(Boolean);
  const linhas = [["Desenvolvedora", f.desenvolvedora], ["Publicadora", f.publicadora], ["Franquia", f.franquia],
    ["Plataformas", f.plataformas], ["Modos", f.modos], ["Onde está", j.onde && j.onde.length ? j.onde : ["em nenhum aparelho"]]]
    .filter(([, v]) => v && v.length);
  const fazer = async (corpo, depois) => {
    const r = await api("/v1/play/acao", Object.assign({ ref: j.ref, titulo: j.titulo, console: j.console, gid: j.gid }, corpo));
    if (r.resultados) return depois && depois(r);
    aviso(r.texto || r.erro || "ok", !r.ok);
    if (r.ok && depois) depois(r);
  };
  const recarregar = () => { HOME = null; FICHAS.delete(chaveRef(j)); if (p.contains(fundo)) abrirPaginaSemVolta(j); };
  // Baixar -> confirmação no próprio Commander (jogo, edição, tamanho, origem, destino, autorização) -> Aprovar
  const paginaFundo = fundo;
  const confirmarDownload = async (extra) => {
    if (confirmarDownload.emAndamento || $(".conf-fundo")) return;
    confirmarDownload.emAndamento = true;
    const foco = document.activeElement;
    let r;
    try {
      r = await api("/v1/play/acao", Object.assign({ ref: j.ref, titulo: j.titulo, console: j.console, acao: "preparar_download", destino: "deck" }, extra));
    } catch (e) {
      return aviso("Conexão interrompida ao preparar.", true);
    } finally {
      confirmarDownload.emAndamento = false;
    }
    if (!p.contains(paginaFundo) || p.hidden || $(".conf-fundo")) return;
    if (!r.ok || !r.confirmacao?.pedido) return aviso(r.erro || "Confirmação inválida", true);
    const c = r.confirmacao;
    const linha = (k, v) => v ? el("div", { class: "conf-linha" }, el("span", { class: "apoio" }, k), el("b", null, String(v))) : null;
    const fundo = el("div", { class: "conf-fundo" });
    const fechar = () => { fundo.remove(); if (foco?.isConnected) foco.focus(); else focarPrimeiro(); };
    fundo._fechar = fechar;
    // destino escolhido ANTES do Aprovar; só os compatíveis vêm do servidor (que confere de novo na aprovação)
    // sem a lista não há escolha segura: avisa em vez de mandar para o Deck sem o dono saber
    if (!Array.isArray(c.destinos) || !c.destinos.length) return aviso("Não consegui consultar os destinos. Tente de novo.", true);
    const destinos = c.destinos;
    let destinoId = destinos.some((d) => d.id === c.destino_id) ? c.destino_id : destinos[0].id;
    const comoDestino = el("p", { class: "apoio" }, (destinos.find((d) => d.id === destinoId) || {}).como || "");
    const chipsDestino = destinos.map((d) => {
      const b = el("button", { class: "chip f" + (d.id === destinoId ? " on" : ""), role: "radio",
        "aria-checked": String(d.id === destinoId), onclick: () => {
          destinoId = d.id;
          chipsDestino.forEach((x) => { const on = x._id === d.id; x.classList.toggle("on", on); x.setAttribute("aria-checked", String(on)); });
          comoDestino.textContent = d.como || "";
        } }, d.nome);
      b._id = d.id;
      return b;
    });
    const seletor = destinos.length > 1 ? el("div", { class: "secao" }, el("span", { class: "apoio" }, "Destino"),
      el("div", { class: "chips", role: "radiogroup" }, chipsDestino), comoDestino) : null;
    const aprovar = el("button", { class: "btn f principal", onclick: async () => {
      aprovar.disabled = true; aprovar.textContent = "Iniciando…";
      try {
        const x = await api("/v1/play/acao", { acao: "aprovar_download", pedido: c.pedido, destino: destinoId });
        fechar(); aviso(x.texto || x.erro || "Sem resposta da operação", x.ok !== true);
      } catch (e) {
        fechar(); aviso("Conexão interrompida. Confira a fila antes de solicitar novamente.", true);
      }
    } }, "Aprovar");
    fundo.append(el("div", { class: "conf-caixa", role: "dialog", "aria-modal": "true" },
      el("h3", null, "Confirmar download"),
      linha("Jogo", c.jogo), linha("Edição", c.edicao), linha("Plataforma", (c.plataforma || "").toUpperCase()), linha("Tamanho", c.tamanho),
      linha("Origem", c.origem), seletor ? null : linha("Destino", c.destino), linha("Autorização", c.autorizacao), seletor,
      el("p", { class: "apoio" }, c.depois),
      el("div", { class: "botoes" }, aprovar, el("button", { class: "btn f", onclick: fechar }, "Cancelar"))));
    document.body.append(fundo);
    aprovar.focus();
  };
  // "Baixar em…" (§10): um botão por aparelho; marcar vários; nada acontece até "Baixar nos marcados"
  const marcados = new Set();
  const comoTxt = el("p", { class: "apoio", style: "margin:.6em 0 0" }, "Marque onde quer o jogo.");
  const dest = (j.destinos || []).map((d) => {
    const b = el("button", { class: "chip f destino " + d.estado + (d.estado === "tem" ? " on" : ""),
      onclick: () => {
        comoTxt.textContent = d.nome + ": " + d.como;
        if (d.estado !== "pode") return;
        marcados.has(d.id) ? marcados.delete(d.id) : marcados.add(d.id);
        b.classList.toggle("on", marcados.has(d.id));
        botaoBaixar.disabled = !marcados.size;
      } }, (d.estado === "tem" ? "✓ " : "") + d.nome);
    b.addEventListener("focus", () => { comoTxt.textContent = d.nome + ": " + d.como; });
    return b;
  });
  const botaoBaixar = el("button", { class: "btn principal f", disabled: true, onclick: async () => {
    const lista = [...marcados];
    if (lista.includes("celular")) { if (APP) APP.baixarNoCelular(j.chave); else aviso("No celular: abra este jogo pelo app do Commander.", true); }
    const outros = lista.filter((d) => d !== "celular");
    if (!outros.length) return;
    const r = await api("/v1/play/acao", { acao: "baixar_em", destinos: outros, ref: j.ref, titulo: j.titulo, console: j.console });
    if (r.resultados) mostrarFontes(r);
    aviso(r.texto || r.erro || "ok", !r.ok);
  } }, "Baixar nos marcados");
  const temAlgumPode = (j.destinos || []).some((d) => d.estado === "pode");
  // mesmo jogo em várias plataformas (Wikidata): começa na original, troca aqui (12/12)
  const plats = (j.plataformas || []).length > 1 ? el("div", { class: "chips", style: "margin-bottom:.6em" },
    el("span", { class: "apoio", style: "align-self:center" }, "Plataforma:"),
    j.plataformas.map((pl) => el("button", { class: "chip f" + (pl.console === j.console ? " on" : ""),
      onclick: () => { if (pl.console !== j.console) abrirPaginaSemVolta(Object.assign({}, j, { console: pl.console })); } }, pl.nome))) : null;
  // plataforma desconhecida: o dono escolhe e a página reabre já com onde roda e destinos
  const escolherPlat = (j.escolher_plataforma || []).length ? el("div", { class: "secao" }, el("h3", null, "Qual plataforma?"),
    el("p", { class: "apoio" }, "Não identifiquei a plataforma. Escolha para ver onde roda e baixar:"),
    el("div", { class: "chips" }, j.escolher_plataforma.map((pl) => el("button", { class: "chip f",
      onclick: () => abrirPaginaSemVolta(Object.assign({}, j, { console: pl.console })) }, pl.nome)))) : null;
  // bibliotecas cadastradas: procurar este jogo e baixar dali (um toque por jogo)
  const libRes = el("div", null, el("p", { class: "apoio" }, "Consultando suas bibliotecas…"));
  const secLib = el("div", { class: "secao" }, el("h3", null, "Nas suas bibliotecas"), libRes);
  api("/v1/play/bibliotecas?q=" + encodeURIComponent(j.titulo) + (j.console ? "&console=" + j.console : "")).then((r) => {
    if (!libRes.isConnected) return;
    if (r.erro) { libRes.replaceChildren(el("p", { class: "falha" }, r.erro)); return; }
    const ofertas = (r.jogos || []).flatMap((g) => g.ofertas.map((o) => Object.assign({ plataforma: g.plataforma }, o)));
    libRes.replaceChildren(...(ofertas.length ? ofertas.slice(0, 20).map((o) => el("div", { class: "item" },
      el("div", null, o.titulo), el("div", { class: "sub" }, [o.biblioteca_nome, (o.plataforma || "").toUpperCase(), o.tamanho, o.regiao, o.versao].filter(Boolean).join(" · ")),
      el("div", { class: "botoes" },
        o.aquisicao ? el("button", { class: "btn f principal", onclick: () => confirmarDownload({ oferta: o }) }, "Baixar") : null,
        ...(o.telegram_verificado || []).map((c) => el("button", { class: "btn f principal",
          onclick: () => confirmarDownload({ telegram_verificado_id: c.id, fingerprint: c.fingerprint }) },
          "Baixar via Telegram: " + c.titulo)),
        ...(o.catalogo_verificado || []).map((c) => el("button", { class: "btn f principal",
          onclick: () => confirmarDownload({ catalogo_id: c.id, titulo: c.titulo, console: c.plataforma }) },
          "Baixar do catálogo verificado: " + c.titulo)),
        (o.botao_cover != null || o.cmd_cover) ? el("button", { class: "btn f", onclick: async (ev) => {
          const btn = ev.currentTarget;
          btn.disabled = true;
          try {
            const c = await api("/v1/play/acao", { acao: "cover_biblioteca", oferta: o, ref: j.ref, titulo: j.titulo });
            if (btn.isConnected) aviso(c.erro || [c.idiomas ? "Idiomas: " + c.idiomas : "", c.avaliacao ? "Avaliação: " + c.avaliacao : "", (c.sinopse || c.texto_bruto || "").slice(0, 300)].filter(Boolean).join("\n") || "Sem informações de Cover.", !!c.erro || c.ok === false);
          } catch (e) {
            if (btn.isConnected) aviso("Conexão interrompida ao buscar Cover.", true);
          } finally { if (btn.isConnected) btn.disabled = false; }
        } }, "Informações (Cover)") : null),
      (o.aquisicao || (o.telegram_verificado || []).length || (o.catalogo_verificado || []).length) ? null : el("p", { class: "apoio" }, "Só descoberta: esta fonte não comprova o direito ao arquivo, então o Commander não baixa dela.")))
      : [el("p", { class: "apoio" }, Object.keys(r.fontes || {}).length ? "Nenhuma biblioteca tem este jogo." : "Nenhuma biblioteca cadastrada.")]));
  }).catch((e) => libRes.replaceChildren(el("p", { class: "apoio" }, "Falhou: " + e.message)));
  const secDestinos = j.destinos ? el("div", { class: "secao" }, el("h3", null, "Baixar em…"), plats,
    el("div", { class: "chips" }, dest), comoTxt,
    temAlgumPode ? el("div", { class: "botoes", style: "margin-top:.8em" }, botaoBaixar) : null) : null;
  const estadoCel = APP && j.chave && APP.noCelular ? APP.noCelular(j.chave) : "";
  if (estadoCel === "instalado") (j.destinos || []).forEach((d) => { if (d.id === "celular") { d.estado = "tem"; d.como = "Já está neste celular"; } });
  const doCelular = APP ? [
    estadoCel === "instalado" ? el("button", { class: "btn f principal", onclick: () => APP.jogarNoCelular(j.chave) }, "Jogar no celular") : null,
    estadoCel === "baixando" ? el("span", { class: "apoio" }, "Baixando para este celular… (o Android avisa quando terminar)") : null,

    j.console === "pc" && j.gid ? el("button", { class: "btn f", onclick: () => APP.jogarStreaming() }, "Jogar no celular (streaming)") : null] : [];
  const acoes = j.acoes.filter((a) => !(APP && a.id === "jogar") && (a.id === "jogar" || !j.destinos)).map((a) => el("button", { class: "btn f" + (a.principal ? " principal" : ""),
    onclick: () => a.id === "jogar" ? jogar(j) : fazer({ acao: a.id }, a.id === "onde_baixar" ? mostrarFontes : null) }, a.rotulo));
  const est = (e) => el("button", { class: "chip f" + (j.estado === e ? " on" : ""),
    onclick: () => fazer({ acao: "marcar", estado: j.estado === e ? "limpar" : e }, recarregar) }, j.estados[e]);
  const fontes = el("div", { class: "secao", id: "fontes" });
  const native = el("div", { class: "secao" });
  const mostrarNativo = (dados) => {
    if (!dados.projetos?.length) return;
    const instalarExperimental = (x) => el("button", { class: "btn f", onclick: async () => {
      if (!window.confirm("Instalar esta edição experimental no Deck? Ela não será a opção padrão de jogar.")) return;
      const r = await api("/v1/play/acao", { acao: "instalar_native_experimental", projeto: x.id, confirmar: true });
      aviso(r.texto || r.erro || "ok", !r.ok);
    } }, "Instalar experimental no Deck");
    const projeto = (x) => el("div", { class: "native-projeto" },
      el("h3", null, `${x.origem === "comunidade" ? "Port da comunidade" : "Port automático"} — ${x.edicao}`),
      el("p", null, `Estado: ${x.estado} · revisão de origem: ${x.revisao || "não informada"}`),
      x.etapas_comprovadas?.length ? el("div", null, el("strong", null, "O que esta edição tem comprovado"),
        el("ul", null, x.etapas_comprovadas.map((e) => el("li", null, e.texto)))) : null,
      x.bloqueios?.length ? el("div", null, el("strong", null, "Bloqueios"),
        el("ul", null, x.bloqueios.map((e) => el("li", null, e.texto)))) : null,
      x.pendencias?.length ? el("div", null, el("strong", null, "Pendente"),
        el("ul", null, x.pendencias.map((e) => el("li", null, e.texto)))) : null,
      x.comparacao ? el("p", { class: "apoio" }, "Comparação: " + x.comparacao.texto) : null,
      x.estado === "EXPERIMENTAL" ? el("p", { class: "apoio" }, "Versão experimental: só poderá ser instalada com escolha explícita; não é a opção padrão.") : null,
      x.pode_instalar_experimental ? instalarExperimental(x) : null,
      !x.pode_jogar ? el("p", { class: "apoio" }, "Sem botão de jogar: o port só fica disponível após certificação.") : null);
    native.replaceChildren(...dobra("Port nativo", el("div", null, dados.projetos.map(projeto))));
  };
  function mostrarFontes(r) {
    fontes.replaceChildren(el("h3", null, r.resultados.length ? "Onde baixar" : "Nenhuma fonte autorizada sua tem este jogo"),
      r.resultados.length ? null : el("p", { class: "apoio" }, "O jogo roda no aparelho; o que falta é o arquivo. Coloque seu dump (ou o link autorizado) no acervo do PC e ele aparece aqui."),
      r.fontes ? el("p", { class: "apoio" }, r.fontes) : null,
      r.traducao ? el("p", { class: "apoio" }, r.traducao) : null,
      el("div", { class: "lista-fontes" }, r.resultados.slice(0, 15).map((x) => el("button", { class: "item f",
        onclick: () => x.tem ? aviso("Esse você já tem.") : fazer({ acao: "baixar_fonte", i: x.i }) },
        el("div", null, x.titulo), el("div", { class: "sub" }, [x.autorizada ? "✓ autorizada (licença verificada)" : "fonte externa: só baixe se tiver o direito", x.versao_traducao ? "✓ versão da tradução" : "", x.console, x.tamanho, x.fonte, x.ptbr ? "PT-BR" : ""].filter(Boolean).join(" · "))))));
    fontes.querySelector(".f")?.focus();
  }
  // avaliação (§12): gostei/adorei/não gostei + motivos dos dois lados
  const av = { nota: j.avaliacao || null, gostei: new Set(j.gostei || []), nao_gostei: new Set(j.nao_gostei || []) };
  const salvarAv = () => fazer({ acao: "marcar", avaliacao: { nota: av.nota, gostei: [...av.gostei], nao_gostei: [...av.nao_gostei] } });
  const notas = el("div", { class: "chips" }, Object.entries(j.avaliacoes).map(([k, t]) => el("button", {
    class: "chip f" + (av.nota === k ? " on" : ""), onclick: (ev) => { av.nota = av.nota === k ? null : k;
      [...notas.children].forEach((c) => c.classList.toggle("on", c === ev.currentTarget && av.nota === k));
      const mv = p.querySelector(".motivos"); if (mv) mv.hidden = !av.nota; salvarAv(); } }, t)));
  const motivos = (lado, neg) => el("div", { class: "chips" }, j.motivos.map((m) => el("button", {
    class: "chip f" + (neg ? " neg" : "") + (av[lado].has(m) ? " on" : ""),
    onclick: (ev) => { av[lado].has(m) ? av[lado].delete(m) : av[lado].add(m); ev.currentTarget.classList.toggle("on"); salvarAv(); } }, m)));

  p.replaceChildren(fundo, el("div", { class: "corpo" },
    el("div", null, poster),
    el("div", null,
      el("h1", null, j.titulo),
      el("div", { class: "meta" }, meta.map((m) => el("span", null, m))),
      j.roda ? el("div", { class: "roda-pagina" }, "Roda em: " + j.roda.rotulo + (j.roda.nota ? "  (" + j.roda.nota + ")" : "")) : null,
      j.traducao ? el("div", { class: "roda-pagina" }, "Português: " + j.traducao.texto) : null,
      j.estado ? el("div", { class: "estado-atual" }, j.estados[j.estado] + (j.favorito ? " · Favorito" : "")) : null,
      j.sobre ? sinopse(j.sobre.texto) : el("p", { class: "apoio" }, "Ainda não achei uma sinopse confiável deste jogo."),
      j.sobre ? el("div", { class: "fonte" }, "Sinopse: " + j.sobre.fonte) : null,
      el("div", { class: "botoes", style: "margin-top:1.2em" }, doCelular, acoes,
        el("button", { class: "btn f" + (j.favorito ? " marcado" : ""), onclick: () => fazer({ acao: "marcar", favorito: !j.favorito }, recarregar) }, j.favorito ? "Favorito ✓" : "Favoritar")),
      el("div", { class: "secao", id: "trailer" }),
      native,
      escolherPlat,
      secLib,
      secDestinos,
      // página limpa (pedido 29/11): lista e avaliação ficam recolhidas atrás de um botão cada
      el("div", { class: "secao botoes" },
        dobra("Minha lista: " + (j.estado ? j.estados[j.estado] : "adicionar"),
          el("div", { class: "chips" }, ["quero", "proximo", "jogando", "zerado", "rejogar", "abandonado", "sem_interesse"].map(est))),
        dobra(av.nota ? "Sua avaliação: " + j.avaliacoes[av.nota] : "Avaliar",
          el("div", null, notas,
            el("div", { class: "motivos", hidden: !av.nota },
              el("h3", null, "Gostei de…"), motivos("gostei", false),
              el("h3", null, "Não gostei de…"), motivos("nao_gostei", true))))),
      fontes,
      linhas.length ? el("dl", { class: "ficha" }, linhas.map(([k, v]) => [el("dt", null, k), el("dd", null, [].concat(v).join(", "))])) : null,
      f.fonte ? el("div", { class: "fonte" }, "Ficha técnica: " + f.fonte) : null)),
    el("div", { class: "relacionados", id: "rel" }));
  api("/v1/play/native?" + new URLSearchParams({ titulo: j.titulo })).then((dados) => {
    if (!p.hidden && !dados.erro) mostrarNativo(dados);
  });
  // §21 trailer oficial: só um botão; o vídeo só carrega e toca se você pedir
  api("/v1/play/trailer?" + new URLSearchParams({ titulo: j.titulo })).then((t) => {
    const box = $("#trailer");
    if (!fundo.isConnected || p.hidden || !box || !t.url) return;
    box.append(el("button", { class: "btn f", onclick: () => {
      box.replaceChildren(el("video", { src: t.url, controls: true, autoplay: true, playsinline: true,
        style: "width:min(100%,640px);border-radius:10px;background:#000" }), el("div", { class: "fonte" }, "Trailer: " + t.fonte));
    } }, "Ver trailer"));
  });
  api("/v1/play/relacionados?" + new URLSearchParams({ titulo: j.titulo, tipo: "versoes" })).then((r) => {
    if (!fundo.isConnected || p.hidden || !r.linhas || r.linhas.length < 2) return;
    $("#rel").prepend(el("div", { class: "secao", style: "margin:0 var(--margem)" }, el("h3", null, r.titulo),
      el("dl", { class: "ficha" }, r.linhas.map((v) => [el("dt", null, v.console_nome),
        el("dd", null, [v.nota ? "Nota " + v.nota : "sem nota", "roda em: " + v.roda].join(" · "))])),
      el("div", { class: "fonte" }, "Fonte: " + r.fonte)));
  });
  for (const tipo of ["franquia", "parecidos"]) {
    api("/v1/play/relacionados?" + new URLSearchParams({ titulo: j.titulo, tipo })).then((r) => {
      if (!fundo.isConnected || p.hidden || !r.itens || !r.itens.length) return;
      const sec = montarFileira({ id: "rel-" + tipo, titulo: r.titulo, itens: r.itens }, $("#rel"));
      if (tipo === "franquia" && r.itens.length > 1) sec.insertBefore(el("div", { class: "botoes", style: "margin:0 var(--margem) .4em" },
        el("button", { class: "btn f", onclick: async () => { const m = await api("/v1/play/acao", { acao: "maratona", titulo: j.titulo });
          aviso(m.texto || m.erro, !m.ok); HOME = null; } }, "Maratona: pôr a franquia na minha lista")), sec.querySelector(".trilho"));
    });
  }
  // baixando para o celular: confere a cada 4 s e, quando terminar, mostra "Jogar no celular" sozinho
  if (estadoCel === "baixando") {
    const t = setInterval(() => {
      if (!fundo.isConnected || p.hidden) { clearInterval(t); return; }
      if (APP.noCelular(j.chave) === "instalado") { clearInterval(t); FICHAS.delete(chaveRef(j)); abrirPaginaSemVolta(j); }
    }, 4000);
  }
  (p.querySelector(".btn.principal") || p.querySelector(".f"))?.focus();
}

// botão que mostra/esconde um bloco (lista, avaliação)
function dobra(rotulo, conteudo) {
  const caixa = el("div", { class: "dobra", hidden: true }, conteudo);
  const b = el("button", { class: "btn f", "aria-expanded": "false", onclick: () => {
    caixa.hidden = !caixa.hidden; b.setAttribute("aria-expanded", String(!caixa.hidden));
    if (!caixa.hidden) caixa.querySelector(".f")?.focus();
  } }, rotulo + " ▾");
  return [b, caixa];
}

// §22 sem spoilers: com a opção ligada no Perfil, só a 1ª frase; o resto só se você pedir
let SEM_SPOILERS = false;
api("/v1/play/perfil").then((d) => { SEM_SPOILERS = !!(d.perfil && d.perfil.sem_spoilers); });
function sinopse(texto) {
  const p = el("p", { class: "sinopse" });
  const primeira = (texto.match(/^.*?[.!?](\s|$)/) || [texto])[0];
  if (!SEM_SPOILERS || primeira.length >= texto.length - 5) { p.textContent = texto; return p; }
  p.textContent = primeira + " ";
  p.append(el("button", { class: "chip f", onclick: (ev) => { p.textContent = texto; } }, "mostrar tudo (pode ter spoiler)"));
  return p;
}

async function abrirPaginaSemVolta(x) {
  const volta = VOLTA;
  PILHA.pop();
  await abrirPagina(x);
  VOLTA = volta;
}

// ---------------------------------------------------------------------------------------------- abas
function irAba(nome) {
  if ($(".conf-fundo")) return;
  fecharPagina();
  for (const t of document.querySelectorAll(".tela")) t.hidden = t.id !== nome;
  for (const b of document.querySelectorAll(".aba")) b.classList.toggle("ativa", b.dataset.aba === nome);
  window.scrollTo(0, 0);
  if (nome === "inicio" && !$("#fileiras").children.length) carregarInicio();
  else if (nome === "lista") carregarLista();
  else if (nome === "descobrir") carregarDescobrir();
  else if (nome === "agora") carregarAgora();
  else if (nome === "perfil") carregarPerfil();
  else if (nome === "native") carregarNative();
  else if (nome === "buscar") $("#q").focus();
  else focarPrimeiro();
}
for (const b of document.querySelectorAll(".aba[data-aba]")) b.addEventListener("click", () => irAba(b.dataset.aba));
// Commander (mesmas telas do Commander Web, com controle e toque): no Deck em modo jogo e no app Android
$("#ir-commander")?.addEventListener("click", () => { location.href = "/web/?deck=1"; });
const ABAS = ["inicio", "descobrir", "agora", "lista", "native", "buscar", "perfil"];
const abaAtual = () => ABAS.find((a) => !document.getElementById(a).hidden) || "inicio";
function mudarAba(passo) {
  if ($(".conf-fundo")) return;
  const i = ABAS.indexOf(abaAtual());
  if (i + passo >= ABAS.length) { location.href = "/web/?deck=1"; return; }  // RB depois de Perfil: Commander
  irAba(ABAS[(i + passo + ABAS.length) % ABAS.length]);
}

// ---------------------------------------------------------------------------------------------- navegação espacial
function focaveis() {
  const modal = $(".conf-caixa");
  const raiz = modal || ($("#pagina").hidden ? document : $("#pagina"));
  return [...raiz.querySelectorAll(".f")].filter((e) => e.offsetParent !== null && !e.disabled &&
    ($("#pagina").hidden ? !e.closest("#pagina") && !e.closest(".tela[hidden]") : true));
}
function focarPrimeiro() {
  const raiz = $(".conf-caixa") || ($("#pagina").hidden ? document.getElementById(abaAtual()) : $("#pagina"));
  (raiz.querySelector(".btn.principal:not(:disabled)") || raiz.querySelector(".cartao") || raiz.querySelector(".f") || $(".aba.ativa"))?.focus();
}
function mover(dir) {
  const atual = document.activeElement;
  const lista = focaveis();
  if (!atual || !lista.includes(atual)) { focarPrimeiro(); return; }
  const a = atual.getBoundingClientRect();
  const ac = { x: a.left + a.width / 2, y: a.top + a.height / 2 };
  let melhor = null, mp = Infinity;
  for (const e of lista) {
    if (e === atual) continue;
    const r = e.getBoundingClientRect();
    const c = { x: r.left + r.width / 2, y: r.top + r.height / 2 };
    const dx = c.x - ac.x, dy = c.y - ac.y;
    let principal, lateral;
    if (dir === "dir") { if (r.left < a.right - 4) continue; principal = dx; lateral = Math.abs(dy); }
    else if (dir === "esq") { if (r.right > a.left + 4) continue; principal = -dx; lateral = Math.abs(dy); }
    else if (dir === "baixo") { if (r.top < a.bottom - 4) continue; principal = dy; lateral = Math.abs(dx); }
    else { if (r.bottom > a.top + 4) continue; principal = -dy; lateral = Math.abs(dx); }
    // mesma fileira ganha nas laterais; entre fileiras, o mais perto na horizontal
    // o topo fixo (abas) só ganha quando não há mais nada acima (29/11: subir da 3ª fileira pulava para as abas)
    const p = principal + lateral * (dir === "dir" || dir === "esq" ? 4 : 0.6) + (e.closest(".topo") && !atual.closest(".topo") ? 5000 : 0);
    if (p < mp) { mp = p; melhor = e; }
  }
  if (!melhor) return;
  melhor.focus({ preventScroll: true });
  // subir/descer: a fileira vai para o meio da tela (29/11: no RG505 o nome embaixo da capa ficava cortado).
  // UMA rolagem só (duas rolagens suaves juntas se cancelavam e a página não andava)
  const vertical = dir === "baixo" || dir === "cima";
  if (!vertical) { melhor.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "smooth" }); return; }
  const trilho = melhor.closest(".trilho");
  if (trilho) {  // na horizontal, só o necessário dentro da fileira (sem animar, para não brigar com a vertical)
    const t = trilho.getBoundingClientRect(), c = melhor.getBoundingClientRect();
    if (c.left < t.left) trilho.scrollLeft -= t.left - c.left + 16;
    else if (c.right > t.right) trilho.scrollLeft += c.right - t.right + 16;
  }
  const topo = $(".topo")?.offsetHeight || 64;
  const bloco = (melhor.closest(".fileira") || melhor).getBoundingClientRect();
  const c = melhor.getBoundingClientRect();
  const area = innerHeight - topo;
  const delta = bloco.height <= area - 16
    ? bloco.top + bloco.height / 2 - (topo + area / 2)       // cabe: fileira no meio da área abaixo do topo
    : c.bottom + 28 - innerHeight;                            // não cabe: o nome do cartão encosta embaixo
  if (Math.abs(delta) > 4) window.scrollBy({ top: delta, behavior: "smooth" });
}
// botão voltar do Android (app do celular): fecha a página/aba; no Início devolve "sair" para o app
function voltarApp() {
  if ($(".conf-fundo")) { $(".conf-fundo")._fechar(); return "ok"; }
  if (!$("#pagina").hidden) { fecharPagina(); return "ok"; }
  if (abaAtual() !== "inicio") { irAba("inicio"); return "ok"; }
  return "sair";
}
function voltar() {
  if ($(".conf-fundo")) { $(".conf-fundo")._fechar(); return; }
  if (fecharPagina()) return;
  if (abaAtual() !== "inicio") irAba("inicio");
}
function acaoY() {
  if (abaAtual() === "descobrir" && $("#pagina").hidden) { $("#swipe .btn.principal")?.click(); return; }
  const a = document.activeElement;
  if (!a || !a.classList.contains("cartao")) return;
  const titulo = a.dataset.titulo;
  const x = acharItem(titulo);
  if (!x) return;
  api("/v1/play/acao", { acao: "marcar", estado: "quero", ref: x.ref, titulo: x.titulo, console: x.console }).then((r) => {
    aviso(r.ok ? x.titulo + " entrou na sua lista." : r.erro, !r.ok); HOME = null; });
}
function acaoX() {
  if (abaAtual() !== "descobrir" || !$("#pagina").hidden) return;
  [...document.querySelectorAll("#swipe .btn")].find((b) => b.textContent === "Talvez depois")?.click();
}
function acharItem(titulo) {
  for (const f of (HOME && HOME.fileiras) || []) for (const x of f.itens) if (x.titulo === titulo) return x;
  return null;
}

function ativarFoco() {
  if ($(".conf-caixa") && !focaveis().includes(document.activeElement)) { focarPrimeiro(); return; }
  const alvo = document.activeElement;
  if (alvo && typeof alvo.click === "function") alvo.click();
  else { focarPrimeiro(); document.activeElement?.click?.(); }
}
function teclaDoControle(e) {
  if ($(".conf-caixa") && e.key === "Tab") {
    e.preventDefault();
    const lista = focaveis();
    if (lista.length) {
      const i = lista.indexOf(document.activeElement);
      lista[(i + (e.shiftKey ? -1 : 1) + lista.length) % lista.length].focus();
    }
    return;
  }
  // Steam Input pode chegar como teclado no navegador do modo jogo.
  const campo = e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA";
  const map = { ArrowRight: "dir", ArrowLeft: "esq", ArrowDown: "baixo", ArrowUp: "cima",
    Right: "dir", Left: "esq", Down: "baixo", Up: "cima" };
  const direcao = map[e.key] || map[e.code];
  if (direcao && !(campo && (direcao === "esq" || direcao === "dir"))) { e.preventDefault(); mover(direcao); return; }
  if (campo) return;
  if (["PageUp", "L1", "GamepadL1"].includes(e.key) || ["PageUp", "GamepadL1"].includes(e.code)) { e.preventDefault(); mudarAba(-1); return; }
  if (["PageDown", "R1", "GamepadR1"].includes(e.key) || ["PageDown", "GamepadR1"].includes(e.code)) { e.preventDefault(); mudarAba(1); return; }
  if (["Enter", "NumpadEnter", " ", "Spacebar", "Accept", "GamepadA"].includes(e.key)) { e.preventDefault(); ativarFoco(); return; }
  if (["Escape", "BrowserBack", "Cancel", "GamepadB", "Backspace"].includes(e.key)) { e.preventDefault(); voltar(); return; }
  if (["y", "Y", "GamepadY"].includes(e.key)) { e.preventDefault(); acaoY(); return; }
  if (["x", "X", "GamepadX"].includes(e.key)) { e.preventDefault(); acaoX(); }
}
document.addEventListener("keydown", teclaDoControle, true);
window.addEventListener("gamepadconnected", () => setTimeout(focarPrimeiro, 0));

// controle (Gamepad API): A=0 B=1 X=2 Y=3 LB=4 RB=5, direcional 12-15, analógico esquerdo
const REP = { atraso: 380, passo: 120 };
const estado = {};
function botao(id, ativo, fn, repetir) {
  const s = estado[id] || (estado[id] = { ativo: false, t: 0, n: 0 });
  const agora = performance.now();
  if (ativo && !s.ativo) { fn(); s.t = agora + REP.atraso; }
  else if (ativo && repetir && agora > s.t) { fn(); s.t = agora + REP.passo; }
  s.ativo = ativo;
}
function gamepads() {
  try { return navigator.getGamepads?.() || navigator.webkitGetGamepads?.() || []; } catch (e) { return []; }
}
function botaoPressionado(g, i) {
  const b = g.buttons && g.buttons[i];
  return !!(b && (b.pressed || Number(b.value) > 0.55));
}
function laco() {
  for (const g of gamepads()) {
    if (!g) continue;
    // Steam Deck normalmente segue o mapeamento padrão (12–15), mas alguns
    // layouts expõem o direcional como eixos 6/7 e apenas atualizam `value`.
    const ax = Number(g.axes?.[0]) || 0, ay = Number(g.axes?.[1]) || 0;
    const dx = Number(g.axes?.[6]) || 0, dy = Number(g.axes?.[7]) || 0;
    botao("dir", botaoPressionado(g, 15) || ax > 0.55 || dx > 0.55, () => mover("dir"), true);
    botao("esq", botaoPressionado(g, 14) || ax < -0.55 || dx < -0.55, () => mover("esq"), true);
    botao("baixo", botaoPressionado(g, 13) || ay > 0.55 || dy > 0.55, () => mover("baixo"), true);
    botao("cima", botaoPressionado(g, 12) || ay < -0.55 || dy < -0.55, () => mover("cima"), true);
    botao("a", botaoPressionado(g, 0), ativarFoco);
    botao("b", botaoPressionado(g, 1), voltar);
    botao("y", botaoPressionado(g, 3), acaoY);
    botao("x", botaoPressionado(g, 2), acaoX);
    botao("lb", botaoPressionado(g, 4), () => mudarAba(-1));
    botao("rb", botaoPressionado(g, 5), () => mudarAba(1));
    break;
  }
  requestAnimationFrame(laco);
}
requestAnimationFrame(laco);
// enquanto um jogo está na frente, a página fica em segundo plano: nada de trabalho à toa
document.addEventListener("visibilitychange", () => { if (!document.hidden && abaAtual() === "inicio" && !HOME) carregarInicio(); });

irAba("inicio");

// Tela acesa enquanto vídeo toca (pedido 29/11: "to vendo uma cutscene e bloqueia no meio"). No app do celular/RG505
// avisa o Android (DCApp.telaLigada); no navegador do Deck usa o Wake Lock. Pausou, acabou ou saiu: libera.
const TELA = { trava: null };
async function telaAcesa(ligada) {
  try { window.DCApp?.telaLigada?.(ligada); } catch (e) { /* app antigo sem a função */ }
  try {
    if (ligada && !TELA.trava && navigator.wakeLock) TELA.trava = await navigator.wakeLock.request("screen");
    if (!ligada && TELA.trava) { await TELA.trava.release(); TELA.trava = null; }
  } catch (e) { TELA.trava = null; }
}
const algumVideoTocando = () => [...document.querySelectorAll("video, audio")].some((v) => !v.paused && !v.ended);
for (const ev of ["play", "playing"]) document.addEventListener(ev, () => telaAcesa(true), true);
for (const ev of ["pause", "ended", "emptied"]) document.addEventListener(ev, () => telaAcesa(algumVideoTocando()), true);
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && algumVideoTocando()) { TELA.trava = null; telaAcesa(true); }
});

// Capa ausente/quebrada (pedido 12/12): nunca o ícone de imagem quebrada; vira um cartão com o nome do jogo.
document.addEventListener("error", (e) => {
  const img = e.target;
  if (!(img instanceof HTMLImageElement) || img.dataset.semCapa) return;
  img.dataset.semCapa = "1";
  const titulo = new URLSearchParams((img.getAttribute("src") || "").split("?")[1] || "").get("titulo") || img.alt || "";
  const div = document.createElement("div");
  div.className = (img.className || "") + " sem-capa";
  div.textContent = titulo;
  img.replaceWith(div);
}, true);
