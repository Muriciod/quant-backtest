function aiPanel(s) {
  let root=$('#agentPanel');
  if(!root) {
    $('#agentContent').innerHTML=`<div id="agentPanel">
      <div class="agent-split">
        <section class="panel agent-plot">
          <div class="agent-chart-head between wrap">
            <div class="row wrap"><div id="aiPair" class="row"></div><strong id="aiPrice"></strong><small id="aiChange"></small></div>
            <div class="row tools">
              <select id="agentInterval" aria-label="Temporalidad del gráfico">${options(intervalNames,ai.interval)}</select>
              ${ibtn('Indicadores del gráfico','agentLayers','layers')}
              ${ibtn('Alejar','agentLess','minus')}${ibtn('Acercar','agentMore','plus')}
              ${ibtn('Ajustar al último cierre','agentFit','reset')}
            </div>
          </div>
          <div id="aiQuote" class="row wrap"></div>
          <div class="canvas-wrap" id="aiCanvas"><canvas tabindex="0" id="agentChart" aria-label="Velas sintéticas. Explorá con las flechas y usá más o menos para el zoom."></canvas></div>
          <div class="between wrap agent-legend"><div id="aiLevels" class="row wrap"></div>
            ${btn('Análisis','agentContext','market','text')}</div>
        </section>
        <section class="panel ai-feed">
          <div class="between"><h2>Actividad del agente</h2>
             <span id="aiUpdated" class="label"></span>${btn('Ver recientes','agentLatest','reset','text','id="aiLatest" hidden')}</div>
          <div id="agentFeed"></div>
          <div id="aiWhy"></div>
        </section>
      </div>
      <div class="between wrap agent-markets-head"><h2>Mercados simulados</h2><span id="aiNotice" role="status"></span>
       <div class="row"><small id="aiScope"></small>${btn('Ver indicadores','allMarkets','table','text')}</div></div>
      <div class="agent-markets">${assets.map(a=>`<button data-do="agentAsset" data-value="${a}" type="button" aria-label="Ver ${a} en el gráfico"></button>`).join('')}</div>
    </div>`;
    root=$('#agentPanel');
    $('#aiCanvas').addEventListener('pointerdown',()=>{ai.auto=false;});
    $('#agentInterval').onchange=e=>{ai.interval=e.target.value;aiRefresh(true);};
  }
  root.dataset.active=String(s.state==='running');
  root.dataset.positions=s.positions?.length||0;
  root.dataset.seq=s.seq;
  const a=ai.asset, ctx=s.contexts[a], v=ctx.values;
  $('#aiPair').innerHTML=coin(a,true)+`<h2>${a}<span>/USDT</span></h2>`;
  const amount=$('#aiPrice');
  const previous=amount.textContent;
  amount.textContent=price(v.price);
  if(previous && previous!==amount.textContent) aiFlash(amount);
  $('#aiChange').className=signClass(v.change);
  $('#aiChange').textContent=aiChange(v.change)+' · 1 min';
  const open=s.positions?.find(p=>p.asset===a);
  const layers=ai.interval==='1m'?ai.layers:ai.layers.filter(k=>k==='v');
  const any=!!s.bars.length;
  const data={bars:s.bars,index:s.bars.length-1,step_ms:aiSteps[ai.interval]*60000};
  const config={data,causal:true,layers,markers:s.markers,levels:aiLevels(open,s.time),
    zoomed:()=>{ai.auto=false;},
    inspect:r=>{
      const el=$('#aiQuote');
      if(el) el.innerHTML=`<span>Vela de ${day(r.t,false)} · ${time(r.t)} UTC</span>${[['A','o'],['Máx','h'],['Mín','l'],['C','c']].map(([n,k])=>`<span>${n} <b>${price(r[k])}</b></span>`).join('')}`;
    }};
  if(!any) {
    aiDestroy();
    $('#aiQuote').textContent='Intervalo en formación';
    $('#aiCanvas').innerHTML=empty('Esperando el primer cierre',`Se completaron ${ctx.frames[ai.interval].pending} de ${aiSteps[ai.interval]} minutos. Podés volver al gráfico de 1 min.`,btn('Ver 1 min','agentMinute','clock'),'clock');
  } else if(!ai.chart) {
    if(!$('#agentChart')) $('#aiCanvas').innerHTML='<canvas tabindex="0" id="agentChart" aria-label="Precios sintéticos por vela"></canvas>';
    ai.chart=candleChart($('#agentChart'),config);
    ai.graphs.push(ai.chart);
  } else ai.chart.update(config);
  const meta=ai.interval==='1m'?layers.map(l=>`<span class="ai-key k-${l}">${layerNames[l]}</span>`).join(''):'Solo velas cerradas';
  $('#aiLevels').innerHTML=open?`<b class="accent">${aiSide(open.side)} · ${price(open.entry)}</b>
    <span class="negative">Stop ${price(open.stop)}</span><span class="positive">Objetivo ${price(open.target)}</span>`:
    `${meta} <span class="ai-key entry">Entrada</span><span class="ai-key exit">Salida</span>`;
  aiFeed(s);
  $('#aiScope').textContent=s.state==='idle'?'Vista previa · 72 cierres':`Cierre de ${when(s.time)}`;
  for(const b of $$('.agent-markets button')) {
    const asset=b.dataset.value, values=s.contexts[asset].values;
    const pos=s.positions?.find(p=>p.asset===asset);
    const event=s.events?.find(e=>e.asset===asset);
    const label=pos?`${aiSide(pos.side)} · ${signed(pos.net)}`:
      s.state==='idle'?'Vista previa':s.state==='stopped'?'Detenido':s.pending?.includes(asset)?'En espera de apertura':
      event?aiLabels[event.action]:'Preparado';
    b.setAttribute('aria-pressed',String(a===asset));
    b.innerHTML=`<span class="between"><span class="row">${coin(asset,true)}<b>${asset}</b></span>
      <span class="${signClass(values.change)}">${aiChange(values.change)}</span></span>
      <span class="between"><strong>${price(values.price)}</strong><span class="${signClass(s.sparks[asset].at(-1)-s.sparks[asset][0])}">${spark(s.sparks[asset])}</span></span>
      <span class="between"><small class="${pos?signClass(pos.net):''}">${label}</small>${icon('right',14)}</span>`;
  }
}
function aiLevels(pos,end) {
  if(!pos) return [];
  return [['entry','blue'],['stop','sell'],['target','buy']].map(([k,color])=>({
    price:pos[k],start:pos.opened,end,color
  }));
}
function aiFlash(el) {
  el.classList.remove('received');
  requestAnimationFrame(()=>{if(el.isConnected) el.classList.add('received');});
}
const aiReason = e=>e.phase==='start'?'Inicio':e.phase==='stop'?'Fin de sesión':e.phase==='fill'?
  'Entrada · '+aiLabels[e.action]:e.phase==='signal'&&e.action.startsWith('ENTER')?'Propuesta · '+aiLabels[e.action]:aiLabels[e.action];
const aiRef=(e)=>`data-seq="${e.seq}" data-index="${e.index}"`;
function aiFeed(s) {
  const feed=$('#agentFeed');
  const why=$('#aiWhy');
  if(s.state==='idle') {
    $('#aiUpdated').textContent='Sin iniciar';
    feed.innerHTML=`<div class="ai-first">
      <h3>Todo listo para la demostración</h3>
      <p>Al iniciar, el agente analiza cinco mercados ficticios. Puede esperar, abrir posiciones o rechazarlas por riesgo y costos.</p>
      <label class="field">Motor de decisión<select id="quickModel">${options(ai.setup.models,s.config.model)}</select></label>
      <div class="form-grid"><label class="field">Escenario<select id="quickScenario">${options(aiScenarios,s.config.scenario)}</select></label>
      <label class="field">Velocidad<select id="quickSpeed">${options(aiSpeeds,s.config.speed)}</select></label></div>
      </div>`;
    for(const [id,key] of [['quickModel','model'],['quickScenario','scenario'],['quickSpeed','speed']])
      $('#'+id).onchange=e=>{ai.config={...ai.config,[key]:key==='speed'?+e.target.value:e.target.value};aiRefresh(true);};
    why.innerHTML=btn('Cómo toma decisiones','agentGuide','help','text');
    return;
  }
  const events=s.events;
  const stamp=$('#aiUpdated'), latest=$('#aiLatest');
  const reading=feed.matches(':focus-within')||feed.scrollTop>6;
  stamp.hidden=reading;
  latest.hidden=!reading;
  if(reading) return;
  stamp.textContent=time(s.time)+' UTC';
  if(s.state==='running') aiFlash(stamp);
  const last=events.find(e=>e.action==='REJECT'||e.action==='EXIT'||e.phase==='fill'||e.action.startsWith('ENTER'));
  const target=last&&events[0].seq-last.seq<=1?last:events[0];
  const rows=events.slice(0,25);
  const seen=Number(feed.dataset.seq||-1);
  feed.dataset.seq=s.seq;
  feed.innerHTML=rows.map(e=>`<button class="ai-event ${e.action} ${e.seq>seen?'fresh':''}" data-do="agentWhy" ${aiRef(e)}>
     <span class="ai-dot"></span><span class="fill"><span class="between"><b>${e.asset?e.asset+' · ':''}${aiReason(e)}</b><small>${time(e.time)}</small></span>
     <span>${esc(e.reason)}${isNum(e.net)?' '+signed(e.net)+' USDT.':''}</span></span></button>`).join('');
  if(target&&!why.matches(':focus-within')) why.innerHTML=btn('¿Por qué tomó esta decisión?','agentWhy','info','text',
    aiRef(target)+` title="${target.asset||'Sesión'} · ${aiReason(target)} · ${time(target.time)} UTC"`);
}
actions.agentLatest=()=>{
  $('#agentFeed').scrollTop=0;
  aiFeed(ai.data);
  $('#aiUpdated').tabIndex=-1;
  $('#aiUpdated').focus({preventScroll:true});
};
actions.agentAsset=(_,asset)=>{ai.asset=asset;ai.auto=false;aiRefresh(true);};
actions.agentMinute=()=>{ai.interval='1m';aiRefresh(true);};
actions.agentLess=()=>ai.chart?.zoom(1.25);
actions.agentMore=()=>ai.chart?.zoom(.8);
actions.agentFit=()=>ai.chart?.fit();
actions.agentLayers=()=>{
  const fields={ema:'EMA 20 · media de cierres',vwap:'VWAP · precio típico de la sesión UTC',v:'Volumen por vela'};
  dialog('Indicadores del gráfico',`<p>La EMA y el VWAP se calculan en el intervalo de un minuto.</p>
    <div class="layer-list">${Object.entries(fields).map(([k,v])=>`<label class="layer-choice"><input type="checkbox" name="agentLayer" value="${k}" ${ai.layers.includes(k)?'checked':''} ${ai.interval!=='1m'&&k!=='v'?'disabled':''}>${v}</label>`).join('')}</div>`,
    '',btn('Aplicar','agentApplyLayers','check','primary'));
};
actions.agentApplyLayers=()=>{
  ai.layers=$$('[name=agentLayer]:checked').map(e=>e.value);
  closeDialog();aiPanel(ai.data);
};
