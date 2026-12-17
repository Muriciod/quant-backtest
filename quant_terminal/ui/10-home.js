let homeAsset = 'BTC';
let homeChart, homePrices;
const marketButton = (label,a,kind,cls='')=>btn(label,'openMarket','upRight',cls,`data-value="${a}" data-kind="${kind}"`);
actions.openMarket = (b,a)=>navigate('market',{asset:a,demo:b.dataset.kind==='demo'});
actions.demoMarket = ()=>navigate('market',{asset:'ETH',demo:true});
actions.homePrice = (_,a)=>{homeAsset=a;buildHomeChart();};
actions.replay = ()=>navigate('market',{asset:homeAsset,causal:true,demo:!homePrices});
function buildHomeChart() {
  if(!$('#homeChart')) return;
  homeChart?.destroy();
  const a=homeAsset;
  const info=homePrices?.[a];
  const target=$('#homeChart');
  const list=$('#favList');
  list.innerHTML = prefs.favorites.map(k=>{
    const last = homePrices?.[k];
    return `<button type="button" class="watch-item" data-do="${last?'homePrice':'asset'}" data-value="${k}" aria-pressed="${Boolean(last&&k===a)}">
      ${coin(k)}<span class="watch-name"><b>${k}</b><small>${symbols[k]}</small></span>
      ${last?spark(last.closes):''}<span class="watch-price">${last?price(last.price):'Sin histórico'}</span></button>`;
  }).join('') || empty('Sin favoritas','Elegí qué monedas querés ver aquí.',link('Elegir favoritas','settings'),'star');
  if(!info) {
    target.innerHTML = empty('Explorá un ejemplo de mercado','No se encontró el panel histórico horario local. Podés abrir un gráfico con velas ficticias o buscar los archivos del proyecto.',btn('Ver ejemplo de ETH','demoMarket','market','primary')+link('Localizar datos','data','folder'),'market');
    return;
  }
  const rows=info.closes.map((c,i)=>({c,t:info.t-(info.closes.length-1-i)*3600000}));
  target.innerHTML=`<div class="between wrap chart-title"><div class="row">${coin(a)}<h2>${symbols[a]} <span>${a}/USDT</span></h2></div>
       ${tag('Histórico · 1 h')}</div>
    <div class="between wrap home-quote"><div class="row"><strong id="homePrice">${price(info.price)}</strong><span>USDT</span></div>
       <span class="label" id="homeStamp">${when(info.t)}</span></div>
    <div class="canvas-wrap"><canvas tabindex="0" id="overview" aria-label="Últimas 48 velas horarias de ${a}. Flechas para consultar cierres."></canvas></div>
    <div class="between home-chart-foot"><span class="label">48 cierres · Binance USDⓈ-M</span>${marketButton('Abrir gráfico',a,'historical','text')}</div>`;
  homeChart=trend($('#overview'),rows,{
    get:r=>r.c,format:price,axis:(r,i)=>i===0?day(r.t,false):i===47?time(r.t):time(r.t),
    onFocus:r=>{ $('#homePrice').textContent=price(r.c); $('#homeStamp').textContent=when(r.t); },
  });
}
function historyCard() {
  return state.recent.map(x=>`<div class="history-item">${coin(x.dataset,true)}<div class="fill"><b>${strategies[x.strategy][0]}</b><small>${x.dataset} · ${when(x.t)}</small></div><span class="${signClass(x.net)}">${signed(x.net)} USDT</span></div>`).join('') || `<div class="first-sim">
    <h3>Tu primera simulación</h3><p>Probá cómo cambian los resultados al incluir comisiones y otros costos. Usá capital virtual y precios ficticios.</p>${link('Abrir laboratorio','lab','lab')}</div>`;
}
const highlights=[
  ['0.24.0','Factibilidad de nuevas ideas','Pausa recomendada'],
  ['0.23.0','Auditoría de investigaciones','34 entradas revisadas'],
  ['0.22.0','Contracción del interés abierto','Sin medir retornos'],
];
pages.home = async (el,_,id)=>{
  homeAsset = prefs.favorites.includes(homeAsset)?homeAsset:prefs.favorites[0]||'BTC';
  const hist = (title,version,verdict)=>`<button class="study-link" data-doc="informe-${version}.md"><span class="doc-icon">${icon('document',18)}</span><span class="fill"><b>${title}</b><small>${version} · ${verdict}</small></span>${icon('right',15)}</button>`;
  el.innerHTML=`${heading('Vista general','Todavía no hay una estrategia con ventaja económica confirmada.',link('Probar simulación','lab','play')+link('Agente IA','agent','agent')+link('Discovery Lab','discovery','discovery','primary'))}
    <div class="home-grid">
      <div id="homeChart" class="panel home-chart">${loading('Preparando el gráfico…')}</div>
      <section class="panel watch">
        <div class="panel-head"><h2>Favoritas</h2>${ibtn('Editar favoritas','editFavorites','settings')}</div>
        <div id="favList">${loading('Localizando series…')}</div>
        <div class="watch-caption">${icon('clock',14)}<span id="favDate">Último cierre disponible · USDT</span></div>
      </section>
    </div>
    <div class="quick-actions">
      ${link('Explorar mercado','market','market')}
      ${btn('Reproducir velas','replay','restart')}
      ${link('Analizar Order Flow','flow','flow')}
      ${link('Ver investigaciones','research','research')}
    </div>
    <div class="home-grid lower">
      <section class="panel"><div class="panel-head"><h2>Últimas investigaciones</h2>${link('Ver todas','research','arrow','text')}</div>
        <div>${highlights.map(([v,t,s])=>hist(t,v,s)).join('')}</div>
      </section>
      <section class="panel"><div class="panel-head"><h2>Simulaciones</h2>${synthetic()}</div>
        <div id="recent">${historyCard()}</div>
      </section>
    </div>
    <div class="home-state between wrap"><div class="row wrap">${icon('verified',17)} Motor local listo
      <button data-go="data" id="homeData">Revisando datos…</button>
      <button data-go="live" id="homeService">Captura detenida</button></div>
      <span>Exploración local · Sin dinero real.</span></div>`;
  updateService();
  release=()=>{homeChart?.destroy();homeChart=null;};
  repaint=()=>homeChart?.paint();
  loadInventory().then(rows=>{
    if (id===epoch) $('#homeData').textContent=`${rows.filter(r=>r.available).length} de ${rows.length} conjuntos locales`;
  }).catch(()=>{if(id===epoch) $('#homeData').textContent='Verificar datos';});
  try {
    const latest=prices ?? await api('latest');
    if (id!==epoch) return;
    prices=homePrices=latest;
    $('#favDate').textContent=`Cierres de ${day(prices.BTC.t)} · USDT`;
  } catch(e) {
    if (id!==epoch) return;
    homePrices=null;
    $('#favDate').textContent='Panel horario ausente o sin verificar';
  }
  buildHomeChart();
};
actions.editFavorites = ()=>navigate('settings',{favorites:true});
