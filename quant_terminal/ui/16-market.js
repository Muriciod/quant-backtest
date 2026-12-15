let marketState, marketChart;
function marketRange(m) {
  if(m.demo) return ['2024-01-01',m.asset==='BTC'?'2024-01-08':'2024-01-05'];
  return m.interval.endsWith('m')?['2023-11-01','2024-01-31']:['2023-01-01','2024-12-31'];
}
function initMarket(extra) {
  if(extra.resume && marketState) return;
  const demo = Boolean(extra.demo);
  const asset = demo ? (extra.asset==='BTC'?'BTC':'ETH') : extra.asset||prefs.favorites[0]||'BTC';
  const interval=demo?(asset==='BTC'?'1d':'1h'):extra.interval||prefs.interval;
  const m=marketState={asset,demo,interval,causal:Boolean(extra.causal),speed:1,layers:[...prefs.layers],count:80};
  if(extra.oi && !m.layers.includes('oi')) m.layers.push('oi');
  const [lo,hi]=marketRange(m);
  const target=demo?lo:m.causal?interval.endsWith('m')?'2024-01-10':'2024-06-01':hi;
  m.date=extra.date||target;
  m.stamp=null;
  if(m.date===hi && !m.causal) m.stamp=Date.parse(hi+'T00:00Z')+86400000-intervalMs(interval);
  m.home=m.stamp;
  m.homeDay=m.date;
}
function intervalMs(v) {
  return parseInt(v)*({m:60000,h:3600000,d:86400000}[v.at(-1)]);
}
const marketLegend = (label,id)=>`<span>${label} <b id="${id}">—</b></span>`;
function marketControls(m) {
  const [min,max]=marketRange(m);
  const times=m.demo?{[m.interval]:intervalNames[m.interval]}:intervalNames;
  const list=m.demo?['ETH','BTC']:assets;
  return `<div class="market-controls between wrap">
    <div class="row wrap">
      <div class="row asset-select">${coin(m.asset,true)}<select aria-label="Activo de mercado" id="asset">${options(Object.fromEntries(list.map(a=>[a,a+'/USDT'])),m.asset)}</select></div>
      <select aria-label="Temporalidad" id="interval" ${m.demo?'disabled':''}>${options(times,m.interval)}</select>
      <input id="marketDate" type="date" aria-label="Fecha de apertura UTC" value="${m.date}" min="${min}" max="${max}">
      <input id="marketTime" type="time" aria-label="Hora de apertura UTC" value="${m.stamp==null?'00:00':time(m.stamp)}" step="${intervalMs(m.interval)/1000}" ${m.interval==='1d'?'disabled':''}>
      <span class="label">UTC</span>
    </div>
    <div class="row wrap">${btn('Capas','layers','layers')}${choices({inspect:'Inspección',causal:'Replay causal'},m.causal?'causal':'inspect','marketMode','Modo del gráfico')}</div>
  </div>`;
}
function replayControls(m) {
  return `<div class="replay-bar between wrap">
    <div class="row">${ibtn('Reiniciar reproducción','replayReset','restart')}
    ${btn('Reproducir','replayToggle','play','primary','id="playToggle"')}
    ${ibtn('Avanzar una vela','replayNext','step','id="replayNext"')}
    <select id="speed" title="Velocidad" aria-label="Velocidad de reproducción">${options({'0.5':'0,5×',1:'1×',2:'2×',4:'4×'},m.speed)}</select></div>
    <span id="replayCut" class="label" role="status">Velas posteriores ocultas</span>
  </div>`;
}
function marketTemplate(m) {
  const subtitle= m.demo?'Solo precios y volumen ficticios.':advanced()?'Contratos perpetuos USDⓈ-M · Aperturas en UTC · Lectura descriptiva.':'Explorá el precio con '+term('Vela','velas')+' históricas. Cada una resume un período.';
  return `${heading('Mercado',subtitle,choices({historic:'Histórico',demo:'Ejemplo'},m.demo?'demo':'historic','marketSource','Fuente')+link('Monitor en vivo','live','live'))}
   <section class="panel market-panel">
     ${marketControls(m)}
     <div id="marketResult"></div>
     ${m.causal?replayControls(m):''}
   </section>
   <div id="marketNotes"></div>`;
}
function setMarketLoading(m) {
  marketChart?.destroy();
  marketChart=null;
  $('#marketResult').innerHTML=loading('Leyendo velas y comprobando el origen…');
  $('#marketNotes').innerHTML='';
  if(m.causal) updatePlay(m);
}
function inspectBar(m,bar,index,first,last) {
  const title=when(bar.t);
  if (!$('#oStamp')) return;
  $('#oStamp').textContent=title;
  for(const key of ['o','h','l','c']) $('#oh'+key).textContent=price(bar[key]);
  $('#ohc').className=signClass(bar.c-bar.o);
  $('#rangeText').textContent=`${num(last-first+1,0)} velas · ${day(m.data.bars[first].t,false)} a ${day(m.data.bars[last].t)}`;
  for (const k of ['ema','vwap']) if($('#oh'+k)) $('#oh'+k).textContent=price(bar[k]);
  if ($('#oiStamp')) $('#oiStamp').textContent = isNum(bar.oi_at)?when(bar.oi_at):'Sin observación';
  if ($('#payStamp')) $('#payStamp').textContent = isNum(bar.paid_at)?when(bar.paid_at):'Sin pago en esta vela';
}
function renderMarketChart(m) {
  marketChart?.destroy();
  const d=m.data;
  const overlay=m.layers.filter(k=>['vwap','ema'].includes(k) && d.bars.some(row=>isNum(row[k])));
  const extra=m.layers.filter(k=>!['vwap','ema'].includes(k) && d.bars.some(row=>isNum(row[k]))).length;
  const stamp=m.demo?synthetic():tag('Histórico');
  const result=$('#marketResult');
  if (!$('#candles')) {
    result.innerHTML=`<div class="candle-meta between wrap">
      <div class="row wrap">${stamp}<b id="oStamp"></b>
        ${['Apertura','Máx.','Mín.','Cierre'].map((v,i)=>marketLegend(v,'oh'+'ohlc'[i])).join('')}
        ${overlay.map(k=>marketLegend(layerNames[k],'oh'+k)).join('')}</div>
      <div class="row tools">
        ${ibtn('Desplazar hacia atrás','backChart','left')}
        ${ibtn('Desplazar hacia adelante','forwardChart','right')}
        ${ibtn('Alejar','zoomOut','minus')}
        ${ibtn('Acercar','zoomIn','plus')}
        ${ibtn('Mostrar toda la ventana','fitChart','reset')}
        ${ibtn('Ampliar o restaurar gráfico','expandChart','expand')}
      </div>
    </div>
    <div class="canvas-wrap candle-area"><canvas tabindex="0" id="candles" aria-label="Velas de ${m.asset}. Usá las flechas para inspeccionar, más o menos para el zoom."></canvas></div>
    <div class="chart-foot between wrap"><span id="rangeText"></span><span>${esc(d.source)} · USDT</span></div>`;
  }
  $('.candle-area').style.setProperty('--panes',extra);
  marketChart=candleChart($('#candles'),{data:d,count:m.count,causal:m.causal,layers:m.layers,
      inspect:(...args)=>inspectBar(m,...args),zoomed:n=>m.count=n,
      pick:bar=>{m.stamp=bar.t;m.date=dateKey(bar.t);syncDate(m);},
  });
  const display=m.layers.map(k=>[k,d.bars.some(row=>isNum(row[k]))]);
  const unavailable=display.filter(([,ok])=>!ok).map(([k])=>layerNames[k]);
  const msg=m.causal?'Solo ves velas cerradas hasta el corte. El reloj indica la apertura de cada vela.':'Rueda para acercar, arrastrá para recorrer y hacé clic en una vela para iniciar el replay desde ahí.';
  const startHelp=m.autoStart?'El replay comienza antes de la última vela disponible. ':'';
  $('#marketNotes').innerHTML=`<div class="stack">${note(startHelp+msg+' Los indicadores describen el pasado.')}
     ${unavailable.length?note(esc(unavailable.join(', '))+' sin datos en esta ventana. Consultá Capas.','info','warn'):''}
     ${d.bars.some(r=>r.gap)?note(esc(d.notes.gap),'info','warn'):''}
     ${advanced()?`<div class="panel inset stack">
       <h3>Lectura del gráfico</h3>
       <div class="form-grid">${display.map(([k])=>`<div><b>${layerNames[k]}</b><p>${esc(d.notes[k])}</p></div>`).join('')}</div>
       <div class="row wrap">${m.layers.includes('oi')?marketLegend('Observación OI','oiStamp'):''}${m.layers.includes('funding')?marketLegend('Pago','payStamp'):''}</div>
       <p>${d.bars.length} velas en memoria de la vista · ${esc(d.notes.gap||d.notes.demo)}</p>
     </div>`:''}</div>`;
  if(m.causal) updatePlay(m);
}
function syncDate(m) {
  $('#marketDate').value=m.date;
  $('#marketTime').value=m.stamp==null?'00:00':time(m.stamp);
}
function stopReplay(m) {
  clearTimeout(m.timer);
  m.playing=false;
  if(m===marketState && $('#playToggle')) updatePlay(m);
}
function updatePlay(m) {
  const playing=m.playing;
  const bar=m.data?.bars.at(-1);
  const end=m.data && m.data.next_ms==null;
  $('#playToggle').innerHTML=playing?icon('pause')+'Pausar':icon('play')+'Reproducir';
  $('#playToggle').disabled=!playing && (m.busy || !m.data || end);
  $('#replayNext').disabled=m.busy || !m.data || playing || end;
  $('#replayCut').textContent=bar?`${end?'Fin de los datos':'Hasta la vela de'} · ${when(bar.t)} · Futuro oculto`:'Futuro oculto';
}
function schedule(m) {
  clearTimeout(m.timer);
  if (m.playing && !m.busy) m.timer=setTimeout(()=>stepReplay(m),1000/m.speed);
}
async function stepReplay(m) {
  if(m.busy || m.data?.next_ms==null || view!=='market' || marketState!==m) return;
  const stamp=m.data.next_ms;
  m.stamp=stamp;m.date=dateKey(stamp);
  await fetchMarket(m,true);
}
async function fetchMarket(m,advance=false) {
  const request=++m.request;
  const id=epoch;
  m.busy=true;
  if(advance) updatePlay(m);
  else {stopReplay(m);m.data=null;setMarketLoading(m);}
  try {
    const d=await api('market',{asset:m.asset,interval:m.interval,date:m.date,timestamp_ms:m.stamp,causal:m.causal,demo:m.demo});
    if(id!==epoch||request!==m.request) return;
    m.data=d;m.stamp=d.bars[d.index].t;
    m.date=dateKey(m.stamp);
    m.busy=false;
    if(!d.next_ms) stopReplay(m);
    syncDate(m);
    renderMarketChart(m);
    schedule(m);
  } catch(e) {
    if(id!==epoch || request!==m.request) return;
    m.busy=false;m.data=null;stopReplay(m);
    marketChart?.destroy();
    $('#marketResult').innerHTML=empty('Sin velas para esta selección',esc(e.message),link('Localizar datos','data','folder')+btn('Abrir ejemplo','demoMarket','lab'),'market');
    $('#marketNotes').innerHTML=note('Probá otra fecha entre '+marketRange(m).map(t=>day(t)).join(' y ')+'.');
  }
}
