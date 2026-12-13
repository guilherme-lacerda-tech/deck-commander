// Commander Web com controle físico (Steam Deck no Gaming Mode, RG505) e toque: direcional/analógico move o foco
// para o elemento mais próximo naquela direção, A ativa, B volta, LB/RB trocam de seção. Sem dependências.
(function(){
  const q=new URLSearchParams(location.search);
  if(q.get('deck')==='1'){document.documentElement.classList.add('deck');sessionStorage.setItem('dc-deck','1')}
  else if(sessionStorage.getItem('dc-deck')==='1')document.documentElement.classList.add('deck');
  const SEL='button,a[href],select,input,textarea,[data-c],[data-sobe],.file';
  // conversa do Telegram aberta: o foco anda só dentro dela (B minimiza e volta ao Commander)
  const raiz=()=>{const c=document.getElementById('conv');return c&&!c.hidden?c:document};
  const visiveis=()=>[...raiz().querySelectorAll(SEL)].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&!e.disabled&&getComputedStyle(e).visibility!=='hidden'});
  const centro=r=>({x:r.left+r.width/2,y:r.top+r.height/2});
  function focar(e){if(!e)return;if(!e.hasAttribute('tabindex')&&!/^(BUTTON|A|SELECT|INPUT)$/.test(e.tagName))e.setAttribute('tabindex','0');e.focus({preventScroll:true});e.scrollIntoView({block:'nearest',inline:'nearest',behavior:'smooth'})}
  function mover(d){
    const atual=document.activeElement&&document.activeElement!==document.body?document.activeElement:null;
    const els=visiveis();if(!atual||!els.includes(atual)&&raiz()!==document){focar(document.querySelector('#nav .active')||els[0]);return}
    const a=centro(atual.getBoundingClientRect());let melhor=null,nota=1e12;
    for(const e of els){if(e===atual)continue;const c=centro(e.getBoundingClientRect());const dx=c.x-a.x,dy=c.y-a.y;
      const ok={dir:dx>4,esq:dx<-4,baixo:dy>4,cima:dy<-4}[d];if(!ok)continue;
      const prim=(d==='dir'||d==='esq')?Math.abs(dx):Math.abs(dy),sec=(d==='dir'||d==='esq')?Math.abs(dy):Math.abs(dx);
      const n=prim+sec*2.5;if(n<nota){nota=n;melhor=e}}
    if(melhor)focar(melhor);
  }
  function secao(p){const b=[...document.querySelectorAll('#nav [data-tab]')];const i=b.findIndex(x=>x.classList.contains('active'));const n=b[(i+p+b.length)%b.length];n.click();setTimeout(()=>focar(n),50)}
  function voltar(){
    if(window.convVoltar&&convVoltar()){const b=document.getElementById('conv-bolinha');if(b&&!b.hidden)focar(b);return 'ok'}
    if(window.state&&state.tab!=='inicio'){tab('inicio');setTimeout(()=>focar(document.querySelector('#nav .active')),50);return 'ok'}
    if(document.documentElement.classList.contains('deck')){location.href='/play/';return 'ok'}
    return 'sair';
  }
  window.voltarApp=voltar; // botão voltar do Android
  function ativar(){const a=document.activeElement;if(!a||a===document.body){mover('baixo');return}
    if(a.matches('.file')&&a.dataset.pasta==='1'&&a.dataset.lado==='origem'){a.dispatchEvent(new MouseEvent('dblclick',{bubbles:true}));return}
    a.click()}
  document.addEventListener('keydown',e=>{
    const campo=/^(INPUT|TEXTAREA)$/.test(e.target.tagName);
    const m={ArrowRight:'dir',ArrowLeft:'esq',ArrowDown:'baixo',ArrowUp:'cima'}[e.key];
    if(m&&!(campo&&(m==='dir'||m==='esq'))&&e.target.tagName!=='SELECT'){e.preventDefault();mover(m);return}
    if(campo)return;
    if(e.key==='PageUp'){e.preventDefault();secao(-1)}else if(e.key==='PageDown'){e.preventDefault();secao(1)}
    else if(e.key==='Escape'||e.key==='Backspace'){e.preventDefault();voltar()}
  },true);
  const est={};const REP={atraso:380,passo:120};
  function botao(id,on,fn,rep){const s=est[id]||(est[id]={on:false,t:0});const t=performance.now();
    if(on&&!s.on){fn();s.t=t+REP.atraso}else if(on&&rep&&t>s.t){fn();s.t=t+REP.passo}s.on=on}
  const p=(g,i)=>{const b=g.buttons&&g.buttons[i];return !!(b&&(b.pressed||Number(b.value)>0.55))};
  function laco(){let gs=[];try{gs=navigator.getGamepads?.()||[]}catch(e){}
    for(const g of gs){if(!g)continue;const ax=+g.axes?.[0]||0,ay=+g.axes?.[1]||0,dx=+g.axes?.[6]||0,dy=+g.axes?.[7]||0;
      botao('dir',p(g,15)||ax>.55||dx>.55,()=>mover('dir'),true);botao('esq',p(g,14)||ax<-.55||dx<-.55,()=>mover('esq'),true);
      botao('baixo',p(g,13)||ay>.55||dy>.55,()=>mover('baixo'),true);botao('cima',p(g,12)||ay<-.55||dy<-.55,()=>mover('cima'),true);
      botao('a',p(g,0),ativar);botao('b',p(g,1),voltar);botao('lb',p(g,4),()=>secao(-1));botao('rb',p(g,5),()=>secao(1));
      botao('y',p(g,3),()=>document.querySelector('#tx-copiar')?.click());break}
    requestAnimationFrame(laco)}
  requestAnimationFrame(laco);
  window.addEventListener('gamepadconnected',()=>{document.documentElement.classList.add('controle');if(!document.activeElement||document.activeElement===document.body)mover('baixo')});
})();
