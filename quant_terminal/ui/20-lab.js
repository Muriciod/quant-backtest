const paramNames={period:'Período',fast:'Media rápida',slow:'Media lenta',signal:'Señal',entry:'Entrada',exit:'Salida',deviations:'Desviaciones',lower:'Nivel inferior',upper:'Nivel superior',threshold:'Umbral (fracción)'};
const defaultLab = dataset=>({dataset, strategy:dataset==='ETH'?'ema_crossover':'buy_and_hold',capital:'10000',position:'5000',entry:'10',exit:'12',slippage:'5',params:{}});
let lab = defaultLab('ETH'), labResult, labCurve, labTab='equity', labBusy=false;
function numberField(name,label,value,step='any',min=0) {
  return `<label class="field"><span>${label}</span><input type="number" name="${name}" min="${min}" step="${step}" required value="${esc(value)}"></label>`;
}
function strategyFields() {
  const params=state.strategies[lab.strategy];
  const value=lab.params;
  return Object.entries(params).map(([k,d])=>numberField(k,paramNames[k],value[k]??d,['deviations','threshold','lower','upper'].includes(k)?'any':'1',k==='threshold'?-1:0)).join('');
}
function showLabForm() {
  const dataset=lab.dataset;
  const isEth=dataset==='ETH';
  const description=strategies[lab.strategy];
  const form=$('#labForm');
  const params=strategyFields();
  form.innerHTML=`<div class="between"><h2>Simulación</h2>${ibtn('Restaurar ejemplo','labDefault','restart')}</div>
    <div class="stack lab-inputs">
    ${advanced()?`<label class="field">Datos, activo y temporalidad<select name="dataset">${options({ETH:'ETH/USDT · 1 hora · 105 velas',BTC:'BTC/USDT · 1 día · 8 velas'},dataset)}</select></label>
      <label class="field">Regla disponible<select name="strategy">${options(Object.fromEntries(Object.entries(strategies).map(([k,v])=>[k,v[0]])),lab.strategy)}</select></label>`:
      `<div class="field">Elegí un ejemplo${choices({ETH:coin('ETH',true)+' ETH · 1 h',BTC:coin('BTC',true)+' BTC · 1 d'},dataset,'labDemo','Ejemplo sintético','example-select')}</div>`}
    <div class="lab-explanation">${advanced()?'':`<h3>${description[0]}</h3>`}<p>${description[1]}</p></div>
    <div class="form-grid">${numberField('capital','Capital virtual',lab.capital,'.01',.01)}${numberField('position','Posición',lab.position,'.01',.01)}</div>
    <small>${isEth?'105 velas horarias de ETH':'8 velas diarias de BTC'} · Importes en USDT ficticios</small>
    ${advanced()?`<h3>Costos en ${term('Punto básico','puntos básicos')}</h3>
      <div class="form-grid">${numberField('entry','Comisión al entrar',lab.entry)}${numberField('exit','Comisión al salir',lab.exit)}
      ${numberField('slippage',term('Slippage','Deslizamiento'),lab.slippage)}</div>
      ${params?`<h3>Parámetros de la regla</h3><div class="form-grid" id="params">${params}</div>`:''}`:
      `<p class="small">El ejercicio incluye comisiones y ${term('Slippage','deslizamiento')}. Podés modificarlos en modo avanzado.</p>`}
    </div>
    <div id="labError" role="alert"></div>
    <button type="submit" id="runDemo" class="btn primary" ${labBusy?'disabled':''}>${icon('play')}Simular con estos datos</button>`;
  form.onchange=e=>{
    if(e.target.name==='dataset') return setDemo(e.target.value);
    if(e.target.name==='strategy') {
      lab.strategy=e.target.value;
      lab.params={};
      clearResult();
      showLabForm();
    }
  };
  form.oninput=e=>{
    const input=e.target;
    if(input.tagName==='INPUT') {
      if(input.closest('#params')) lab.params[input.name]=input.value;
      else lab[input.name]=input.value;
      clearResult();
    }
  };
  form.onsubmit=runDemo;
}
function setDemo(asset) {
  lab=defaultLab(asset);
  clearResult();
  showLabForm();
}
actions.labDemo=(_,asset)=>setDemo(asset);
actions.labDefault=()=>setDemo(lab.dataset);
function clearResult() {
  labResult=null;
  labCurve?.destroy();
  $('#labError').replaceChildren();
  $('#labOutput').innerHTML=`<div class="panel inset lab-ready">
    <div class="row">${icon('lab',27)}<h2>¿Qué pasa al aplicar una regla?</h2></div>
    <ol class="steps">
      <li><b>Elegí un ejemplo</b><p>ETH incluye ${term('Vela','velas')} de una hora. BTC usa una vela por día. Cada archivo tiene una única temporalidad.</p></li>
      <li><b>Definí el capital virtual</b><p>La posición es la parte que se usa en cada entrada. Dejá un margen para los costos.</p></li>
      <li><b>Ejecutá la simulación</b><p>Vas a ver cómo cambió el capital, cuánto cayó desde su máximo y qué parte se destinó a costos.</p></li>
    </ol>${note('Solo se admiten los ejemplos sintéticos incluidos. Los históricos quedan fuera del laboratorio.','verified')}
   </div>`;
}
async function runDemo(e) {
  e.preventDefault();
  if(labBusy) return;
  const el=$('#labForm'), id=epoch;
  labBusy=true;
  labResult=null;
  labCurve?.destroy();
  $('#labError').replaceChildren();
  $('#labOutput').innerHTML=loading('Ejecutando el motor de Quant Backtest…');
  el.inert=true;
  $('#runDemo').setAttribute('aria-busy','true');
  try {
    const result=await api('simulate',lab);
    state.recent=result.recent;
    if (id!==epoch) return;
    labResult=result;
    labTab='equity';
    showResult();
    if(result.warning) toast(result.warning,true);
    if(window.innerWidth<990) $('#labOutput').scrollIntoView({block:'start'});
  } catch(err) {
    if (id!==epoch) return;
    clearResult();
    $('#labError').innerHTML=note(esc(err.message),'info','warn');
  } finally {
    labBusy=false;
    el.inert=false;
    if($('#runDemo')) {
      $('#runDemo').disabled=false;
      $('#runDemo').removeAttribute('aria-busy');
    }
  }
}
function metricTable(entries) {
  const {metrics,reasons}=labResult;
  return `<dl class="stat-list">${entries.map(([k,title,fmt=num])=>`<div><dt>${title}</dt><dd>${isNum(metrics[k])?fmt(metrics[k]):`<span class="muted">Sin dato</span><small>${esc(reasons[k])}</small>`}</dd></div>`).join('')}</dl>`;
}
function tradesTable() {
  const trades=labResult.trades;
  if(!trades.length) return note(labResult.open?'Quedó una posición abierta. Su valor está incluido en el capital final.':'Ninguna operación se cerró en este ejemplo.');
  return `<div class="scroll-table"><table aria-label="Operaciones cerradas">
    <thead><tr><th>Entrada UTC</th><th>Salida UTC</th><th>Precio inicial</th><th>Precio final</th><th>Unidades</th><th>Bruto</th><th>Neto</th></tr></thead>
    <tbody>${trades.map(t=>`<tr><td>${day(t.start,false)} · ${time(t.start)}</td><td>${day(t.end,false)} · ${time(t.end)}</td><td>${price(t.entry)}</td><td>${price(t.exit)}</td><td>${num(t.quantity,6)}</td><td>${signed(t.gross)}</td><td class="${signClass(t.net)}">${signed(t.net)}</td></tr>`).join('')}</tbody>
  </table></div>`;
}
function showResult() {
  const {metrics:m,open,rejected}=labResult;
  const int=n=>num(n,0);
  const counts=m.total_trades===1?'1 operación cerrada':int(m.total_trades)+' operaciones cerradas';
  const direction=m.net_pnl>0?'aumentó':m.net_pnl<0?'disminuyó':'no cambió';
  const explanation=m.net_pnl===0?'El capital no cambió.':`El capital ${direction} ${num(Math.abs(m.net_pnl))} USDT.`;
  const summary=advanced()?`${counts} · ${open?'Posición final abierta':'Sin posición final'} · ${int(rejected)} órdenes rechazadas`:
    `${explanation} Hubo ${counts}. ${open?'La posición abierta sigue incluida en el valor final.':''}`;
  $('#labOutput').innerHTML=`<div class="panel inset stack results-head">
    <div class="between wrap"><div class="row">${coin(lab.dataset,true)}<h2>${strategies[lab.strategy][0]}</h2></div><small>${lab.dataset}/USDT · ${lab.dataset==='ETH'?'1 h':'1 d'}</small></div>
    <div class="metrics">${metric('Capital inicial',num(m.capital_initial))}
      ${metric('Capital final',num(m.capital_final))}
      ${metric('Variación simulada',pc(m.net_return),'',signClass(m.net_return))}
      ${metric(term('Drawdown','Caída máxima'),pc(m.max_drawdown))}</div>
    <div class="between wrap">${choices({equity:'Capital',drawdown:'Caída desde el máximo'},labTab,'curveTab','Gráfico de simulación')}<span id="curveValue" class="label"></span></div>
    <div class="canvas-wrap equity-chart"><canvas id="curve" tabindex="0" aria-label="Capital o caída simulada. Usá las flechas para consultar el recorrido."></canvas></div>
    ${note(esc(summary)+' Los resultados son ficticios y no anticipan ganancias.')}
  </div>
  <div class="form-grid lab-stats"><section class="panel inset"><h2>Resultado en USDT</h2>
    ${metricTable([['gross_pnl',term('PnL','PnL bruto')],['total_fees','Comisiones'],['total_slippage',term('Slippage')],['total_costs','Costos totales'],['net_pnl','PnL neto',signed]])}</section>
    <section class="panel inset"><h2>Operaciones cerradas</h2>
    ${metricTable([['total_trades','Cantidad',int],['win_rate',term('Win Rate',advanced()?'Win Rate':'Porcentaje con ganancia'),pc],['profit_factor',term('Profit Factor')],['expectancy',term('Expectancy',advanced()?'Expectancy':'Resultado medio')]])}</section></div>
  <section class="panel inset stack"><h2>Detalle de operaciones · USDT</h2>${tradesTable()}</section>
  ${advanced()?`<section class="panel inset stack"><h2>Otras métricas del motor</h2>
    ${note('En estos ejemplos breves las razones anualizadas pueden ser extremas. No describen una expectativa real.','info','warn')}
    <div class="form-grid">${metricTable([['cash_final','Efectivo final'],['realized_pnl','PnL realizado'],['unrealized_pnl','PnL no realizado'],['market_exposure','Exposición',pc],['average_win','Ganancia media'],['average_loss','Pérdida media']])}
    ${metricTable([['sharpe','Sharpe'],['sortino','Sortino'],['calmar','Calmar',n=>Math.abs(n)>1e8?n.toExponential(3):num(n)],['longest_win_streak','Racha ganadora',int],['longest_loss_streak','Racha perdedora',int]])}</div></section>`:''}`;
  drawEquity();
}
function drawEquity() {
  labCurve?.destroy();
  const dd=labTab==='drawdown';
  const fmt=dd?pc:num;
  labCurve=trend($('#curve'),labResult.curve,{
    get:r=>dd?(-r.drawdown||0):r.equity, format:n=>fmt(n), color:dd?'sell':'teal',
    baseline:dd?0:labResult.metrics.capital_initial, axis:r=>day(r.t,false)+' '+time(r.t),
    onFocus:r=>$('#curveValue').textContent=`${day(r.t,false)} · ${time(r.t)} UTC · ${dd?pc(-r.drawdown||0):num(r.equity)+' USDT'}`,
  });
}
actions.curveTab=(_,key)=>{
  labTab=key;
  $$('[data-do=curveTab]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.value===key));
  drawEquity();
};
pages.lab=(el,extra)=>{
  if(!advanced() && (lab.strategy!==defaultLab(lab.dataset).strategy || Object.keys(lab.params).length ||
      lab.entry!=='10' || lab.exit!=='12' || lab.slippage!=='5')) {
    lab=defaultLab(lab.dataset);labResult=null;
  }
  el.innerHTML=`${heading('Laboratorio de backtesting','Probá una regla con capital virtual y datos ficticios.',synthetic())}
    <div class="lab-layout"><form id="labForm" class="panel inset stack"></form><div class="stack" id="labOutput"></div></div>`;
  showLabForm();
  if(labResult) showResult(); else clearResult();
  release=()=>labCurve?.destroy();
  repaint=()=>labCurve?.paint();
};
