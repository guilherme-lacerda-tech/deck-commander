// COMMANDER — BIBLIOTECAS E FONTES (12/12). Cadastro pelo dono, sem lista fixa: /v1/web/bibliotecas|plataformas|telegram|pesquisa|rankings.
// Carregado antes de app.js; usa api, esc, toast, render, table, state. A mesma tela vale para Web, app Android (WebView) e Deck.
const bib={rascunho:null,conversas:null,filtro:'',amostra:'',editando:null,prev:null,teste:null,tg:null,pesq:null,rank:null,plat:false,hist:null};
const CAPS=['pesquisa','metadados','capas','rankings','disponibilidade','idiomas','transferencia','instalacao'];
const v=id=>document.getElementById(id)?.value??'';
const opt=(l,sel)=>l.map(([k,t])=>`<option value="${esc(k)}"${k===sel?' selected':''}>${esc(t)}</option>`).join('');

async function bibliotecasTela(){
  let [d,p,tg]=await Promise.all([api('/bibliotecas'),api('/plataformas'),api('/telegram/estado').catch(e=>({ok:false,erro:e.message}))]);
  bib.dados=d;bib.plats=p.plataformas;bib.tg=tg;
  let platOpt=[['','(várias / definida pela fonte)'],...p.plataformas.map(x=>[x.id,`${x.nome}${x.execucao==='catalogo'?' · só catálogo':''}`])];
  let e=bib.rascunho||(bib.editando!==null?d.bibliotecas.find(b=>b.id===bib.editando)||{}:null);
  let tipo=e?.tipo||v('b-tipo')||'telegram';
  let form=e?`<section class="block"><h2>${e.id?'Editar':'Adicionar'} biblioteca</h2><div class="grid2">
    <label>Nome<input id="b-nome" value="${esc(e.nome||'')}" placeholder="Ex.: PS2 Brasil"></label>
    <label>Ícone (emoji)<input id="b-icone" value="${esc(e.icone||'')}" maxlength="4"></label>
    <label>Tipo<select id="b-tipo">${opt(Object.entries(d.tipos).map(([k,t])=>[k,t.nome]),tipo)}</select></label>
    <label>Plataforma<select id="b-plataforma">${opt(platOpt,e.plataforma||'')}</select></label>
    ${tipo==='telegram'?`<label>Conversa (@username, link t.me ou id)<input id="b-conversa" value="${esc(e.conversa||'')}"></label>
    <label>Link<input id="b-link" value="${esc(e.link||'')}"></label>
    <label>Comando de pesquisa ({q} = nome)<input id="b-cmd" value="${esc(e.comando_pesquisa||'{q}')}"></label>
    <label>Comando Cover (vazio = botão Cover da resposta)<input id="b-cover" value="${esc(e.comando_cover||'')}"></label>
    <label><input type="checkbox" id="b-rank"${e.rankings?' checked':''}> Envia rankings (top 15)</label>`:''}
    ${['pasta','pc','equipamento','catalogo_json'].includes(tipo)?`<label>Caminho${tipo==='pc'?' (nome da fonte do PC)':tipo==='catalogo_json'?' do arquivo':''}<input id="b-caminho" value="${esc(e.caminho||'')}"></label>`:''}
    ${tipo==='equipamento'?`<label>Equipamento (id)<input id="b-disp" value="${esc(e.dispositivo||'')}" placeholder="worker-aux, debian, rg505…"></label>`:''}
    ${tipo==='catalogo_json'?`<label>Ou URL (JSON/CSV/XML)<input id="b-url" value="${esc(e.url||'')}"></label>`:''}
    ${tipo==='loja'?`<label>Loja<select id="b-loja">${opt(d.lojas.map(x=>[x,x]),e.loja)}</select></label>`:''}
    <label>Idiomas (vírgula)<input id="b-idiomas" value="${esc((e.idiomas||[]).join(', '))}"></label>
    <label>Prioridade<input id="b-prio" type="number" value="${esc(e.prioridade||0)}"></label></div>
    <p><small>O que este tipo faz: ${CAPS.map(c=>`${d.tipos[tipo][c]?'✓':'✗'} ${c}`).join(' · ')}</small></p>
    ${tipo==='telegram'?`<details${bib.prev?' open':''}><summary>Formato das respostas (interpretação)</summary>
      <textarea id="b-formato" rows="12" style="width:100%;font-family:monospace">${esc(JSON.stringify(e.formato||d.formato_padrao,null,1))}</textarea>
      <p>Cole respostas reais da conversa (separe mensagens com uma linha <code>---</code>) e veja a prévia antes de salvar:</p>
      <textarea id="b-amostra" rows="6" style="width:100%" placeholder="🎮 God of War&#10;Tamanho: 4 GB&#10;---&#10;🎮 God of War II">${esc(bib.amostra||'')}</textarea>
      <div class="row-actions"><button data-b="previa">Ver prévia</button></div>
      ${bib.prev?`<pre class="prev">${esc(JSON.stringify(bib.prev,null,1))}</pre>`:''}</details>`:''}
    ${bib.obs?.length?`<ul>${bib.obs.map(o=>`<li><small>${esc(o)}</small></li>`).join('')}</ul>`:''}
    <div class="row-actions"><button data-b="salvar">${bib.rascunho?'Aprovar e salvar':'Salvar'}</button><button class="ghost" data-b="cancelar">Cancelar</button></div></section>`:'';
  let escolha=bib.conversas?`<section class="block"><h2>Escolha a conversa</h2><p class="sub">Só bots e canais aparecem (pessoas e grupos não). Nenhuma mensagem é lida até você escolher.</p>
    <input id="c-filtro" placeholder="Filtrar pelo nome" value="${esc(bib.filtro)}" style="width:100%">
    <div class="lista-conv">${bib.conversas.filter(c=>!bib.filtro||(c.titulo+' '+c.username).toLowerCase().includes(bib.filtro.toLowerCase())).slice(0,80).map(c=>`<button class="item" data-b="escolher" data-id="${esc(c.username||c.id)}"><b>${esc(c.titulo)}</b><small> ${c.username?'@'+esc(c.username):''} · ${c.tipo}${d.bibliotecas.some(b=>b.conversa&&(b.conversa===c.username||b.conversa===c.id))?' · já cadastrada':''}</small></button>`).join('')||'<p class="empty">Nenhum bot ou canal.</p>'}</div>
    <div class="row-actions"><button class="ghost" data-b="fechar_lista">Fechar</button></div></section>`:'';
  let linhas=d.bibliotecas.map(b=>`<tr><td>${esc(b.icone||'')} <b>${esc(b.nome)}</b><br><small>${esc(d.tipos[b.tipo]?.nome||b.tipo)}${b.conversa?' · @'+esc(b.conversa):''}</small></td>
    <td>${esc(b.plataforma||'várias')}</td><td>${b.ativa===false?'<span class="tag">desativada</span>':`<span class="tag ${String(b.estado).startsWith('erro')?'bad':'ok'}">${esc(b.estado||'não testada')}</span>`}</td><td>${esc(b.prioridade||0)}</td>
    <td class="row-actions"><button class="ghost" data-b="editar" data-id="${b.id}">Editar</button><button class="ghost" data-b="testar_conexao" data-id="${b.id}">Testar conexão</button>
    <button class="ghost" data-b="testar_pesquisa" data-id="${b.id}">Testar pesquisa</button>${b.tipo==='telegram'?`<button class="ghost" data-b="testar_cover" data-id="${b.id}">Testar metadados</button>`:''}
    <button class="ghost" data-b="${b.ativa===false?'ativar':'desativar'}" data-id="${b.id}">${b.ativa===false?'Ativar':'Desativar'}</button>
    <button class="ghost" data-b="hist" data-id="${b.id}">Histórico</button><button class="ghost" data-b="remover" data-id="${b.id}">Remover</button></td></tr>`).join('');
  let tgBox=`<section class="block"><h2>Conta do Telegram (API oficial MTProto)</h2>
    ${!tg.ok?`<p class="notice bad">${esc(tg.erro||'indisponível')}</p>`:tg.autenticada?`<p><span class="tag ok">autenticada</span> Só as conversas cadastradas acima são usadas. Nada é listado, lido ou enviado fora delas.</p><div class="row-actions"><button class="ghost" data-tg="revogar">Revogar sessão</button></div>`
     .replace('<div class="row-actions"><button class="ghost" data-tg="revogar">','<div class="row-actions"><button data-b="listar_conversas">Escolher conversa e cadastrar</button><button class="ghost" data-tg="revogar">')
     :`<p>Você faz a autenticação aqui, no seu aparelho. Os dados ficam no Deck (pasta secrets, 0600) e nunca passam pelo Claude.</p>
      ${!tg.configurada?`<div class="grid2"><label>API ID<input id="tg-id" inputmode="numeric"></label><label>API Hash<input id="tg-hash" autocomplete="off"></label></div><p><small>Crie em my.telegram.org → API development tools.</small></p><div class="row-actions"><button data-tg="configurar">Salvar API</button></div>`
      :tg.aguardando_codigo||bib.tgPasso==='codigo'?`<label>Código recebido no Telegram<input id="tg-codigo" inputmode="numeric" autocomplete="one-time-code"></label><div class="row-actions"><button data-tg="confirmar">Confirmar</button><button class="ghost" data-tg="reenviar">Pedir outro código</button></div>`
      :bib.tgPasso==='senha'?`<label>Senha da verificação em duas etapas<input id="tg-senha" type="password" autocomplete="current-password"></label><div class="row-actions"><button data-tg="senha">Entrar</button></div>`
      :`<label>Telefone da conta (com +55)<input id="tg-tel" inputmode="tel" autocomplete="tel"></label><div class="row-actions"><button data-tg="enviar_codigo">Enviar código</button><button class="ghost" data-tg="trocar_api">Trocar API</button></div>`}`}</section>`;
  let teste=bib.teste?`<section class="block"><h2>Resultado do teste</h2>${bib.teste.erro?`<p class="notice bad">${esc(bib.teste.erro)}</p>`:''}
    ${bib.teste.jogos?table(bib.teste.jogos,[['Jogo','titulo'],['Plataforma','plataforma'],['Ofertas',x=>x.ofertas.length],['Detalhes',x=>esc(['tamanho','regiao','versao','idioma'].map(k=>x.ofertas[0][k]).filter(Boolean).join(' · '))]]):''}
    ${bib.teste.sinopse||bib.teste.texto_bruto?`<p><b>Cover:</b> ${esc(bib.teste.sinopse||bib.teste.texto_bruto).slice(0,600)}</p>`:''}${bib.teste.texto?`<p>${esc(bib.teste.texto)}${bib.teste.nome?': '+esc(bib.teste.nome):''}</p>`:''}</section>`:'';
  let hist=bib.hist?`<section class="block"><h2>Histórico</h2>${table(bib.hist,[['Quando',x=>quando(x.ts)],['Evento','evento'],['Termo',x=>esc(x.termo||'')],['Resultado',x=>x.ok===false?`<span class="tag bad">${esc(x.erro||'falhou')}</span>`:x.n!=null?esc(x.n)+' itens':'ok']])}</section>`:'';
  let pesq=`<section class="block"><h2>Pesquisa unificada</h2><div class="row-actions"><input id="pq" placeholder="Nome do jogo" value="${esc(bib.pq||'')}"><select id="pq-plat">${opt([['','Todas as plataformas'],...p.plataformas.map(x=>[x.id,x.nome])],bib.pqPlat||'')}</select><button data-b="pesquisar">Pesquisar em todas</button></div>
    ${bib.pesq?`<p><small>${Object.values(bib.pesq.fontes).map(f=>`${esc(f.nome)}: ${f.ok?f.n+(f.cache?' (cache)':''):'⚠ '+esc(f.erro||'')}`).join(' · ')||'nenhuma biblioteca ativa'}</small></p>
    ${table(bib.pesq.jogos,[['Jogo','titulo'],['Plataforma','plataforma'],['Onde',x=>x.ofertas.map(o=>esc((o.icone||'')+' '+o.biblioteca_nome)).join(', ')]])}`:''}</section>`;
  let plat=`<section class="block"><h2>Plataformas</h2><p class="sub">${p.plataformas.length} cadastradas. Estar no catálogo não quer dizer que roda: a coluna Execução diz o que existe de verdade.</p>
    <div class="row-actions"><button data-p="nova">ADICIONAR PLATAFORMA</button><button class="ghost" data-p="ver">${bib.plat?'Esconder':'Ver todas'}</button></div>
    ${bib.platForm?`<div class="grid2">${[['id','Id (ex.: pico8)'],['nome','Nome'],['curto','Nome abreviado'],['icone','Ícone'],['categoria','Categoria'],['fabricante','Fabricante'],['extensoes','Extensões (vírgula)'],['formatos','Formatos'],['emuladores','Emuladores'],['runtimes','Runtimes'],['dispositivos','Dispositivos'],['instalacao','Métodos de instalação'],['fontes','Fontes'],['traducao','Métodos de tradução']].map(([k,t])=>`<label>${t}<input id="p-${k}" value="${esc(Array.isArray(bib.platForm[k])?bib.platForm[k].join(', '):bib.platForm[k]||'')}"></label>`).join('')}
      <label>Execução<select id="p-execucao">${opt([['catalogo','Só catálogo'],['emulacao','Emulação'],['nativo','Nativo'],['streaming','Streaming'],['port','Port']],bib.platForm.execucao||'catalogo')}</select></label></div>
      <div class="row-actions"><button data-p="salvar">Salvar plataforma</button><button class="ghost" data-p="cancelar">Cancelar</button></div>`:''}
    ${bib.plat?table(p.plataformas,[['Plataforma',x=>`${esc(x.icone||'')} ${esc(x.nome)}${x.personalizada?' <span class="tag">sua</span>':''}`],['Fabricante','fabricante'],['Execução','execucao'],['Aparelhos',x=>esc((x.dispositivos||[]).join(', '))],['',x=>`<button class="ghost" data-p="editar" data-id="${esc(x.id)}">Editar</button><button class="ghost" data-p="remover" data-id="${esc(x.id)}">Remover</button>`]]):''}</section>`;
  return `<h1>COMMANDER — BIBLIOTECAS E FONTES</h1><p class="sub">Cadastre quantas fontes quiser. Pesquisa, metadados e rankings usam só as ativas, cada uma na sua fila.</p>
   <div class="row-actions"><button data-b="nova">Adicionar biblioteca</button><button class="ghost" data-b="exportar">Exportar configuração</button><label class="btn ghost">Importar<input type="file" id="b-importar" accept=".json" hidden></label><button class="ghost" data-b="coletar_rankings">Coletar rankings agora</button></div>
   ${tg.autenticada?'':tgBox}${escolha}${form}${tg.autenticada?tgBox:''}${teste}${hist}<section class="block">${d.bibliotecas.length?`<table><thead><tr><th>Biblioteca</th><th>Plataforma</th><th>Estado</th><th>Prioridade</th><th></th></tr></thead><tbody>${linhas}</tbody></table>`:'<p class="empty">Nenhuma biblioteca cadastrada. Use Adicionar biblioteca.</p>'}</section>
   ${pesq}${plat}`;
}

async function bibAcao(a,id,el){
  const post=(body)=>api('/bibliotecas',{method:'POST',body});
  if(a==='listar_conversas'){toast('Buscando bots e canais…');let r=await api('/telegram/conversas',{method:'POST',body:{}});if(!r.ok)return toast(r.erro);bib.conversas=r.conversas;bib.filtro='';return render()}
  if(a==='fechar_lista'){bib.conversas=null;return render()}
  if(a==='escolher'){toast('Lendo as últimas mensagens dessa conversa e preenchendo…');let r=await api('/telegram/sugerir',{method:'POST',body:{conversa:id}});if(!r.ok)return toast(r.erro);
    bib.rascunho=r.dados;bib.editando='';bib.prev=r.previa;bib.amostra=r.amostra;bib.obs=r.observacoes;bib.conversas=null;render();setTimeout(()=>document.getElementById('b-nome')?.scrollIntoView({block:'center'}),50);return}
  if(a==='nova'){bib.rascunho=null;bib.obs=null;bib.amostra='';bib.editando='';bib.prev=null;bib.dados.bibliotecas.push({id:'',tipo:'telegram'});return render()}
  if(a==='editar'){bib.editando=id;bib.prev=null;return render()}
  if(a==='cancelar'){bib.rascunho=null;bib.obs=null;bib.amostra='';bib.editando=null;bib.dados.bibliotecas=bib.dados.bibliotecas.filter(b=>b.id);return render()}
  if(a==='previa'){let f;try{f=JSON.parse(v('b-formato')||'{}')}catch(e){return toast('Formato não é JSON válido')}
    let r=await post({acao:'previa',formato:f,texto:v('b-amostra'),plataforma:v('b-plataforma'),cover:true});bib.prev={jogos:r.jogos,cover:r.cover,ranking:r.ranking};return render()}
  if(a==='salvar'){let dados={nome:v('b-nome'),icone:v('b-icone'),tipo:v('b-tipo'),plataforma:v('b-plataforma'),idiomas:v('b-idiomas'),prioridade:+v('b-prio')||0};
    for(let [k,i] of [['conversa','b-conversa'],['link','b-link'],['comando_pesquisa','b-cmd'],['comando_cover','b-cover'],['caminho','b-caminho'],['dispositivo','b-disp'],['url','b-url'],['loja','b-loja']])if(document.getElementById(i))dados[k]=v(i);
    if(document.getElementById('b-rank'))dados.rankings=document.getElementById('b-rank').checked;
    if(document.getElementById('b-formato')){try{dados.formato=JSON.parse(v('b-formato'))}catch(e){return toast('Formato não é JSON válido')}}
    await post({acao:'salvar',id:bib.editando||null,dados});bib.editando=null;bib.rascunho=null;bib.obs=null;bib.amostra='';toast('Biblioteca salva. Agora toque em Testar pesquisa.');return render()}
  if(a==='exportar'){let r=await post({acao:'exportar'});let u=URL.createObjectURL(new Blob([JSON.stringify(r.config,null,1)],{type:'application/json'}));let l=document.createElement('a');l.href=u;l.download='commander-bibliotecas.json';l.click();return}
  if(a==='hist'){bib.hist=(await api('/bibliotecas?id='+encodeURIComponent(id))).historico;return render()}
  if(a==='pesquisar'){bib.pq=v('pq');bib.pqPlat=v('pq-plat');toast('Pesquisando em todas as bibliotecas…');bib.pesq=await api('/pesquisa?q='+encodeURIComponent(bib.pq)+(bib.pqPlat?'&plataformas='+bib.pqPlat:''));return render()}
  if(a==='remover'&&!confirm('Remover esta biblioteca? (os jogos e arquivos não são apagados)'))return;
  if(a==='testar_pesquisa'){let termo=prompt('Pesquisa de teste','god');if(!termo)return;toast('Testando…');bib.teste=await post({acao:a,id,termo});return render()}
  if(a==='testar_cover'){toast('Pesquisando e abrindo o Cover do primeiro resultado…');let p=await post({acao:'testar_pesquisa',id,termo:prompt('Jogo para testar o Cover','god')||'god'});
    let it=(p.itens||[]).find(x=>x.botao_cover!=null||x.cmd_cover);bib.teste=it?await post({acao:a,id,item:it}):{erro:p.erro||'nenhum resultado com Cover'};return render()}
  toast('…');let r=await post({acao:a,id});bib.teste=a.startsWith('testar')?r:null;if(a==='coletar_rankings')toast(`${r.novas} lista(s) nova(s)`);render()
}
async function tgAcao(a){
  const tg=(op,body)=>api('/telegram/'+op,{method:'POST',body});let r;
  if(a==='configurar')r=await tg('configurar',{api_id:v('tg-id').trim(),api_hash:v('tg-hash').trim()});
  else if(a==='trocar_api'){bib.tg.configurada=false;return render()}
  else if(a==='enviar_codigo'||a==='reenviar'){if(a==='reenviar'){bib.tgPasso=null;bib.tg.aguardando_codigo=false;return render()}r=await tg('enviar_codigo',{telefone:v('tg-tel')});if(r.ok)bib.tgPasso='codigo'}
  else if(a==='confirmar'){r=await tg('confirmar',{codigo:v('tg-codigo')});if(r.precisa_senha)bib.tgPasso='senha'}
  else if(a==='senha')r=await tg('senha',{senha:v('tg-senha')});
  else if(a==='revogar'){if(!confirm('Revogar a sessão do Commander no Telegram?'))return;r=await tg('revogar',{})}
  if(r&&!r.ok)return toast(r.erro||'falhou');if(r?.autenticada)bib.tgPasso=null;toast(r?.texto||'ok');render()
}
async function platAcao(a,id){
  if(a==='ver'){bib.plat=!bib.plat;return render()}
  if(a==='nova'){bib.platForm={};return render()}
  if(a==='editar'){bib.platForm=bib.plats.find(p=>p.id===id)||{};bib.plat=true;return render()}
  if(a==='cancelar'){bib.platForm=null;return render()}
  if(a==='salvar'){let dados={};document.querySelectorAll('[id^="p-"]').forEach(i=>dados[i.id.slice(2)]=i.value);let pid=dados.id;delete dados.id;
    await api('/plataformas',{method:'POST',body:{acao:'salvar',id:pid,dados}});bib.platForm=null;toast('Plataforma salva');return render()}
  if(a==='remover'){if(!confirm('Remover esta plataforma do catálogo? (dá para restaurar)'))return;await api('/plataformas',{method:'POST',body:{acao:'remover',id}});render()}
}
document.addEventListener('click',async e=>{let b=e.target.closest('[data-b],[data-tg],[data-p]');if(!b||state.tab!=='bibliotecas')return;
  try{if(b.dataset.b)await bibAcao(b.dataset.b,b.dataset.id,b);else if(b.dataset.tg)await tgAcao(b.dataset.tg);else await platAcao(b.dataset.p,b.dataset.id)}catch(x){toast(x.message)}});
document.addEventListener('input',e=>{if(state.tab==='bibliotecas'&&e.target.id==='c-filtro'){bib.filtro=e.target.value;let q=bib.filtro.toLowerCase();document.querySelectorAll('.lista-conv .item').forEach(b=>b.hidden=q&&!b.textContent.toLowerCase().includes(q))}});
document.addEventListener('change',async e=>{if(state.tab!=='bibliotecas')return;
  if(e.target.id==='b-tipo'&&bib.editando!==null){let b=bib.dados.bibliotecas.find(x=>x.id===bib.editando);if(b)b.tipo=e.target.value;render()}
  if(e.target.id==='b-importar'&&e.target.files[0]){try{let cfg=JSON.parse(await e.target.files[0].text());let r=await api('/bibliotecas',{method:'POST',body:{acao:'importar',config:cfg}});toast(`Importadas: ${r.bibliotecas} biblioteca(s), ${r.plataformas} plataforma(s)`);render()}catch(x){toast(x.message)}}});
