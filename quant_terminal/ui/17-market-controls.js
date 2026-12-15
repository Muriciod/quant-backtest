function resetPoint(m, stamp=null) {
  stopReplay(m);
  m.autoStart=false;
  m.stamp=stamp;
  m.home=stamp;
  if(isNum(stamp)) m.date=dateKey(stamp);
  m.homeDay=m.date;
}
function mountMarket(m) {
  const el=$('#page');
  el.innerHTML=marketTemplate(m);
  $('#interval').onchange=e=>{
    m.interval=e.target.value;
    const [lo,hi]=marketRange(m);
    if(m.date<lo||m.date>hi) m.date=m.causal?lo:hi;
    const t=m.stamp!=null && dateKey(m.stamp)===m.date?m.stamp:Date.parse(m.date+'T00:00Z');
    const step=intervalMs(m.interval);
    resetPoint(m,Math.floor(t/step)*step);
    mountMarket(m);
  };
  $('#asset').onchange=e=>{
    m.asset=e.target.value;
    if(m.demo) {
      m.interval=m.asset==='BTC'?'1d':'1h';
      m.date='2024-01-01';
    }
    resetPoint(m,m.demo?null:m.stamp);
    mountMarket(m);
  };
  function dateChanged() {
    const date=$('#marketDate').value;
    const hour=$('#marketTime').value;
    if(!date || !hour) return;
    const stamp=Date.parse(date+'T'+hour+'Z');
    const step=intervalMs(m.interval);
    m.date=date;
    if(!isNum(stamp)) {toast('Fecha u hora inválida.',true);return;}
    if(stamp%step) toast('Se seleccionó la apertura de la vela que incluye esa hora.');
    resetPoint(m,Math.floor(stamp/step)*step);
    fetchMarket(m);
  }
  $('#marketDate').onchange=dateChanged;
  $('#marketTime').onchange=dateChanged;
  if(m.causal) $('#speed').onchange=e=>{m.speed=Number(e.target.value);schedule(m);};
  fetchMarket(m);
}
pages.market=(el,extra)=>{
  initMarket(extra);
  const m=marketState;
  if(!Number.isFinite(m.request)) m.request=0;
  release=()=>{stopReplay(m);marketChart?.destroy();marketChart=null;};
  repaint=()=>marketChart?.paint();
  mountMarket(m);
};
actions.marketSource=(_,v)=>{
  const m=marketState;
  if(m.demo!==(v==='demo')) navigate('market',{asset:m.asset,demo:v==='demo',causal:m.causal});
};
actions.marketMode=(_,v)=>{
  const m=marketState;
  if((v==='causal')===m.causal) return;
  const stamp=m.stamp;
  m.causal=v==='causal';
  if(m.causal && m.data && stamp===m.data.bars.at(-1)?.t && !m.data.next_ms) {
    const earlier=m.data.bars[Math.max(0,m.data.index-48)];
    resetPoint(m,earlier.t);
    m.autoStart=true;
  } else resetPoint(m,stamp);
  mountMarket(m);
};
actions.zoomIn=()=>marketChart?.zoom(.8);
actions.zoomOut=()=>marketChart?.zoom(1.25);
actions.fitChart=()=>marketChart?.fit();
actions.backChart=()=>marketChart?.shift(-1);
actions.forwardChart=()=>marketChart?.shift(1);
actions.expandChart = b=>{
  const full=document.body.classList.toggle('fullscreen');
  b.innerHTML=icon(full?'shrink':'expand');
  main.scrollTop=0;
};
actions.replayReset=()=>{
  const m=marketState;
  m.date=m.homeDay;
  m.stamp=m.home;
  syncDate(m);
  fetchMarket(m);
};
actions.replayNext=()=>stepReplay(marketState);
actions.replayToggle=()=>{
  const m=marketState;
  if(m.playing) stopReplay(m);
  else {m.playing=true;updatePlay(m);schedule(m);}
};
function layerOptions(list,d) {
  return Object.keys(layerNames).map(k=>{
    const valid=!d || d.bars.some(r=>isNum(r[k]));
    const reason=!d?'':d.notes[k]||d.notes.demo||'Requiere otra fuente.';
    const msg=!valid && !d.notes.demo && !/oculto|sin |no |requiere/i.test(reason)?'Sin muestras en este tramo. '+reason:reason;
    return `<label class="layer-choice ${!valid?'unavailable':''}">
      <input name="layer" type="checkbox" value="${k}" ${list.includes(k)&&valid?'checked':''} ${valid?'':'disabled'}>
      <span><b>${layerNames[k]}${valid?'':' · No disponible'}</b>${msg?`<small>${esc(msg)}</small>`:''}</span></label>`;
  }).join('');
}
actions.layers=()=>{
  const m=marketState;
  stopReplay(m);
  if(!m.data) return toast('Esperá a que haya velas disponibles.');
  dialog('Capas del gráfico',`<p>Indicadores descriptivos para esta vista. Los valores faltantes se dejan en blanco.</p><div class="layer-list">${layerOptions(m.layers,m.data)}</div>`,'',btn('Cancelar','close','','ghost')+btn('Aplicar','applyLayers','check','primary'));
};
actions.applyLayers=()=>{
  const m=marketState;
  m.layers=$$('input[name=layer]:checked',modal).map(x=>x.value);
  closeDialog();
  $('#marketResult').replaceChildren();
  renderMarketChart(m);
};
