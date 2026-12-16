const aiNames={
  price:'Precio',change:'Variación · 1 min',volume:'Volumen',volatility:'Volatilidad · 20 min',
  spread:'Spread',liquidity:'Capacidad simulada',trend:'Tendencia',upper:'Techo · 20 velas',lower:'Piso · 20 velas',
  ema:'EMA 20',vwap:'VWAP',atr:'ATR 14',relative:'Volumen relativo · 20 min',momentum:'Variación · 3 min',
  displacement:'Cierre menos apertura',pivot_high:'Máximo confirmado',pivot_low:'Mínimo confirmado',
  structure:'Estructura',breakout:'Ruptura',buy:'Compras agresoras',sell:'Ventas agresoras',
  delta:'Delta',cvd:'CVD',pressure:'Presión agresora',poc:'POC',bid:'Mejor compra',ask:'Mejor venta',
  bid_depth:'Compras a 10 pb',ask_depth:'Ventas a 10 pb',obi:'OBI',bid_peak:'Concentración compradora',
  ask_peak:'Concentración vendedora',oi:'Open Interest',mark:'Precio de marca',funding:'Tasa de funding'
};
const aiQuality={ok:'Válido',missing:'Sin dato',unsupported:'Sin cobertura',offline:'Sin conexión',stale:'Atrasado',
  clock:'Reloj sin verificar',desync:'Desincronizado',incomplete:'Incompleto'};
const aiTerm=k=>glossary[aiNames[k]]?term(aiNames[k]):aiNames[k];
function aiFeature(key,n) {
  if(n==null) return '—';
  if(!isNum(n)) return esc(n);
  if(key==='funding') return pc(n,5);
  const unit=ai.setup.units[key];
  if(unit==='USDT') return price(n);
  if(unit==='base') return num(n,5);
  return num(n,unit==='ratio'?4:3);
}
function aiFeatures(ctx) {
  const observer=!!ctx.features;
  const head=['Variable','Valor','Unidad','Estado'];
  if(observer) head.push('Fuente','Hora UTC','Disponible');
  const keys=Object.keys(observer?ctx.features:ctx.values);
  const rows=keys.map(k=>{
    const v=observer?ctx.features[k]:{value:ctx.values[k],unit:ai.setup.units[k],quality:ctx.values[k]==null?'missing':ctx.quality};
    const unit=v.unit==='base'?ctx.asset:v.unit==='tasa'?'%':v.unit;
    const stamps=observer?`<td>${esc(v.source)}</td><td>${time(v.time,true)}</td><td>${time(v.available,true)}</td>`:'';
    return `<tr><td>${aiTerm(k)}</td><td>${aiFeature(k,v.value)}</td><td>${esc(unit)}</td>
      <td>${aiQuality[v.quality]}</td>${stamps}</tr>`;
  }).join('');
  return `<p>${observer?'Datos públicos del monitor':'Fuente sintética'} · ${ctx.asset}/USDT · ${when(ctx.time)}</p>
    ${observer?'':`<p class="small">Todos los valores válidos estuvieron disponibles en el cierre indicado. El volumen se expresa en ${ctx.asset}. El spread se mide en ${term('Punto básico','puntos básicos')}. No se genera libro L2 ni flujo de órdenes.</p>`}
    ${aiTable(head,rows)}`;
}
function aiFrames(ctx) {
  const rows=Object.entries(ctx.frames).map(([k,f])=>{
    const r=f.confirmed;
    const columns=r?`<td>${aiStamp(r.t+aiSteps[k]*60000)}</td><td>${price(r.h)}</td><td>${price(r.l)}</td><td>${price(r.c)}</td>`:
      '<td colspan="4" class="muted">Todavía no cerró la primera vela</td>';
    return `<tr><td>${intervalNames[k]}</td>${columns}<td>${f.pending} / ${aiSteps[k]} min</td></tr>`;
  }).join('');
  return aiTable(['Escala','Cierre UTC','Máximo','Mínimo','Precio final','Siguiente vela'],rows);
}
actions.agentContext=()=>{
  const c=ai.data.contexts[ai.asset], v=c.values;
  dialog(`Análisis de ${c.asset}/USDT`,`<div class="stack ai-data">
    <div class="between wrap">${synthetic()}<span class="label">Corte fijo · ${when(c.time)}</span></div>
    <div class="ai-stat-grid">
      ${metric('Tendencia',esc(v.trend))}${metric(term('EMA','EMA 20'),price(v.ema))}
      ${metric(term('VWAP'),price(v.vwap))}${metric(term('ATR','ATR 14'),price(v.atr))}
      ${metric('Piso anterior',price(v.lower))}${metric('Techo anterior',price(v.upper))}
      ${metric('Volumen relativo',num(v.relative)+' ×')}${metric('Cambio en 3 min',aiChange(v.momentum))}
    </div>
    <h3>Velas confirmadas</h3>${aiFrames(c)}
    <p class="small">La última columna indica el avance de la vela en formación. Las otras columnas usan solo cierres confirmados. Los indicadores describen el escenario y no garantizan una dirección.</p>
    <details ${advanced()?'open':''}><summary>Variables y disponibilidad</summary>${aiFeatures(c)}</details></div>`,'ai-dialog',
    btn('Volver al panel','close','left','primary'));
};
actions.allMarkets=()=>{
  const s=ai.data;
  const rows=assets.map(a=>{
    const c=s.contexts[a],v=c.values;
    return `<tr><td>${aiAsset(a)}</td><td>${price(v.price)}</td><td class="${signClass(v.change)}">${aiChange(v.change)}</td>
     <td>${num(v.volume,3)}</td><td>${num(v.volatility)}</td><td>${num(v.spread)}</td>
     <td>${num(v.liquidity)}</td><td>${esc(v.trend)}</td><td>${aiQuality[c.quality]}</td></tr>`;
  }).join('');
  dialog('Indicadores por mercado',`<div class="stack ai-data">
    <div class="between wrap">${synthetic()}<span class="label">Último cierre común · ${when(s.time)}</span></div>
    ${aiTable(['Activo','Precio','1 min','Volumen','Volat.','Spread','Liquidez','Tendencia','Datos'],rows)}
    <p>Los precios y la capacidad simulada por orden están en USDT. El volumen está en unidades del activo. Volatilidad y spread se expresan en puntos básicos.</p>
    <p>La volatilidad resume las variaciones de los últimos 20 minutos. La tendencia se basa en rupturas de extremos confirmados.</p>
    ${note('Es una instantánea del panel. El agente solo opera con los datos del escenario sintético.')}
    </div>`,'ai-dialog');
};
function aiEstimate(x) {
  return `<div class="ai-stat-grid">
    ${metric('Entrada estimada',price(x.entry))}${metric(term('Stop'),price(x.stop))}
    ${metric(term('Objetivo'),price(x.target))}${metric('Equilibrio',price(x.break_even))}
    ${metric('Salida al objetivo',price(x.exit))}${metric('Salida al stop',price(x.stop_exit))}
    ${metric('Comisión de entrada',num(x.entry_fee,3))}${metric('Comisión de salida',num(x.exit_fee,3))}
    ${metric(term('Spread'),num(x.spread,3))}${metric(term('Slippage'),num(x.slippage,3))}
    ${metric(term('Funding'),signed(x.funding,3))}${metric('Nominal',num(x.amount))}
    ${metric('Riesgo al stop',num(x.risk))}${metric('Beneficio potencial',signed(x.potential))}
    ${metric('Beneficio / riesgo',num(x.net_rr,2)+' ×')}${metric('Beneficio esperado','Sin estimar')}
    </div>
    <p class="small">Costos de ida y vuelta al objetivo en USDT. Se reserva la financiación a pagar si dura el plazo completo. El beneficio potencial supone llegar al objetivo. No implica que vaya a ocurrir.</p>`;
}
function aiExplanation(d) {
  const {event:e,selected:r,context:c,config:cfg,account:a}=d;
  const p=e.prediction,x=e.estimate, v=c?.values;
  const model=d.model.name;
  const signal=e.phase==='signal'||e.detected;
  let info='',condition='',outcome='';
  if(signal && p) {
    info=`El modelo usó la variación del último minuto (${aiChange(p.inputs.change)}) y de los tres últimos (${aiChange(p.inputs.momentum)}).`;
    condition=`Estimó ${pc(p.probability)} de probabilidad de que el próximo minuto cierre más alto. El umbral para proponer un largo es 65 % o más. Para un corto, 35 % o menos. Esta probabilidad no mide la posibilidad de ganar dinero.`;
  } else if(signal && v) {
    info=`Comparó el cierre de ${price(v.price)} USDT con el rango de las 20 velas anteriores, entre ${price(v.lower)} y ${price(v.upper)} USDT.`;
    condition=`Para proponer una entrada el cierre tiene que quedar fuera del rango. Un cierre por encima propone un largo y uno por debajo, un corto.`;
  } else if(e.phase==='manage' || e.phase==='funding') {
    info=`Revisó la posición virtual ${esc(e.trade)} al cierre de ${price(v.price)} USDT. Sigue las protecciones fijadas al entrar y un plazo máximo de ${cfg.duration} min.`;
  } else if(e.phase==='latency') {
    info=`La configuración exige esperar ${cfg.latency} minutos adicionales. En la apertura se revisarán el riesgo, los costos y la liquidez.`;
  }
  if(x) {
    outcome=e.action==='REJECT'?'La propuesta no pasó todos los controles. No se abrió una posición.':
      'Los costos, la liquidez y los límites permitieron preparar una orden virtual. Se necesita otra comprobación en la apertura para ejecutarla.';
  } else if(signal) {
    outcome='Faltó una señal de entrada. No hubo una orden ni costos de ejecución que estimar.';
  }
  return `<div class="stack ai-data">
    <div class="between wrap">${synthetic()}<span class="label">${esc(model)} · v${esc(d.model.version)} · 1 min · ${when(e.time)}</span></div>
    <div class="ai-proof ${e.action}"><strong>${e.asset?e.asset+' · ':''}${aiReason(e)}</strong>
      <p>${esc(e.detected||e.reason)}</p>${e.detected&&e.detected!==e.reason?`<b>${esc(e.reason)}</b>`:''}
      ${outcome?`<p>${outcome}</p>`:''}</div>
    ${info?`<h3>Qué información utilizó</h3><p>${info} ${condition}</p>`:''}
    ${x?`<h3>Riesgo y costos estimados · ${aiSide(x.side)}</h3>
      <p>El tope de riesgo por posición era ${num(a.equity*cfg.risk/100)} USDT (${num(cfg.risk,3)} %). La capacidad simulada al cierre era ${num(v.liquidity)} USDT.</p>
      ${aiEstimate(x)}`:''}
    ${r.seq!==e.seq?`<div class="ai-proof ${r.action}"><b>Registro posterior · ${when(r.time)}</b><p>${esc(r.reason)} ${isNum(r.price)?'Precio de ejecución '+price(r.price)+' USDT.':''} ${isNum(r.net)?'PnL neto '+signed(r.net)+' USDT.':''}</p></div>
      ${r.estimate?`<details><summary>Segunda comprobación en la apertura</summary>${aiEstimate(r.estimate)}</details>`:''}`:''}
    ${c?`<details><summary>Gráfico hasta la decisión</summary>
      <div class="between wrap"><small>Hasta ${when(c.time)} · 1 min</small><small id="signalCursor"></small></div>
      <div class="canvas-wrap" id="signalPlot"></div>
      </details><details ${advanced()?'open':''}><summary>Variables al decidir</summary>${aiFeatures(c)}${aiFrames(c)}</details>`:''}
    <small>Registro #${e.seq}.${e.index}${e.trade?' · '+esc(e.trade):''} · Los valores del contexto terminan en el corte de decisión.</small>
    </div>`;
}
async function aiDetail(b,trade) {
  const id=ai.data.id;
  const d=await api('agent_detail',{id,seq:+b.dataset.seq,index:+b.dataset.index,trade});
  if(view!=='agent'||ai.data.id!==id) return;
  ai.detailChart?.destroy();
  ai.detailChart=null;
  if(!trade) {
    dialog('¿Por qué tomó esta decisión?',aiExplanation(d),'ai-dialog',btn('Entendido','close','','primary'));
    const plot=$('#signalPlot');
    if(plot&&d.bars.length) {
      const section=plot.closest('details');
      section.ontoggle=()=>{
        if(!plot.isConnected) return;
        ai.detailChart?.destroy();
        ai.detailChart=null;
        plot.replaceChildren();
        if(!section.open) return;
        plot.innerHTML='<canvas id="signalChart" tabindex="0" aria-label="Cierres anteriores y vela de la decisión"></canvas>';
        ai.detailChart=candleChart($('#signalChart'),{
          data:{bars:d.bars,index:d.bars.length-1,step_ms:60000},causal:true,layers:['ema','v'],
          inspect:r=>{if($('#signalCursor')) $('#signalCursor').textContent=`Cierre ${time(r.t+60000)} UTC · ${price(r.c)}`;}
        });
        section.scrollIntoView({block:'nearest'});
      };
    }
    return;
  }
  const t=d.trade;
  const title=`${t.asset}/USDT · ${aiSide(t.side)} · ${esc(t.id)}`;
  const markers=[{action:t.side===1?'ENTER_LONG':'ENTER_SHORT',time:t.opened,price:t.entry},
    {action:'EXIT',time:t.closed,price:t.exit}];
  dialog(title,`<div class="stack ai-data">
    <div class="between wrap"><span class="row wrap">${synthetic()}<span>${aiStamp(t.opened)} → ${aiStamp(t.closed)} UTC · ${t.duration} min</span></span>
    <h3>PnL neto ${aiProfit(t.net)} USDT</h3></div>
    <div>
      <div class="between wrap"><div class="row"><span class="ai-key entry">Entrada</span><span class="ai-key exit">Salida</span></div><small id="tradeCursor"></small></div>
      <div class="canvas-wrap"><canvas id="tradeChart" tabindex="0" aria-label="Velas de 1 minuto hasta la salida, con entrada, objetivo y stop"></canvas></div>
    </div>
    ${aiAmounts(t)}
    <p class="ai-motive"><b>Entrada</b> ${esc(t.entry_reason)}</p>
    <p class="ai-motive"><b>Salida</b> ${esc(ai.setup.reasons[t.exit_reason])}</p>
    </div>`,'ai-dialog',btn('¿Por qué tomó esta decisión?','agentWhy','info','',aiRef(d.event))+btn('Listo','close','','primary'));
  ai.detailChart=candleChart($('#tradeChart'),{
    data:{bars:d.bars,index:d.bars.length-1,step_ms:60000},causal:true,layers:['ema','v'],
    markers,levels:aiLevels(t,t.closed),count:d.bars.length,
    inspect:r=>{if($('#tradeCursor')) $('#tradeCursor').textContent=`Cierre ${aiStamp(r.t+60000)} UTC · ${price(r.c)}`;}
  });
}
actions.agentWhy=b=>pending(b,()=>aiDetail(b,false));
actions.tradeDetail=b=>pending(b,()=>aiDetail(b,true));
