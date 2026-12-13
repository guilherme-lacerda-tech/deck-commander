// COMMANDER — BIBLIOTECAS E FONTES (12/12). Cadastro pelo dono, sem lista fixa: /v1/web/bibliotecas|plataformas|telegram|pesquisa|rankings.
// Carregado antes de app.js; usa api, esc, toast, render, table, state. A mesma tela vale para Web, app Android (WebView) e Deck.
// Celular primeiro: cartões (nada de tabela larga = sem rolagem lateral); estado do Telegram guardado (não reconsulta a cada toque).
const bib={rascunho:null,desc:null,conversas:null,filtro:'',amostra:'',obs:null,editando:null,prev:null,teste:null,tg:null,tgPasso:null,pesq:null,plat:false,platForm:null,hist:null,ocupado:'',entregas:null,entregaForm:null};
const CAPS=['pesquisa','metadados','capas','rankings','disponibilidade','idiomas','transferencia','instalacao'];
const v=id=>document.getElementById(id)?.value??'';
const opt=(l,sel)=>l.map(([k,t])=>`<option value="${esc(k)}"${k===sel?' selected':''}>${esc(t)}</option>`).join('');
async function ocupado(txt,fn){bib.ocupado=txt;render();try{return await fn()}finally{bib.ocupado='';}}

async function bibliotecasTela(){
  let reqs=[api('/bibliotecas'),bib.plats?Promise.resolve({plataformas:bib.plats}):api('/plataformas'),
    bib.tg?Promise.resolve(bib.tg):api('/telegram/estado').catch(e=>({ok:false,erro:e.message}))];
  let [d,p,tg]=await Promise.all(reqs);
  bib.dados=d;bib.plats=p.plataformas;bib.tg=tg;
  let platOpt=[['','(escolha a plataforma)'],...p.plataformas.map(x=>[x.id,`${x.nome}${x.execucao==='catalogo'?' · só catálogo':''}`])];
  let e=bib.rascunho||(bib.editando!==null?d.bibliotecas.find(b=>b.id===bib.editando)||{}:null);
  let tipo=e?.tipo||v('b-tipo')||'telegram';
  let aviso=bib.ocupado?`<p class="notice">⏳ ${esc(bib.ocupado)}</p>`:'';

  // ---- Telegram: autenticação e busca automática
  let tgBox=`<section class="block"><h2>Telegram</h2>
    ${!tg.ok?`<p class="notice bad">${esc(tg.erro||'indisponível')}</p>`:tg.autenticada?`<p><span class="tag ok">conta autenticada</span></p>
      <p class="sub">O Commander procura sozinho os bots e canais com nome de console (pessoas e grupos nunca entram). Você só marca e aprova.</p>
      <div class="row-actions"><button data-b="descobrir">🔎 Procurar minhas bibliotecas</button><button class="ghost" data-b="listar_conversas">Escolher outra conversa</button><button class="ghost" data-tg="revogar">Revogar sessão</button></div>`
     :`<p class="sub">Autentique aqui; os dados ficam no Deck (secrets, 0600) e nunca passam pelo Claude.</p>
      ${!tg.configurada?`<div class="grid2"><label>API ID<input id="tg-id" inputmode="numeric"></label><label>API Hash<input id="tg-hash" autocomplete="off"></label></div><p><small>my.telegram.org → API development tools.</small></p><div class="row-actions"><button data-tg="configurar">Salvar API</button></div>`
      :tg.aguardando_codigo||bib.tgPasso==='codigo'?`<label>Código recebido no Telegram<input id="tg-codigo" inputmode="numeric" autocomplete="one-time-code"></label><div class="row-actions"><button data-tg="confirmar">Confirmar</button><button class="ghost" data-tg="reenviar">Pedir outro código</button></div>`
      :bib.tgPasso==='senha'?`<label>Senha da verificação em duas etapas<input id="tg-senha" type="password" autocomplete="current-password"></label><div class="row-actions"><button data-tg="senha">Entrar</button></div>`
      :`<label>Telefone da conta (com +55)<input id="tg-tel" inputmode="tel" autocomplete="tel"></label><div class="row-actions"><button data-tg="enviar_codigo">Enviar código</button><button class="ghost" data-tg="trocar_api">Trocar API</button></div>`}`}</section>`;
  let desc=bib.desc?`<section class="block"><h2>Encontradas (${bib.desc.candidatas.length})</h2><p class="sub">Confira a plataforma de cada uma, desmarque o que não quiser e aprove.</p>
    ${bib.desc.candidatas.map((c,i)=>`<div class="cartao-b"><label class="linha"><input type="checkbox" id="dc-${i}"${c.cadastrada?' disabled':' checked'}> <b>${esc(c.titulo)}</b></label>
      <small>${c.conversa.match(/^-?\d+$/)?'':'@'+esc(c.conversa)+' · '}${c.tipo}${c.rankings?' · envia top 15':''}${c.cadastrada?' · já cadastrada':''}</small>
      ${c.cadastrada?'':`<select id="dp-${i}">${opt(platOpt,c.plataforma)}</select>`}</div>`).join('')||'<p class="empty">Nenhum bot ou canal com nome de console.</p>'}
    <div class="row-actions"><button data-b="aprovar">Aprovar selecionadas</button><button class="ghost" data-b="fechar_desc">Fechar</button></div>
    ${bib.desc.outras.length?`<details><summary>Outros bots e canais (${bib.desc.outras.length})</summary>${bib.desc.outras.map(c=>`<button class="ghost item-b" data-b="escolher" data-id="${esc(c.conversa)}">${esc(c.titulo)} <small>${c.tipo}</small></button>`).join('')}</details>`:''}</section>`:'';
  let entregasBox=`<section class="block"><h2>Entregas Telegram verificadas</h2>
    <p class="sub">Apenas títulos com distribuição autorizada (catálogo incorporado e fontes autorizadas importadas).</p>
    <button data-e="ver">Atualizar entregas</button><button data-e="nova">Adicionar entrega</button>
    ${(bib.entregas||[]).map(x=>`<div class="cartao-b"><b>${esc(x.id)}</b> · ${esc(x.catalogo_id)}
      <button data-e="editar" data-id="${esc(x.id)}">Editar</button>
      <button data-e="remover" data-id="${esc(x.id)}">Remover</button></div>`).join('')}
    ${bib.entregaForm?`<div class="grid2">
      <label>ID<input id="e-id" value="${esc(bib.entregaForm.id||'')}"${bib.entregaForm.id?' readonly':''}></label>
      <label>Biblioteca<select id="e-biblioteca">${opt([['','Escolha'],...d.bibliotecas.filter(x=>x.tipo==='telegram'&&x.ativa!==false).map(x=>[x.id,x.nome])],bib.entregaForm.biblioteca||'')}</select></label>
      <label>Conversa numérica<input id="e-conversa" value="${esc(bib.entregaForm.conversa||'')}"></label>
      <label>Modo<select id="e-modo">${opt([['mensagem','Mensagem fixa'],['bot','Comando revisado']],bib.entregaForm.modo||'mensagem')}</select></label>
      ${[['mensagem','ID da mensagem'],['comando','Comando revisado'],['catalogo_id','ID no catálogo'],['torrent_sha256','SHA-256 do descritor'],['info_sha1','Infohash']].map(([k,t])=>`<label>${t}<input id="e-${k}" value="${esc(bib.entregaForm[k]??'')}"></label>`).join('')}
      </div><button data-e="salvar">Salvar entrega</button><button data-e="cancelar">Cancelar</button>`:''}
    <h3>Distribuidores (sem cadastrar cada jogo)</h3>
    <p class="sub">Um bot seu, cadastrado uma vez. Com o comando do catálogo, o Commander pede a lista de jogos ao próprio bot e importa sozinho (todo dia); sem ele, usa as edições autorizadas do Commander. Para baixar, manda o comando-modelo trocando {catalogo_id} pelo ID da edição e confere o SHA-256 antes de instalar.</p>
    ${(bib.distribuidores||[]).map(x=>`<div class="cartao-b"><b>${esc(x.id)}</b> · ${esc(x.comando_modelo)}${x.catalogo?` · catálogo ${esc(x.comando_catalogo)}: ${x.catalogo.total||0} jogos${x.catalogo.recusados?` (${x.catalogo.recusados} recusados)`:''}${x.catalogo.erro?` · aviso: ${esc(x.catalogo.erro)}`:''}
      <button data-e="importar_catalogo" data-id="${esc(x.id)}">Atualizar catálogo</button>`:''}
      <button data-e="remover_distribuidor" data-id="${esc(x.id)}">Remover</button></div>`).join('')}
    <div class="grid2">
      <label>ID do distribuidor<input id="d-id" placeholder="meubot"></label>
      <label>Biblioteca<select id="d-biblioteca">${opt([['','Escolha'],...d.bibliotecas.filter(x=>x.tipo==='telegram'&&x.ativa!==false).map(x=>[x.id,x.nome])],'')}</select></label>
      <label>ID numérico do bot<input id="d-conversa" inputmode="numeric"></label>
      <label>Comando-modelo<input id="d-comando_modelo" value="/get {catalogo_id}"></label>
      <label>Comando do catálogo (opcional)<input id="d-comando_catalogo" placeholder="/catalogo"></label>
    </div><button data-e="salvar_distribuidor">Salvar distribuidor</button></section>`;
  let escolha=bib.conversas?`<section class="block"><h2>Escolha a conversa (${bib.conversas.length})</h2>
    <input id="c-filtro" placeholder="Filtrar pelo nome" value="${esc(bib.filtro)}" style="width:100%"><div class="lista-conv" id="lista-conv">${listaConv()}</div>
    <div class="row-actions"><button class="ghost" data-b="fechar_lista">Fechar</button></div></section>`:'';

  // ---- formulário (adicionar/editar/revisar sugestão)
  let form=e?`<section class="block"><h2>${bib.rascunho?'Revise e aprove':e.id?'Editar biblioteca':'Adicionar biblioteca'}</h2><div class="grid2">
    <label>Nome<input id="b-nome" value="${esc(e.nome||'')}"></label>
    <label>Ícone<input id="b-icone" value="${esc(e.icone||'')}" maxlength="4"></label>
    <label>Tipo<select id="b-tipo">${opt(Object.entries(d.tipos).map(([k,t])=>[k,t.nome]),tipo)}</select></label>
    <label>Plataforma<select id="b-plataforma">${opt(platOpt,e.plataforma||'')}</select></label>
    ${tipo==='telegram'?`<label>Conversa (@username ou id)<input id="b-conversa" value="${esc(e.conversa||'')}"></label>
    <label>Comando de pesquisa ({q} = nome)<input id="b-cmd" value="${esc(e.comando_pesquisa||'{q}')}"></label>
    <label>Comando Cover (vazio = botão da resposta)<input id="b-cover" value="${esc(e.comando_cover||'')}"></label>
    <label class="linha"><input type="checkbox" id="b-rank"${e.rankings?' checked':''}> Envia rankings (top 15)</label>`:''}
    ${['pasta','pc','equipamento','catalogo_json'].includes(tipo)?`<label>Caminho<input id="b-caminho" value="${esc(e.caminho||'')}"></label>`:''}
    ${tipo==='equipamento'?`<label>Equipamento (id)<input id="b-disp" value="${esc(e.dispositivo||'')}"></label>`:''}
    ${tipo==='catalogo_json'?`<label>Ou URL<input id="b-url" value="${esc(e.url||'')}"></label>`:''}
    ${tipo==='loja'?`<label>Loja<select id="b-loja">${opt(d.lojas.map(x=>[x,x]),e.loja)}</select></label>`:''}
    <label>Idiomas<input id="b-idiomas" value="${esc((e.idiomas||[]).join(', '))}"></label>
    <label>Prioridade<input id="b-prio" type="number" value="${esc(e.prioridade||0)}"></label></div>
    <p><small>${CAPS.map(c=>`${d.tipos[tipo][c]?'✓':'✗'} ${c}`).join(' · ')}</small></p>
    ${tipo==='telegram'?`<details${bib.prev?' open':''}><summary>Formato das respostas (avançado)</summary>
      <textarea id="b-formato" rows="10" style="width:100%;font-family:monospace">${esc(JSON.stringify(e.formato||d.formato_padrao,null,1))}</textarea>
      <textarea id="b-amostra" rows="5" style="width:100%" placeholder="Cole respostas da conversa; separe mensagens com ---">${esc(bib.amostra||'')}</textarea>
      <div class="row-actions"><button class="ghost" data-b="previa">Ver prévia</button></div>
      ${bib.prev?`<pre class="prev">${esc(JSON.stringify(bib.prev,null,1))}</pre>`:''}</details>`:''}
    ${bib.obs?.length?`<ul>${bib.obs.map(o=>`<li><small>${esc(o)}</small></li>`).join('')}</ul>`:''}
    <div class="row-actions"><button data-b="salvar">${bib.rascunho?'Aprovar e salvar':'Salvar'}</button><button class="ghost" data-b="cancelar">Cancelar</button></div></section>`:'';

  // ---- bibliotecas cadastradas (cartões)
  let cards=d.bibliotecas.map(b=>`<div class="cartao-b"><div><b>${esc(b.icone||'')} ${esc(b.nome)}</b>
     ${b.ativa===false?'<span class="tag">desativada</span>':`<span class="tag ${String(b.estado).startsWith('erro')?'bad':'ok'}">${esc(b.estado||'não testada')}</span>`}</div>
     <small>${esc(d.tipos[b.tipo]?.nome||b.tipo)}${b.conversa?' · @'+esc(b.conversa):''} · ${esc((bib.plats.find(x=>x.id===b.plataforma)||{}).nome||'várias plataformas')}</small>
     <div class="row-actions"><button data-b="testar_pesquisa" data-id="${b.id}">Testar pesquisa</button>${b.tipo==='telegram'?`<button data-b="conversar" data-id="${b.id}">💬 Conversar</button><button class="ghost" data-b="testar_cover" data-id="${b.id}">Testar Cover</button>`:''}
     <button class="ghost" data-b="testar_conexao" data-id="${b.id}">Conexão</button><button class="ghost" data-b="editar" data-id="${b.id}">Editar</button>
     <button class="ghost" data-b="${b.ativa===false?'ativar':'desativar'}" data-id="${b.id}">${b.ativa===false?'Ativar':'Desativar'}</button>
     <button class="ghost" data-b="hist" data-id="${b.id}">Histórico</button><button class="ghost" data-b="remover" data-id="${b.id}">Remover</button></div></div>`).join('');
  let teste=bib.teste?`<section class="block"><h2>Resultado do teste</h2>${bib.teste.erro?`<p class="notice bad">${esc(bib.teste.erro)}</p>`:''}
    ${(bib.teste.jogos||[]).map(j=>`<div class="cartao-b"><b>${esc(j.titulo)}</b><small>${esc(j.plataforma||'')} · ${j.ofertas.length} oferta(s) ${esc(['tamanho','regiao','versao','idioma'].map(k=>j.ofertas[0][k]).filter(Boolean).join(' · '))}</small></div>`).join('')}
    ${bib.teste.jogos&&!bib.teste.jogos.length&&!bib.teste.erro?'<p class="empty">A conversa respondeu, mas nenhum jogo foi reconhecido: abra Editar → Formato das respostas e cole uma resposta real para ajustar.</p>':''}
    ${bib.teste.sinopse||bib.teste.texto_bruto?`<p><b>Cover:</b> ${esc(bib.teste.sinopse||bib.teste.texto_bruto).slice(0,600)}</p>`:''}${bib.teste.texto?`<p>${esc(bib.teste.texto)}${bib.teste.nome?': '+esc(bib.teste.nome):''}</p>`:''}
    <div class="row-actions"><button class="ghost" data-b="fechar_teste">Fechar</button></div></section>`:'';
  let hist=bib.hist?`<section class="block"><h2>Histórico</h2>${bib.hist.map(x=>`<div><small>${quando(x.ts)} · ${esc(x.evento)} ${esc(x.termo||'')} ${x.ok===false?'⚠ '+esc(x.erro||''):x.n!=null?'· '+x.n+' itens':''}</small></div>`).join('')}<div class="row-actions"><button class="ghost" data-b="fechar_hist">Fechar</button></div></section>`:'';
  let pesq=`<section class="block"><h2>Pesquisa unificada</h2><div class="grid2"><input id="pq" placeholder="Nome do jogo" value="${esc(bib.pq||'')}"><select id="pq-plat">${opt([['','Todas as plataformas'],...p.plataformas.map(x=>[x.id,x.nome])],bib.pqPlat||'')}</select></div><div class="row-actions"><button data-b="pesquisar">Pesquisar em todas</button></div>
    ${bib.pesq?`<p><small>${Object.values(bib.pesq.fontes).map(f=>`${esc(f.nome)}: ${f.ok?f.n+(f.total&&f.total>f.n?' de '+f.total+(f.mais?' (há mais páginas no Play)':''):'')+(f.cache?' (cache)':''):'⚠ '+esc(f.erro||'')}`).join(' · ')||'nenhuma biblioteca ativa'}</small></p>
    ${bib.pesq.jogos.map(j=>`<div class="cartao-b"><b>${esc(j.titulo)}</b><small>${esc(j.plataforma||'')} · ${j.ofertas.map(o=>esc((o.icone||'')+' '+o.biblioteca_nome)).join(', ')}</small></div>`).join('')}`:''}</section>`;
  let plat=`<section class="block"><h2>Plataformas</h2><p class="sub">${p.plataformas.length} cadastradas. Só precisa mexer aqui se faltar um console.</p>
    <div class="row-actions"><button class="ghost" data-p="nova">Adicionar plataforma</button><button class="ghost" data-p="ver">${bib.plat?'Esconder':'Ver todas'}</button></div>
    ${bib.platForm?`<div class="grid2">${[['id','Id (ex.: pico8)'],['nome','Nome'],['curto','Nome abreviado'],['icone','Ícone'],['categoria','Categoria'],['fabricante','Fabricante'],['extensoes','Extensões (vírgula)'],['formatos','Formatos'],['emuladores','Emuladores'],['runtimes','Runtimes'],['dispositivos','Dispositivos'],['instalacao','Métodos de instalação'],['fontes','Fontes'],['traducao','Métodos de tradução']].map(([k,t])=>`<label>${t}<input id="p-${k}" value="${esc(Array.isArray(bib.platForm[k])?bib.platForm[k].join(', '):bib.platForm[k]||'')}"></label>`).join('')}
      <label>Execução<select id="p-execucao">${opt([['catalogo','Só catálogo'],['emulacao','Emulação'],['nativo','Nativo'],['streaming','Streaming'],['port','Port']],bib.platForm.execucao||'catalogo')}</select></label></div>
      <div class="row-actions"><button data-p="salvar">Salvar plataforma</button><button class="ghost" data-p="cancelar">Cancelar</button></div>`:''}
    ${bib.plat?p.plataformas.map(x=>`<div class="cartao-b"><b>${esc(x.icone||'')} ${esc(x.nome)}</b><small>${esc(x.fabricante||'')} · ${esc(x.execucao)}${(x.dispositivos||[]).length?' · '+esc(x.dispositivos.join(', ')):''}${x.personalizada?' · sua':''}</small>
      <div class="row-actions"><button class="ghost" data-p="editar" data-id="${esc(x.id)}">Editar</button><button class="ghost" data-p="remover" data-id="${esc(x.id)}">Remover</button></div></div>`).join(''):''}</section>`;
  return `<div class="bibl"><h1>Bibliotecas e fontes</h1>${aviso}
   ${tgBox}${desc}${entregasBox}${escolha}${form}${teste}${hist}
   <section class="block"><h2>Suas bibliotecas (${d.bibliotecas.length})</h2>${cards||'<p class="empty">Nenhuma ainda. Use 🔎 Procurar minhas bibliotecas.</p>'}
   <div class="row-actions"><button class="ghost" data-b="nova">Adicionar manualmente</button><button class="ghost" data-b="exportar">Exportar</button><label class="btn ghost">Importar<input type="file" id="b-importar" accept=".json" hidden></label><button class="ghost" data-b="coletar_rankings">Coletar rankings</button></div></section>
   ${pesq}${plat}</div>`;
}
function listaConv(){let q=(bib.filtro||'').toLowerCase();let l=(bib.conversas||[]).filter(c=>!q||(c.titulo+' '+c.username).toLowerCase().includes(q)).slice(0,100);
  return l.map(c=>`<button class="ghost item-b" data-b="escolher" data-id="${esc(c.username||c.id)}"><b>${esc(c.titulo)}</b> <small>${c.username?'@'+esc(c.username):''} · ${c.tipo}</small></button>`).join('')||'<p class="empty">Nada com esse nome.</p>'}

async function bibAcao(a,id){
  const post=(body)=>api('/bibliotecas',{method:'POST',body});
  if(a==='descobrir'){let r=await ocupado('Procurando bots e canais com nome de console…',()=>api('/telegram/descobrir',{method:'POST',body:{}}));if(!r.ok)return toast(r.erro);bib.desc=r;bib.conversas=null;return render()}
  if(a==='conversar'){let x=(bib.dados?.bibliotecas||[]).find(y=>y.id===id);return abrirConversa(id,x?.nome)}
  if(a==='fechar_desc'){bib.desc=null;return render()}
  if(a==='aprovar'){let lista=[];bib.desc.candidatas.forEach((c,i)=>{let ck=document.getElementById('dc-'+i);if(ck&&ck.checked&&!c.cadastrada)lista.push({...c.dados,plataforma:v('dp-'+i)})});
    if(!lista.length)return toast('Nada marcado');let r=await ocupado(`Salvando ${lista.length} biblioteca(s)…`,()=>api('/telegram/aprovar',{method:'POST',body:{bibliotecas:lista}}));bib.desc=null;toast(`${r.salvas} biblioteca(s) cadastrada(s). Toque em Testar pesquisa em uma delas.`);return render()}
  if(a==='listar_conversas'){let r=await ocupado('Buscando bots e canais…',()=>api('/telegram/conversas',{method:'POST',body:{}}));if(!r.ok)return toast(r.erro);bib.conversas=r.conversas;bib.filtro='';return render()}
  if(a==='fechar_lista'){bib.conversas=null;return render()}
  if(a==='fechar_teste'){bib.teste=null;return render()}
  if(a==='fechar_hist'){bib.hist=null;return render()}
  if(a==='escolher'){let r=await ocupado('Lendo as últimas mensagens dessa conversa e preenchendo…',()=>api('/telegram/sugerir',{method:'POST',body:{conversa:id}}));if(!r.ok)return toast(r.erro);
    bib.rascunho=r.dados;bib.editando='';bib.prev=r.previa;bib.amostra=r.amostra;bib.obs=r.observacoes;bib.conversas=null;bib.desc=null;await render();document.getElementById('b-nome')?.scrollIntoView({block:'center'});return}
  if(a==='nova'){bib.rascunho=null;bib.obs=null;bib.amostra='';bib.prev=null;bib.editando='';return render()}
  if(a==='editar'){bib.rascunho=null;bib.editando=id;bib.prev=null;await render();document.getElementById('b-nome')?.scrollIntoView({block:'center'});return}
  if(a==='cancelar'){bib.rascunho=null;bib.obs=null;bib.amostra='';bib.editando=null;return render()}
  if(a==='previa'){let f;try{f=JSON.parse(v('b-formato')||'{}')}catch(e){return toast('Formato não é JSON válido')}
    let r=await post({acao:'previa',formato:f,texto:v('b-amostra'),plataforma:v('b-plataforma'),cover:true});bib.prev={jogos:r.jogos,cover:r.cover,ranking:r.ranking};return render()}
  if(a==='salvar'){let dados={nome:v('b-nome'),icone:v('b-icone'),tipo:v('b-tipo'),plataforma:v('b-plataforma'),idiomas:v('b-idiomas'),prioridade:+v('b-prio')||0};
    for(let [k,i] of [['conversa','b-conversa'],['comando_pesquisa','b-cmd'],['comando_cover','b-cover'],['caminho','b-caminho'],['dispositivo','b-disp'],['url','b-url'],['loja','b-loja']])if(document.getElementById(i))dados[k]=v(i);
    if(document.getElementById('b-rank'))dados.rankings=document.getElementById('b-rank').checked;
    if(document.getElementById('b-formato')){try{dados.formato=JSON.parse(v('b-formato'))}catch(e){return toast('Formato não é JSON válido')}}
    await post({acao:'salvar',id:bib.editando||null,dados});bib.editando=null;bib.rascunho=null;bib.obs=null;bib.amostra='';toast('Biblioteca salva. Agora toque em Testar pesquisa.');return render()}
  if(a==='exportar'){let r=await post({acao:'exportar'});let u=URL.createObjectURL(new Blob([JSON.stringify(r.config,null,1)],{type:'application/json'}));let l=document.createElement('a');l.href=u;l.download='commander-bibliotecas.json';l.click();return}
  if(a==='hist'){bib.hist=(await api('/bibliotecas?id='+encodeURIComponent(id))).historico;return render()}
  if(a==='pesquisar'){bib.pq=v('pq');bib.pqPlat=v('pq-plat');bib.pesq=await ocupado('Pesquisando em todas as bibliotecas (o Telegram leva até ~20 s)…',()=>api('/pesquisa?q='+encodeURIComponent(bib.pq)+(bib.pqPlat?'&plataformas='+bib.pqPlat:'')));return render()}
  if(a==='remover'&&!confirm('Remover esta biblioteca? (jogos e arquivos não são apagados)'))return;
  if(a==='testar_pesquisa'){let termo=prompt('Pesquisa de teste','god');if(!termo)return;bib.teste=await ocupado(`Pesquisando "${termo}"… (até ~20 s no Telegram)`,()=>post({acao:a,id,termo}));return render()}
  if(a==='testar_cover'){let termo=prompt('Jogo para testar o Cover','god')||'god';
    bib.teste=await ocupado('Pesquisando e abrindo o Cover do primeiro resultado…',async()=>{let p=await post({acao:'testar_pesquisa',id,termo});let it=(p.itens||[]).find(x=>x.botao_cover!=null||x.cmd_cover);return it?await post({acao:a,id,item:it}):{erro:p.erro||'nenhum resultado com botão Cover'}});return render()}
  let r=await ocupado('Executando…',()=>post({acao:a,id}));bib.teste=a.startsWith('testar')?r:bib.teste;if(a==='coletar_rankings')toast(`${r.novas} lista(s) nova(s)`);else if(!a.startsWith('testar'))toast('Feito');render()
}
async function tgAcao(a){
  const tg=(op,body)=>api('/telegram/'+op,{method:'POST',body});let r;
  if(a==='configurar')r=await tg('configurar',{api_id:v('tg-id').trim(),api_hash:v('tg-hash').trim()});
  else if(a==='trocar_api'){bib.tg={...bib.tg,configurada:false};return render()}
  else if(a==='reenviar'){bib.tgPasso=null;bib.tg={...bib.tg,aguardando_codigo:false};return render()}
  else if(a==='enviar_codigo'){r=await tg('enviar_codigo',{telefone:v('tg-tel')});if(r.ok)bib.tgPasso='codigo'}
  else if(a==='confirmar'){r=await tg('confirmar',{codigo:v('tg-codigo')});if(r.precisa_senha)bib.tgPasso='senha'}
  else if(a==='senha')r=await tg('senha',{senha:v('tg-senha')});
  else if(a==='revogar'){if(!confirm('Revogar a sessão do Commander no Telegram?'))return;r=await tg('revogar',{})}
  if(r&&!r.ok)return toast(r.erro||'falhou');if(r?.autenticada)bib.tgPasso=null;bib.tg=null;toast(r?.texto||'ok');render()
}
async function platAcao(a,id){
  if(a==='ver'){bib.plat=!bib.plat;return render()}
  if(a==='nova'){bib.platForm={};return render()}
  if(a==='editar'){bib.platForm=bib.plats.find(p=>p.id===id)||{};bib.plat=true;return render()}
  if(a==='cancelar'){bib.platForm=null;return render()}
  if(a==='salvar'){let dados={};document.querySelectorAll('[id^="p-"]').forEach(i=>dados[i.id.slice(2)]=i.value);let pid=dados.id;delete dados.id;
    await api('/plataformas',{method:'POST',body:{acao:'salvar',id:pid,dados}});bib.platForm=null;bib.plats=null;toast('Plataforma salva');return render()}
  if(a==='remover'){if(!confirm('Remover esta plataforma do catálogo? (dá para restaurar)'))return;await api('/plataformas',{method:'POST',body:{acao:'remover',id}});bib.plats=null;render()}
}
async function entregasAcao(a,id){
  if(a==='nova'){bib.entregaForm={modo:'mensagem'};return render()}
  if(a==='editar'){bib.entregaForm=(bib.entregas||[]).find(x=>x.id===id)||null;return render()}
  if(a==='cancelar'){bib.entregaForm=null;return render()}
  let body;
  if(a==='salvar'){
    const dados={};
    for(const k of ['id','biblioteca','conversa','modo','catalogo_id','torrent_sha256','info_sha1'])dados[k]=v('e-'+k).trim();
    dados.torrent_sha256=dados.torrent_sha256.toLowerCase();dados.info_sha1=dados.info_sha1.toLowerCase();
    if(!/^[a-z0-9-]{1,80}$/.test(dados.id)||!/^[a-z0-9-]{1,100}$/.test(dados.catalogo_id))return toast('ID inválido');
    const b=(bib.dados?.bibliotecas||[]).find(x=>x.id===dados.biblioteca);
    if(!b||b.tipo!=='telegram'||b.ativa===false||b.conversa!==dados.conversa||!/^-?\d{5,20}$/.test(dados.conversa))return toast('Biblioteca ou conversa inválida');
    if(!/^[a-f0-9]{64}$/.test(dados.torrent_sha256)||!/^[a-f0-9]{40}$/.test(dados.info_sha1))return toast('Hashes inválidos');
    if(dados.modo==='mensagem'){
      dados.mensagem=Number(v('e-mensagem'));
      if(!Number.isSafeInteger(dados.mensagem)||dados.mensagem<=0)return toast('Mensagem inválida');
    }else if(dados.modo==='bot'){
      dados.comando=v('e-comando').trim();
      if(!/^\d{5,20}$/.test(dados.conversa)||!/^\/[A-Za-z][A-Za-z0-9_]{0,31}$/.test(dados.comando))return toast('Bot ou comando inválido');
    }else return toast('Modo inválido');
    body={acao:'salvar',id_original:bib.entregaForm.id||null,entrega:dados};
  }else if(a==='salvar_distribuidor'){
    const dados={};
    for(const k of ['id','biblioteca','conversa','comando_modelo','comando_catalogo'])dados[k]=v('d-'+k).trim();
    if(dados.comando_catalogo&&!/^\/[A-Za-z][A-Za-z0-9_]{0,31}$/.test(dados.comando_catalogo))return toast('Comando do catálogo inválido');
    if(!/^[a-z0-9-]{1,40}$/.test(dados.id))return toast('ID do distribuidor inválido');
    if(!/^\d{5,20}$/.test(dados.conversa))return toast('Informe o ID numérico do bot');
    if(!/^\/[A-Za-z][A-Za-z0-9_]{0,31}( \{catalogo_id\})?$/.test(dados.comando_modelo))return toast('Comando-modelo inválido');
    body={acao:'salvar_distribuidor',distribuidor:dados};
  }else if(a==='importar_catalogo'){
    body={acao:'importar_catalogo',id};
  }else if(a==='remover_distribuidor'){
    if(!confirm('Remover distribuidor?'))return;
    body={acao:'remover_distribuidor',id};
  }else if(a==='remover'){
    if(!confirm('Remover entrega?'))return;
    body={acao:'remover',id};
  }else if(a!=='ver')return;
  bib.ocupado='Atualizando entregas…';
  try{
    const r=await (body?api('/telegram/entregas',{method:'POST',body}):api('/telegram/entregas'));
    if(!r?.ok)return toast(r?.erro||'Falha na operação');
    bib.entregas=r.entregas||[];bib.distribuidores=r.distribuidores||[];
    if(r.importacao)toast(r.importacao.ok?`Catálogo importado: ${r.importacao.total} jogos${r.importacao.recusados?`, ${r.importacao.recusados} recusados`:''}.`:`Distribuidor salvo; catálogo não importado agora (${r.importacao.erro||'falha'}). Tento de novo sozinho.`);
    if(body)bib.entregaForm=null;
  }catch(e){return toast(e.message||'Falha na operação')}
  finally{bib.ocupado=''}
  return render();
}
document.addEventListener('click',async e=>{let b=e.target.closest('[data-b],[data-tg],[data-p],[data-e]');if(!b||state.tab!=='bibliotecas')return;
  if(bib.ocupado)return toast('Aguarde: '+bib.ocupado);
  try{if(b.dataset.b)await bibAcao(b.dataset.b,b.dataset.id);else if(b.dataset.tg)await tgAcao(b.dataset.tg);else if(b.dataset.e)await entregasAcao(b.dataset.e,b.dataset.id);else await platAcao(b.dataset.p,b.dataset.id)}catch(x){bib.ocupado='';toast(x.message);render()}});
document.addEventListener('input',e=>{if(state.tab==='bibliotecas'&&e.target.id==='c-filtro'){bib.filtro=e.target.value;let l=document.getElementById('lista-conv');if(l)l.innerHTML=listaConv()}});
document.addEventListener('change',async e=>{if(state.tab!=='bibliotecas')return;
  if(e.target.id==='b-tipo'&&bib.editando!==null&&!bib.rascunho){let b=bib.dados.bibliotecas.find(x=>x.id===bib.editando);if(b)b.tipo=e.target.value;render()}
  if(e.target.id==='b-importar'&&e.target.files[0]){try{let cfg=JSON.parse(await e.target.files[0].text());let r=await api('/bibliotecas',{method:'POST',body:{acao:'importar',config:cfg}});toast(`Importadas: ${r.bibliotecas} biblioteca(s), ${r.plataformas} plataforma(s)`);render()}catch(x){toast(x.message)}}});
