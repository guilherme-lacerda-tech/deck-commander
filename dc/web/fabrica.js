// Commander Web — Empresa Virtual (IA), Remaster e gerenciador de arquivos/transferência em dois painéis.
// Carregado antes de app.js: usa os helpers globais dele (state, api, esc, fmt, table, toast, render, transferir_jogos).
// Tudo vem de dados reais: /v1/web/fabrica (resumo que o worker do PC envia), /v1/web/fontes|arquivos|transferencias.
const dur=s=>s==null?'—':s<90?`${Math.round(s)} s`:s<5400?`${Math.round(s/60)} min`:`${(s/3600).toFixed(1)} h`;
const quando=ts=>ts?new Date(ts*1000).toLocaleString('pt-BR',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'—';
const gb=n=>n==null?'—':n>=1e9?`${(n/1e9).toFixed(2)} GB`:fmt(n);
const fab={painel:{origem:{fonte:'',caminho:'',sel:new Set(),dados:null},destino:{fonte:'',caminho:'',dados:null}},timer:null};

async function fabricaDados(){return api('/fabrica')}
async function pedir(acao,extra={}){let r=await api('/fabrica',{method:'POST',body:{acao,...extra}});toast(r.mensagem||'Pedido registrado')}

async function ia(){
  let d=await fabricaDados();
  if(!d.disponivel)return `<h1>Commander AI</h1><p class="notice">${esc(d.motivo)}</p>`;
  let velho=d.idade_s>1800?`<p class="notice bad">Resumo de ${dur(d.idade_s)} atrás: o PC pode estar desligado ou o worker parado.</p>`:'';
  let cards=d.ias.map(x=>`<div class="card"><span class="eyebrow">${esc({ollama:'Ollama · notebook',ps4:'Garlic · PS4',nuvem:'Nuvem gratuita'}[x.slot]||x.slot)}</span>
    <strong>${x.ok_24h}/${x.n_24h}</strong><small>aprovadas em 24 h · ${x.aprov_por_hora==null?'—':x.aprov_por_hora+'/h de inferência'} · ${x.horas_inferencia_24h} h inferindo</small>
    <p>${x.pausado?'<span class="tag bad">pausado</span>':x.atual?`<span class="tag ok">trabalhando</span> ${esc(x.atual)} <small>(${esc(x.modelo_atual||'')}, desde ${quando(x.atual_desde)})</small>`:`<span class="tag">ocioso há ${dur((x.ocioso_min||0)*60)}</span>`}</p>
    <p><small>Último: ${x.ultimo?`${esc(x.ultimo.etapa)} — ${x.ultimo.passou?'✅ aprovado':'❌ reprovado'} em ${dur(x.ultimo.inferencia_s)} (${quando(x.ultimo.ts)})`:'—'}</small></p>
    <div class="row-actions">${x.pausado?`<button data-f="retomar" data-slot="${x.slot}">Retomar</button>`:`<button class="ghost" data-f="pausar" data-slot="${x.slot}">Pausar</button>`}</div></div>`).join('');
  let val=(d.validacoes||[]).slice().reverse().map(v=>({...v,periodo:`${quando(v.inicio)} → ${quando(v.fim)}`}));
  let ev=Object.entries(d.planejador.eventos_24h||{}).map(([k,v])=>`${esc(k)}: ${v}`).join(' · ')||'—';
  return `<h1>Commander AI — Empresa Virtual</h1><p class="sub">Estado real enviado pelo worker do PC (${quando(d.ts)}). Heartbeat não conta como produtividade.</p>${velho}
  <div class="grid">${cards}</div>
  <div class="row-actions"><button class="ghost" data-f="pausar">Pausar tudo</button><button class="ghost" data-f="retomar">Retomar tudo</button><button class="ghost" data-f="reiniciar_seguro" data-confirma="Reiniciar o worker esperando as tarefas em andamento terminarem?">Reiniciar com segurança</button></div>
  <section class="block"><h2>Planejador</h2><p>${d.planejador.pendentes} tarefa(s) pendente(s) · último: ${esc(d.planejador.ultimo)}</p><p><small>24 h: ${ev}</small></p></section>
  <section class="block"><h2>Fila</h2>${table(d.fila,[['Etapa','etapa'],['Estado','estado'],['IA','slot'],['Prioridade',x=>`${esc(x.prioridade)} <button class="ghost" data-prio="${esc(x.id)}" data-val="${(x.prioridade||0)+10}">↑</button>`]])}</section>
  <section class="block"><h2>Produtividade por modelo (14 dias)</h2>${table(d.roteador,[['Modelo','modelo'],['Fase','fase'],['Aprovadas',x=>`${x.ok}/${x.n}`],['Chance',x=>`${Math.round(x.p*100)}%`],['Aprov./hora','aprov_por_hora'],['Roteador',x=>x.bloqueado?'<span class="tag bad">sem tarefas desse tipo</span>':'<span class="tag ok">em uso</span>']])}</section>
  <section class="block"><h2>Integração contínua (Deck)</h2>${d.ci?`<p>${d.ci.rc===0?'<span class="tag ok">tudo passou</span>':`<span class="tag bad">${d.ci.falhas.length} falha(s)</span>`} ${esc(String(d.ci.commit).slice(0,7))} · ${esc(d.ci.resumo)} · ${quando(d.ci.ts)}</p>${d.ci.falhas.length?`<ul>${d.ci.falhas.map(f=>`<li>${esc(f)}</li>`).join('')}</ul>`:''}`:'<p class="empty">Ainda sem rodada.</p>'}</section>
  <section class="block"><h2>Provas de autonomia</h2>${table(val,[['Período','periodo'],['Veredito',x=>x.veredito==='APROVADO'?'<span class="tag ok">APROVADO</span>':esc(x.veredito)],['Inferências',x=>esc(x.numeros?.inferencias)],['Aprovadas',x=>esc(x.numeros?.aprovadas)],['Publicações',x=>esc(x.numeros?.publicacoes)],['Faltou',x=>esc((x.faltou||[]).join(', '))]])}</section>
  <section class="block"><h2>Erros recentes</h2>${table(d.erros,[['Etapa','etapa'],['Quando',x=>quando(x.ts)],['Erro','erro']])}</section>`;
}

async function remaster(){
  let d=await fabricaDados();
  if(!d.disponivel)return `<h1>Commander Remaster</h1><p class="notice">${esc(d.motivo)}</p>`;
  let ports=d.ports||[];
  let cards=ports.map(p=>`<section class="block"><h2>${esc(p.jogo)} <small>${esc(p.plataforma)} · ${esc(p.estado)}</small></h2>
    <p>${p.fps!=null?`Referência medida: <b>${p.fps.toFixed(1)} FPS</b> · 1% low ${(p.low1||0).toFixed(1)} · p99 ${(p.p99_ms||0).toFixed(1)} ms`:'Aguardando benchmark de referência.'}</p>
    ${p.diagnostico?.length?`<p><small>Diagnóstico: ${p.diagnostico.map(esc).join(' · ')}</small></p>`:''}
    ${table(p.variantes,[['Variante','id'],['Estado','status'],['Resultado medido','motivo']])}
    <p><small>${p.aprovada?`Otimização aprovada: <b>${esc(p.aprovada)}</b>${p.instalada?' — perfil instalado (build original intacto)':''}`:'Nenhuma otimização aprovada ainda.'}</small></p></section>`).join('');
  return `<h1>Commander Remaster</h1><p class="sub">Build funcional do Codex → benchmark (MangoHud + sensores) → diagnóstico → variantes reversíveis → comparação equivalente → aprovação → perfil separado. O original nunca é alterado; só ganho medido é aprovado.</p>
  ${cards||'<p class="empty">Nenhum build entregue pelo Codex ainda. Quando ele publicar no handoff, o benchmark começa sozinho (sem jogo aberto no Deck).</p>'}`;
}

// ---------- gerenciador de arquivos: dois painéis ----------
async function carregarPainel(lado){
  let p=fab.painel[lado];if(!p.fonte)return;
  try{p.dados=await api(`/arquivos?fonte=${encodeURIComponent(p.fonte)}&caminho=${encodeURIComponent(p.caminho)}`)}catch(e){p.dados={erro:e.message}}
}
function htmlPainel(lado,fontes){
  let p=fab.painel[lado],d=p.dados;
  let opts=fontes.filter(f=>lado==='origem'||f.dispositivo!=='PC').map(f=>`<option value="${esc(f.id)}" ${f.id===p.fonte?'selected':''}>${esc(f.dispositivo)} — ${esc(f.nome)}</option>`).join('');
  let corpo=!p.fonte?'<p class="empty">Escolha um equipamento/fonte.</p>':d?.erro?`<p class="notice bad">${esc(d.erro)}</p>`:!d?'<p class="empty">Carregando…</p>':
    `<p><small>${esc(p.fonte)}:/${esc(d.caminho)} · livre: ${gb(d.livre_bytes)}</small></p>
     ${d.caminho?`<div class="file" data-sobe="${lado}"><b>⬑ ..</b></div>`:''}
     <div class="files">${d.itens.map(x=>`<div class="file ${lado==='origem'&&p.sel.has(x.caminho)?'selected':''}" data-lado="${lado}" data-c="${esc(x.caminho)}" data-pasta="${x.pasta?1:0}"><b>${x.pasta?'📁':'▣'} ${esc(x.nome)}</b><small>${x.pasta?'pasta':gb(x.bytes)}</small></div>`).join('')||'<p class="empty">Pasta vazia.</p>'}</div>`;
  return `<section class="block"><h2>${lado==='origem'?'ORIGEM':'DESTINO'}</h2><select data-fonte="${lado}"><option value="">—</option>${opts}</select>${corpo}</section>`;
}
async function transferir(){
  let fs=await api('/fontes');
  for(let l of ['origem','destino'])if(fab.painel[l].fonte&&!fab.painel[l].dados)await carregarPainel(l);
  let t={transferencias:[]};let terr='';try{t=await api('/transferencias')}catch(e){terr=e.message}
  let o=fab.painel.origem;
  let linhas=t.transferencias.map(x=>({...x,pct:x.bytes?Math.round(100*x.feito/x.bytes):0}));
  let jogos='';try{jogos=await transferir_jogos()}catch(e){jogos=`<p class="notice">${esc(e.message)}</p>`}
  return `<h1>Commander Transfer</h1><p class="sub">Arquivos vão direto entre os equipamentos (o navegador só comanda). Origem preservada, SHA-256 dos dois lados, retomada após queda.</p>
  ${fs.pc_erro?`<p class="notice">PC: ${esc(fs.pc_erro)}</p>`:''}
  <div class="split">${htmlPainel('origem',fs.fontes)}${htmlPainel('destino',fs.fontes)}</div>
  <div class="row-actions"><button id="tx-copiar">Transferir seleção (${o.sel.size}) →</button><button class="ghost" id="tx-importar">Transferir e importar no Commander</button><button class="ghost" id="tx-limpar">Limpar seleção</button></div>
  <section class="block"><h2>Transferências</h2>${terr?`<p class="notice">${esc(terr)}</p>`:''}
  ${table(linhas,[['Destino','destino'],['Arquivos',x=>x.arquivos.length],['Tamanho',x=>gb(x.bytes)],['Progresso',x=>`<div class="bar"><i style="width:${x.pct}%"></i></div>${x.pct}%`],['Velocidade',x=>x.velocidade_bps?`${gb(x.velocidade_bps)}/s`:'—'],['Estado',x=>esc(x.estado)+(x.erro?`<br><small class="bad">${esc(x.erro)}</small>`:'')],
    ['',x=>['fila','transferindo'].includes(x.estado)?`<button class="ghost" data-tx="pausar" data-id="${x.id}">Pausar</button><button class="ghost" data-tx="cancelar" data-id="${x.id}">Cancelar</button><button class="ghost" data-tx="prioridade" data-id="${x.id}" data-val="${(x.prioridade||0)+10}">↑</button>`:['pausada','erro'].includes(x.estado)?`<button data-tx="retomar" data-id="${x.id}">Retomar</button>`:'']])}</section>
  <section class="block"><h2>Jogos da biblioteca (Deck ↔ PC, com emulador e saves)</h2>${jogos}</section>`;
}
async function enviarSelecao(apos){
  let o=fab.painel.origem,d=fab.painel.destino;
  if(!o.sel.size)return toast('Selecione arquivos ou pastas na origem');
  if(!d.fonte)return toast('Escolha a pasta de destino');
  let itens=[...o.sel].map(caminho=>({fonte:o.fonte,caminho}));
  if(!confirm(`Transferir ${itens.length} item(ns) para ${d.fonte}:/${d.caminho}?${apos?'\nDepois: importar no Commander (PS3/PS4 → processador).':''}`))return;
  let r=await api('/transferencias',{method:'POST',body:{itens,destino:{fonte:d.fonte,caminho:d.caminho},apos}});
  toast(`Na fila: ${r.arquivos.length} arquivo(s), ${gb(r.bytes)}`);o.sel.clear();render();
}
function wireFabrica(){
  document.querySelectorAll('[data-f]').forEach(b=>b.onclick=async()=>{if(b.dataset.confirma&&!confirm(b.dataset.confirma))return;try{await pedir(b.dataset.f,{slot:b.dataset.slot||null})}catch(e){toast(e.message)}});
  document.querySelectorAll('[data-prio]').forEach(b=>b.onclick=async()=>{try{await pedir('prioridade',{tarefa:b.dataset.prio,valor:+b.dataset.val})}catch(e){toast(e.message)}});
  document.querySelectorAll('[data-fonte]').forEach(s=>s.onchange=async()=>{let p=fab.painel[s.dataset.fonte];p.fonte=s.value;p.caminho='';p.dados=null;if(p.sel)p.sel.clear();await carregarPainel(s.dataset.fonte);render()});
  document.querySelectorAll('[data-sobe]').forEach(e=>e.onclick=async()=>{let p=fab.painel[e.dataset.sobe];p.caminho=p.caminho.split('/').slice(0,-1).join('/');p.dados=null;await carregarPainel(e.dataset.sobe);render()});
  document.querySelectorAll('[data-lado]').forEach(e=>{let lado=e.dataset.lado,p=fab.painel[lado];
    e.ondblclick=async()=>{if(e.dataset.pasta==='1'){p.caminho=e.dataset.c;p.dados=null;if(p.sel)p.sel.clear();await carregarPainel(lado);render()}};
    e.onclick=async()=>{if(lado==='destino'){if(e.dataset.pasta==='1'){p.caminho=e.dataset.c;p.dados=null;await carregarPainel(lado);render()}return}
      p.sel.has(e.dataset.c)?p.sel.delete(e.dataset.c):p.sel.add(e.dataset.c);e.classList.toggle('selected');let b=document.querySelector('#tx-copiar');if(b)b.textContent=`Transferir seleção (${p.sel.size}) →`}});
  let c=document.querySelector('#tx-copiar');if(c)c.onclick=()=>enviarSelecao(null).catch(e=>toast(e.message));
  let i=document.querySelector('#tx-importar');if(i)i.onclick=()=>enviarSelecao('importar').catch(e=>toast(e.message));
  let l=document.querySelector('#tx-limpar');if(l)l.onclick=()=>{fab.painel.origem.sel.clear();render()};
  document.querySelectorAll('[data-tx]').forEach(b=>b.onclick=async()=>{try{await api(`/transferencias/${b.dataset.id}/${b.dataset.tx}`,{method:'POST',body:{valor:b.dataset.val?+b.dataset.val:null}});render()}catch(e){toast(e.message)}});
  clearTimeout(fab.timer);
  if(['transferir','ia','remaster'].includes(state.tab))fab.timer=setTimeout(()=>{if(!document.querySelector('.file.selected')||state.tab!=='transferir')render()},state.tab==='transferir'?10000:30000);
}
