// COMMANDER — CONVERSA COM O TELEGRAM (13/12). Janela flutuante fora da tela principal: continua aberta (ou
// minimizada) enquanto você usa o resto do Commander. Usa a sessão do Telegram do Deck e só as conversas
// cadastradas em Bibliotecas. Mostra as mensagens como chegaram (texto, fotos, links, botões); nada é interpretado.
const conv = { bib: null, nome: '', msgs: [], assin: '', aberta: false, min: false, timer: null, lendo: false, fotos: new Map(), erro: '' };

function convApi(op, body) { return api('/telegram/' + op, { method: 'POST', body: { biblioteca: conv.bib, ...body } }); }

function convLinkar(t) {  // texto já escapado -> links http(s) clicáveis
  return t.replace(/https?:\/\/[^\s<>"']+/g, (u) => `<a href="${u}" target="_blank" rel="noopener noreferrer">${u}</a>`);
}

function convBolha(m) {
  const fotos = m.foto ? `<img class="conv-foto" data-foto="${m.id}" alt="foto" ${conv.fotos.get(m.id) ? `src="${conv.fotos.get(m.id)}"` : ''}>` : '';
  const arq = m.arquivo ? `<div class="conv-arq">📎 ${esc(m.arquivo.nome)} <small>(${(m.arquivo.bytes / 1e6).toFixed(1)} MB)</small></div>` : '';
  const links = (m.links || []).map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.texto || l.url)}</a>`).join(' · ');
  const botoes = (m.botoes || []).map((linha, i) => `<div class="conv-linha">${linha.map((b, j) =>
    b.tipo === 'url' && b.url ? `<a class="btn ghost" href="${esc(b.url)}" target="_blank" rel="noopener noreferrer">${esc(b.texto)} ↗</a>`
      : b.tipo === 'callback' || b.tipo === 'texto' ? `<button class="ghost" data-conv-btn="${m.id}" data-i="${i}" data-j="${j}">${esc(b.texto)}</button>`
        : `<button class="ghost" disabled title="Esse tipo de botão só funciona no app do Telegram">${esc(b.texto)}</button>`).join('')}</div>`).join('');
  const hora = m.data ? new Date(m.data * 1000).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : '';
  return `<div class="conv-msg ${m.out ? 'eu' : 'ele'}">${fotos}${m.texto ? `<div class="conv-txt">${convLinkar(esc(m.texto))}</div>` : ''}${links ? `<div>${links}</div>` : ''}${arq}${botoes}
    <small class="conv-hora">${hora}${m.editada ? ' · editada' : ''}</small></div>`;
}

function convPainel() {
  let p = document.getElementById('conv');
  if (!p) {
    p = document.createElement('div');
    p.id = 'conv';
    p.innerHTML = `<div class="conv-topo"><b id="conv-nome"></b><span><button class="ghost" data-conv="min" title="Voltar ao Commander (a conversa continua)">—</button><button class="ghost" data-conv="fechar" title="Fechar">✕</button></span></div>
      <div id="conv-lista" class="conv-lista"></div><div id="conv-aviso" class="conv-aviso"></div>
      <div class="conv-envio"><textarea id="conv-texto" rows="2" placeholder="Mensagem (Enter envia, Shift+Enter quebra a linha)"></textarea><button data-conv="enviar">Enviar</button></div>`;
    document.body.appendChild(p);
    const bolinha = document.createElement('button');
    bolinha.id = 'conv-bolinha';
    bolinha.dataset.conv = 'restaurar';
    document.body.appendChild(bolinha);
    p.querySelector('#conv-texto').addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); convEnviar(); }
    });
    p.querySelector('#conv-texto').addEventListener('input', (e) => localStorage.setItem('conv-rascunho', e.target.value));
  }
  return p;
}

function convMostrar() {
  const p = convPainel(), bol = document.getElementById('conv-bolinha');
  p.hidden = !conv.aberta || conv.min;
  bol.hidden = !conv.aberta || !conv.min;
  bol.textContent = '💬 ' + conv.nome;
  document.getElementById('conv-nome').textContent = '💬 ' + conv.nome;
  document.getElementById('conv-aviso').textContent = conv.erro;
}

function convDesenhar() {
  const l = document.getElementById('conv-lista');
  const noFim = l.scrollHeight - l.scrollTop - l.clientHeight < 60;
  l.innerHTML = conv.msgs.map(convBolha).join('') || '<p class="empty">Nenhuma mensagem ainda. Escreva abaixo.</p>';
  l.querySelectorAll('img[data-foto]:not([src])').forEach(convFoto);
  if (noFim) l.scrollTop = l.scrollHeight;
}

async function convFoto(img) {
  const id = Number(img.dataset.foto);
  if (conv.fotos.has(id)) { img.src = conv.fotos.get(id); return; }
  try {
    const r = await convApi('conversa_foto', { msg_id: id });
    if (r.ok) { conv.fotos.set(id, r.dados); img.src = r.dados; }
  } catch (e) { /* foto ainda baixando: tenta no próximo ciclo */ }
}

async function convLer() {
  if (!conv.aberta || conv.lendo) return;
  conv.lendo = true;
  try {
    const r = await convApi('conversa', { limite: 40 });
    if (r.ok && Array.isArray(r.mensagens)) {
      conv.erro = '';
      const assin = JSON.stringify(r.mensagens);
      if (assin !== conv.assin) { conv.assin = assin; conv.msgs = r.mensagens; convDesenhar(); }
    } else if (!r.ok) conv.erro = r.erro || 'Telegram indisponível agora';
  } catch (e) { conv.erro = 'Sem conexão com o Deck: tento de novo sozinho.'; }
  finally { conv.lendo = false; convMostrar(); convAgendar(); }
}

function convAgendar(ms) {
  clearTimeout(conv.timer);
  if (!conv.aberta) return;
  conv.timer = setTimeout(convLer, ms ?? (conv.min || document.hidden ? 15000 : 4000));
}

async function convEnviar() {
  const t = document.getElementById('conv-texto'), texto = t.value.trim();
  if (!texto) return;
  t.disabled = true;
  try {
    const r = await convApi('conversa_enviar', { texto });
    if (!r.ok) return toast(r.erro || 'Não enviei');
    if (r.ocupado) return toast('O Telegram está ocupado com uma pesquisa; tente de novo em instantes.');
    t.value = ''; localStorage.removeItem('conv-rascunho');
    convAgendar(800);
  } catch (e) { toast(e.message); } finally { t.disabled = false; t.focus(); }
}

async function convClicar(b) {
  b.disabled = true;
  try {
    const r = await convApi('conversa_clicar', { msg_id: Number(b.dataset.convBtn), linha: Number(b.dataset.i), coluna: Number(b.dataset.j) });
    if (!r.ok) toast(r.erro || 'Não consegui tocar no botão');
    else if (r.resposta) toast(r.resposta);
    convAgendar(800);
  } catch (e) { toast(e.message); } finally { b.disabled = false; }
}

function abrirConversa(bibId, nome) {
  if (conv.bib !== bibId) { conv.msgs = []; conv.assin = ''; conv.fotos = new Map(); conv.erro = ''; }
  Object.assign(conv, { bib: bibId, nome: nome || 'Telegram', aberta: true, min: false });
  localStorage.setItem('conv-aberta', JSON.stringify({ bib: bibId, nome: conv.nome }));
  convPainel();
  const t = document.getElementById('conv-texto');
  if (!t.value) t.value = localStorage.getItem('conv-rascunho') || '';
  convMostrar(); convDesenhar(); convLer();
  if (document.documentElement.matches('.deck,.controle')) setTimeout(() => document.getElementById('conv-texto')?.focus(), 50);
}

// B do controle / voltar do Android: primeiro minimiza a conversa (volta ao Commander sem perdê-la)
window.convVoltar = () => {
  if (!conv.aberta || conv.min) return false;
  conv.min = true; convMostrar(); convAgendar();
  return true;
};

document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-conv],[data-conv-btn]');
  if (!b) return;
  if (b.dataset.convBtn) return convClicar(b);
  const a = b.dataset.conv;
  if (a === 'enviar') return convEnviar();
  if (a === 'min') { conv.min = true; convMostrar(); return convAgendar(); }
  if (a === 'restaurar') { conv.min = false; convMostrar(); convDesenhar(); return convLer(); }
  if (a === 'fechar') { conv.aberta = false; clearTimeout(conv.timer); localStorage.removeItem('conv-aberta'); convMostrar(); }
});
document.addEventListener('visibilitychange', () => { if (conv.aberta && !document.hidden) convAgendar(200); });
// recarregou a página: reabre a conversa que estava aberta, com o rascunho
try { const s = JSON.parse(localStorage.getItem('conv-aberta') || 'null'); if (s) setTimeout(() => state.token && abrirConversa(s.bib, s.nome), 1500); } catch (e) { /* nada guardado */ }
