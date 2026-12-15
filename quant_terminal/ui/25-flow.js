let flowState, flowGraph;
function flowControls(f) {
  const book=f.tab==='book';
  const assetsHere=book?['BTC','ETH']:assets;
  const selectAsset=`<div class="row asset-select">${coin(f.asset,true)}<select id="flowAsset" aria-label="Activo de flujo">${options(assetsHere,f.asset)}</select></div>`;
  return `<div class="between wrap">
    ${choices({footprint:'Operaciones ejecutadas',book:'Libro de órdenes'},f.tab,'flowTab','Origen del flujo','tabs')}
    <div class="row wrap">${selectAsset}${book?
     `<span class="label">1 jun 2024 · UTC</span><select id="bookSpan" aria-label="Ventana visible">${options({600:'10 minutos',180:'3 minutos',60:'1 minuto'},f.span)}</select>`:
     `<select id="flowDate" aria-label="Sesión UTC">${options({'2024-02-03':'3 feb 2024','2024-02-06':'6 feb 2024'},f.date)}</select>
      <select id="flowInterval" aria-label="Intervalo">${options({1:'1 min',5:'5 min',15:'15 min'},f.width)}</select>`}</div>
   </div>`;
}
function flowSlider(index,total,stamp) {
  return `<div class="row time-slider">${ibtn('Instante anterior','flowPrev','left')}
    <input type="range" min="0" max="${total-1}" step="1" value="${index}" id="flowSeek" aria-label="Instante que querés inspeccionar">
    ${ibtn('Instante siguiente','flowNext','right')}<b id="flowStamp">${stamp} UTC</b>
   </div>`;
}
function flowMove(f,index) {
  if(!f.data) return;
  const n=clamp(index,0,f.data.series.length-1);
  if(f.tab==='book') {
    f.index=n;
    updateBook(f);
  } else if(f.data.index!==n) {
    f.minute=n*f.width;
    fetchFlow(f);
  }
}
actions.flowPrev=()=>flowMove(flowState,(flowState.tab==='book'?flowState.index:flowState.data.index)-1);
actions.flowNext=()=>flowMove(flowState,(flowState.tab==='book'?flowState.index:flowState.data.index)+1);
function bindFlowTime(f) {
  const node=$('#flowSeek');
  node.oninput=()=>{
    const r=f.data.series[Number(node.value)];
    $('#flowStamp').textContent=time(r.t,f.tab==='book')+' UTC';
    if(f.tab==='book') flowMove(f,Number(node.value));
  };
  node.onchange=()=>flowMove(f,Number(node.value));
}
function levelsTable(f) {
  const {series,index,levels}=f.data;
  const r=series[index];
  const max=Math.max(...levels.map(l=>Math.max(l.buy,l.sell)));
  const side=(x,cls)=>`<span class="foot-${cls}" style="--volume:${max?x*100/max:0}%">${num(x,4)}</span>`;
  const center=levels.findIndex(l=>l.price===r.poc);
  const start=clamp(f.offset??center-6,0,Math.max(0,levels.length-13));
  f.offset=start;
  $('#levels').innerHTML=`<div class="level-row level-head"><b>Venta</b><b>Precio · USDT</b><b>Compra</b></div>
    ${levels.slice(start,start+13).map(({price:p,buy,sell})=>`<div class="level-row ${p===r.poc?'poc':''}">${side(sell,'sell')}<b>${p===r.poc?'<small>POC</small>':''}${price(p)}</b>${side(buy,'buy')}</div>`).join('')}
    <div class="between level-controls">${ibtn('Ver precios más altos','levelsUp','left',start===0?'disabled':'')}<span>${start+1}–${Math.min(start+13,levels.length)} de ${levels.length}</span>
    ${btn('Ir al POC','levelsPoc','','text')}${ibtn('Ver precios más bajos','levelsDown','right',start+13>=levels.length?'disabled':'')}</div>`;
}
actions.levelsDown=()=>{flowState.offset+=13;levelsTable(flowState);};
actions.levelsUp=()=>{flowState.offset-=13;levelsTable(flowState);};
actions.levelsPoc=()=>{flowState.offset=null;levelsTable(flowState);};
function drawFlow(f) {
  const d=f.data, r=d.series[d.index], mode=f.curve;
  flowGraph?.destroy();
  const formatter=n=>mode==='price'?price(n):num(n,2,true);
  flowGraph=trend($('#flowTrend'),d.series,{
    get:r=>r[mode],format:formatter, color:mode==='delta'?'violet':'teal',fixed:d.index,
    axis:r=>time(r.t),select:n=>flowMove(f,n),baseline:mode==='price'?undefined:0,
    onFocus:(r,n,active)=>{
      $('#flowHover').textContent=`${time(r.t)} UTC · ${formatter(r[mode])} ${mode==='price'?'USDT':f.asset}${active?' · clic para elegir':''}`;
    },
  });
}
actions.flowCurve=(_,val)=>{
  flowState.curve=val;
  $$('[data-do=flowCurve]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.value===val));
  drawFlow(flowState);
};
function showFootprint(f) {
  const d=f.data, r=d.series[d.index];
  const range=`${time(r.t)}–${time(r.t+f.width*60000)} UTC`;
  const details=advanced()?`<div class="panel inset stack">
    <h3>Integridad y tiempos de la vela</h3>
    <div class="metrics">${metric('Volumen',num(r.volume,4),f.asset)}
      ${metric(term('Spread','Spread posterior'),num(r.post_spread_bp,4)+' pb',isNum(r.delay_ms)?num(r.delay_ms,0)+' ms tras el cierre':'Sin punta posterior')}
      ${metric('Hora del OI',time(r.oi_time),'Observación UTC')}
      ${metric('Disponible desde',time(r.available),'Demora supuesta de 5 min')}
    </div><p>Huella verificada · Binance USDⓈ-M · ${d.series.length} velas del piloto 0.14.0. El spread posterior no era observable al cierre.</p></div>`:'';
  $('#flowBody').innerHTML=`<div class="flow-grid">
    <section class="panel footprint">
      <div class="panel-head"><h2>${term('Footprint','Huella por precio')}</h2><small>${range}</small></div>
      <div id="levels"></div>
    </section>
    <div class="stack">
      <section class="panel inset flow-trend">
       <div class="between wrap">${choices({cvd:'CVD',delta:'Delta',price:'Precio'},f.curve,'flowCurve','Serie ejecutada')}<span class="label" id="flowHover"></span></div>
       <div class="canvas-wrap"><canvas id="flowTrend" tabindex="0" aria-label="Sesión completa. Clic, o flechas y Enter, para consultar una vela."></canvas></div>
       ${flowSlider(d.index,d.series.length,time(r.t))}
      </section>
      <section class="panel inset stack">
        <div class="between wrap"><h2>Volumen ejecutado · ${f.asset}</h2>${tag('Histórico')}</div>
        <div class="flow-metrics">
          ${metric('Compra agresora',num(r.buy,3),'','positive')}
          ${metric('Venta agresora',num(r.sell,3),'','negative')}
          ${metric(term('Delta'),signed(r.delta,3),'',signClass(r.delta))}
          ${metric(term('CVD'),signed(r.cvd,3))}
          ${metric(term('POC'),price(r.poc),'USDT')}
          ${metric(term('Open Interest'),num(r.oi,3),r.oi==null?'Sin observación':f.asset)}
        </div>
      </section>
    </div>
   </div>
   ${note('Cada fila muestra cuánto se negoció a ese precio. La barra más larga indica más volumen. El '+term('POC')+' marca el precio con más actividad. '+term('CVD')+' se acumula desde las 00:00 UTC.')}
   ${details}`;
  f.offset=null;
  levelsTable(f);
  drawFlow(f);
  bindFlowTime(f);
}
async function fetchFlow(f) {
  const id=epoch, request=++f.request;
  const book=f.tab==='book';
  const target=$('#flowBody');
  const wasFocus=document.activeElement?.id;
  target.setAttribute('aria-busy','true');
  if(!f.data) target.innerHTML=loading(book?'Comprobando el libro y sus relojes…':'Conciliando niveles con el volumen ejecutado…');
  try {
    const {asset,date,minute,width}=f;
    const data=book?await api('book',{asset}):await api('footprint',{asset,date,minute,width});
    if (id!==epoch || request!==f.request) return;
    f.data=data;
    flowGraph?.destroy();
    if(book) showBook(f); else showFootprint(f);
    if(['flowSeek','flowTrend'].includes(wasFocus)) document.getElementById(wasFocus)?.focus({preventScroll:true});
  } catch(err) {
    if(id!==epoch || request!==f.request) return;
    f.data=null;
    target.innerHTML=empty('No se pudo abrir esta sesión',esc(err.message),link('Revisar carpetas','data','folder')+btn('Consultar informe','flowReport','document'),'flow');
  } finally {
    if(id===epoch && request===f.request) target.removeAttribute('aria-busy');
  }
}
actions.flowReport=()=>readDocument(flowState.tab==='book'?'informe-0.17.0.md':'informe-0.14.0.md');
function mountFlow(f) {
  flowGraph?.destroy();
  f.data=null;
  const book=f.tab==='book';
  $('#page').innerHTML=`${heading('Order Flow',book?'Explorá las órdenes visibles en el libro histórico de BTC y ETH.':'Observá qué se negoció a cada precio y quién inició la operación.',link('Monitor en vivo','live','live'))}
    ${flowControls(f)}<div class="stack" id="flowBody"></div>`;
  $('#flowAsset').onchange=e=>{f.asset=e.target.value;mountFlow(f);};
  if(book) $('#bookSpan').onchange=e=>{f.span=Number(e.target.value);if(f.data) showBook(f);};
  else {
    $('#flowDate').onchange=e=>{f.date=e.target.value;mountFlow(f);};
    $('#flowInterval').onchange=e=>{f.width=Number(e.target.value);mountFlow(f);};
  }
  fetchFlow(f);
}
actions.flowTab=(_,tab)=>{
  const f=flowState;
  if(tab===f.tab) return;
  f.tab=tab;
  if(tab==='book'&&!['BTC','ETH'].includes(f.asset)) {
    f.asset='BTC';toast('El piloto del libro cubre solo BTC y ETH. Se abrió BTC.');
  }
  mountFlow(f);
};
pages.flow=(el,extra)=>{
  if(!extra.resume||!flowState) flowState={asset:extra.asset||'BTC',date:'2024-02-03',minute:720,width:5,tab:extra.tab||'footprint',span:600,index:150,curve:'cvd',request:0};
  mountFlow(flowState);
  release=()=>{flowGraph?.destroy();flowGraph=null;};
  repaint=()=>flowGraph?.paint();
};
