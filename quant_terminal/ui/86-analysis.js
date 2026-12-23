const rlCauses={A:'Pérdida antes de costos',B:'El margen bruto no cubre costos',C:'Dependencia de una operación',
  D:'Resultado localizado',E:'Muestra insuficiente',F:'Sensibilidad a parámetros',G:'Deterioro bajo estrés',
  H:'Riesgo excesivo',I:'Fallo de entrenamiento',J:'Datos insuficientes'};
function rlEdge(r,x){
  const e=r.edge,m=x.base,p=m.portfolio;
  if(!e)return '';
  const training=x.training||[];
  return rlPanel('Economic Edge Analyzer',`
    <div class="rl-fields">${[
      ['Expectativa bruta',num(e.gross_expectancy,4)+' USDT'],['Expectativa neta',num(m.expectancy,4)+' USDT'],
      ['Expectativa en R',num(m.r,3)],['Ganancia / pérdida media',num(e.payoff,3)],
      ['Fricción con fondeo',num(e.total_cost,3)+' USDT'],['Costo / bruto absoluto',pc(e.cost_share)],
      ['Diferencia entre tramos',pc(e.dispersion)],['Mayor aporte individual',pc(e.best)],
      ['Puntuación',pc(r.score,4)],['Complejidad',num(e.complexity,0)]
    ].map(([l,v])=>metric(l,v)).join('')}</div>
    <small>R es el riesgo inicial. Incluye cantidad por distancia al stop y la reserva adversa de costos y salto de precio.</small>
    ${e.causes.length?note(e.causes.map(k=>esc(k+' · '+rlCauses[k])).join('<br>'),'info','warn'):''}
    ${r.exclusion?note(esc(r.exclusion),'shield'):''}
    ${e.sensitivity?.length?rlStat('Sensibilidad ATR ×0,9 y ×1,1',e.sensitivity.map(v=>pc(v)).join(' · ')):''}
    ${e.ml_delta!=null?rlStat('Diferencia neta sobre la regla sin modelo',rlRate(e.ml_delta)):''}
    ${p?`<div class="rl-summary">
      ${rlStat('Asignación de saldo',p.policy==='equal'?'Equiponderada':'Inversa a la volatilidad')}
      ${rlStat('Posiciones simultáneas',p.peak_positions)}${rlStat('Pico de margen inicial',pc(p.peak_initial_margin))}
      ${rlStat('Mantenimiento inicial máximo',pc(p.peak_initial_maintenance,4))}
      ${rlStat('Máximo riesgo agregado',pc(p.worst_joint_risk,4))}</div>
      ${rlList(['Contrato','Saldo inicial','Saldo final','Caída','Cierres'],Object.entries(p.accounts).map(([k,v])=>
        [esc(k),num(+v.initial),num(+v.final),pc(v.drawdown),v.count]))}
      <small>Garantías separadas. La caída máxima usa la peor caída de los compartimentos como cota conservadora.</small>`:''}
    ${training.length?`<h3>Viabilidad del entrenamiento</h3>
      <div class="rl-summary">
        ${rlStat('Ajustes válidos / inviables',e.fits_ok+' / '+e.fits_failed)}${rlStat('Predicciones / abstenciones',num(e.predictions,0)+' / '+num(e.abstentions,0))}
        ${rlStat('Señales aceptadas',num(e.accepted,0)+' de '+num(e.opportunities,0))}</div>
      ${rlList(['Contrato','Corte UTC','Filas / mínimo','Tramos','Calentamiento','Purga','Clases − / +','Faltantes','Resultado'],training.map(f=>
        [f.asset,day(f.cutoff),f.samples+' / '+f.minimum,f.segment_samples.join(' + '),f.warmup,f.purge,f.class_counts?.join(' / ')||'—',f.missing,esc(f.reason||'Viable')]))}
      <small>Las filas del último ajuste interior se comprueban antes de elegir, sin utilizar etiquetas exteriores.</small>`:''}`);
}
async function rlDetail(seq){
  rlFrame(loading('Verificando la estrategia y sus operaciones…'));
  const data=await rlApi('detail',{id:rl.sid,...rl.detail});
  if(!rlCurrent(seq))return;
  const {job,row:r,result:x,adjusted,related,comparisons}=data;
  const m=x.base,trades=rl.trades=x.trades;
  rl.operation=job;
  const summary=rlPanel('#'+r.ordinal+' · '+esc(r.name),`
    <div class="row wrap">${tag(rlPeriod(r.phase),rl.summary.source==='historical'?'historical':'demo')}<span>${rlStyle[r.style]} · ${rlStep[r.step]} · ${r.assets.join(', ')} · ${rlSide[r.direction]} · ${rlModel[r.model]} · ${rlRegime[r.regime]}</span></div>
    <div class="metrics">${metric('Neto',pc(m.rate),num(m.net)+' USDT',signClass(m.net))}
    ${metric('Costo adverso',pc(r.stress),'Retorno neto',signClass(r.stress))}
    ${metric('Máxima caída',pc(m.drawdown),'Intrabar conservador')}
    ${metric('Operaciones',num(m.count,0),pc(m.win_rate)+' positivas')}
    ${metric('Resultado',rlVerdict(r),esc(r.candidate&&r.is_control?'También sirve de control':r.control||'Exploración'))}</div>
    ${note(esc(r.reasons.join(' · ')||r.exclusion||'Cumple los filtros económicos de esta etapa. Se requiere confirmación independiente.'),'shield',r.reasons.length?'warn':'')}
    ${r.reasons.includes('muestra insuficiente')?`<small>Se exigen al menos 30 cierres. ${r.phase==='inner'?'En el interior se necesitan 10 por semestre o tramo ficticio. ':''}Cierres en cada mitad del período · ${m.halves.map(h=>num(h.count,0)).join(' y ')}.</small>`:''}
    ${r.indeterminate||r.adverse_indeterminate?note('Ejecuciones inciertas sin negociación verificable · '+r.indeterminate+' en base y '+r.adverse_indeterminate+' en adverso. Se conserva el cálculo, excluido de la selección.','shield','warn'):''}
    <small>${esc(job.why)} · ${num(r.seconds,3)} s de simulación · ${r.profile.leverage}× · ${r.profile.margin==='cross'?'Margen cruzado':'Margen aislado'} · ${r.profile.variable?'Tope de exposición variable':'Tope de exposición fijo'} · ${r.signals.slice(0,12)}</small>`,
    rlGo('results','Volver al explorador','left','sm'));
  const chart=(title,id)=>rlPanel(title,`<canvas class="rl-chart" tabindex="0" id="${id}" aria-label="${title}. Flechas para recorrer, Enter para abrir la operación"></canvas>`,`<small id="${id}Label"></small>`);
  const curves=trades.length?`<div class="rl-plots">${chart('Capital al cierre · USDT','rlEquity')}${chart('Caída entre cierres','rlDrawdown')}</div>`+
    '<small>Las curvas muestran el saldo liquidado al cierre de cada operación. La caída máxima de riesgo incluye el recorrido adverso intravela.</small>':'';
  const stats=rlPanel('Desempeño y riesgo',`<div class="rl-fields">${[
    ['Capital inicial',num(m.initial)],['Capital final',num(m.final)],['Bruto',pc(m.gross_rate)],['Anualizado',pc(m.annualized)],
    ['Expectativa USDT',num(m.expectancy)],['Expectativa R',num(m.r)],['Profit factor',num(m.profit_factor)],['Equilibrios',num(m.break_even,0)],
    ['Sharpe',num(m.sharpe)],['Sortino',num(m.sortino)],['Calmar',num(m.calmar)],['Días bajo máximo',num(m.drawdown_days,0)],
    ['Racha ganadora',m.win_streak],['Racha perdedora',m.loss_streak],['Cierres por día',num(m.per_day,3)],['Tiempo expuesto',pc(m.exposure)],
    ['Exposición media',pc(r.effective_exposure)],['Exposición máxima',pc(r.max_exposure)],
    ['Liquidaciones',m.liquidation],['Pagos de funding',m.payments],['MFE en R de precio',num(m.mfe)],['MAE en R de precio',num(m.mae)],
    ['Mejor / ganancias',pc(m.concentration)],['Neto sin el mejor',pc(m.without_best)],['Ambigüedades',m.ambiguous],['Bloques de 7 días',m.blocks],
    ['Primer tramo · '+num(m.halves[0].count,0)+' cierres',pc(m.halves[0].net)],['Segundo tramo · '+num(m.halves[1].count,0)+' cierres',pc(m.halves[1].net)],['p ajustada',num(adjusted,4)],
    ['Intervalo descriptivo',m.interval?m.interval.map(v=>pc(v)).join(' a '):'Insuficiente']].map(([k,v])=>metric(k,v)).join('')}</div>
    <small>Intervalo percentil del 95 % sobre bloques completos. Bonferroni sobre todos los cargos. Estrategias dependientes y muestra reutilizada. El guion indica métrica inaplicable o sin base suficiente.</small>
    <details><summary>Ventanas efectivas, vetos y ajustes de modelo</summary>
    <div class="stack">${rlList(['Desde, UTC','Hasta exclusivo, UTC'],x.spans.map(([a,b])=>[when(a),when(b)]))}
    ${Object.entries(m.veto).map(([k,v])=>rlStat(esc(k),num(v,0))).join('')}
    ${x.fits.length?rlList(['Activo','Muestra','Etiqueta final','Inicio','Cambio escala','Error','Modelo','Simple','Estado'],x.fits.map(f=>
    [f.asset,f.samples,when(f.last_label*1000),when(f.first_test*1000),num(f.shift),r.model==='ridge'?'MSE':'Brier',
      num(f.mse??f.brier,6),num(f.simple_mse??f.simple_brier,6),esc(f.reason||'Evaluado')])):''}</div></details>`);
  const bars=(group,labels={})=>rlBars(Object.entries(group||{}).map(([k,v])=>[labels[k]||k,v/m.initial,num(v)+' USDT sobre el capital inicial']));
  const costs=rlBars([['Comisiones',-m.fees,'Entrada y salidas'],['Spread',-m.spread,'Integrado en precios'],
    ['Slippage',-m.slippage,'Integrado en precios'],['Funding',m.funding,'Flujo neto'],['Penalidad',-m.penalty,'Liquidaciones']],n=>num(n)+' USDT');
  const range=[-Infinity,-2,-1,0,1,2,Infinity];
  const histogram=rlBars(range.slice(1).map((hi,i)=>{
    const lo=range[i],label=i===0?'Por debajo de −2 R':hi===Infinity?'Desde 2 R':lo+' a '+hi+' R';
    return [label,trades.filter(t=>+t.r>=lo&&+t.r<hi).length,'Incluye el extremo inferior'];
  }),n=>num(n,0));
  const plots=`<div class="rl-plots">${rlPanel('Flujos de costos',costs)}
    ${rlPanel('Distribución de cierres',histogram)}
    ${trades.length?rlPanel('Resultado mensual',bars(m.months))+rlPanel('Resultado anual',bars(m.years))+
      rlPanel('Por activo',bars(m.groups.asset))+rlPanel('Por dirección',bars(m.groups.side,rlSide))+
      rlPanel('Por tendencia',bars(m.groups.regime,rlRegime))+rlPanel('Por volatilidad',bars(m.groups.volatility,rlRegime)):''}</div>
    <small>Cada barra usa como denominador el capital inicial. Se atribuye el resultado al cierre. Pulsá una barra para ver el importe y su base.</small>`;
  const evolution=rlPanel('Evolución de la hipótesis',`<p>${esc(job.rule.hypothesis)}</p><p>${esc(job.rule.rationale)}</p>
    ${r.phase==='outer'?note('Evaluación congelada. El desarrollo y los controles pertenecen al interior.','verified'):
    comparisons.length?rlList(['Padre → hijo','Cambio','Δ neto','A igual frecuencia','A igual exposición','Actividad común','Tiempo hijo'],
      comparisons.map(l=>[`#${l.parent} → #${l.child}`,esc(l.label),rlRate(l.delta),rlRate(l.matched_frequency),rlRate(l.matched_exposure),pc(l.activity_jaccard),num(l.seconds,3)+' s'])):'<small>Sin contrastes vinculados en este presupuesto.</small>'}
    ${comparisons.length?'<small>Δ neto es hijo menos padre. Las comparaciones normalizadas muestran el padre menos el hijo ajustado a igual actividad o exposición. La actividad común mide la coincidencia de días, símbolos y lados de entrada. Son diagnósticos descriptivos.</small>':''}
    ${related.length?rlList(['Relaciones interiores','Motivo','Neto','Decisión'],related.map(q=>[rlInspect(q,'#'+q.ordinal+' · '+q.name),esc(q.control||q.why),rlRate(q.rate),rlVerdict(q)])):''}
    <small class="path">Huella económica · <span class="mono">${esc(r.economic_sha)}</span></small>
    <details><summary>Reglas y parámetros congelados</summary>${rlReview(job.rule)}<pre>${esc(JSON.stringify(job,null,2))}</pre></details>
    ${r.phase==='inner'&&rl.summary.study==='ASD-07'?`<div>${btn('Reproducir interior','rlReplay','restart')}</div>`:''}`);
  rlFrame(summary+rlEdge(r,x)+curves+rlPanel('Operaciones individuales',`<div id="rlTrades" class="stack"></div>`)+stats+plots+evolution);
  rlTradeTable();
  if(trades.length){
    let peak=m.initial;
    const points=[{at:x.window[0],balance:m.initial,drop:0},...trades.map(t=>{
      const balance=+(t.portfolio_capital??t.capital);
      peak=Math.max(peak,balance);return {at:t.exit,balance,drop:balance/peak-1};
    })];
    for(const [id,k,fmt,color] of [['rlEquity','balance',n=>num(n),'teal'],['rlDrawdown','drop',n=>pc(n),'sell']]){
      const label=$('#'+id+'Label');
      rl.charts.push(trend($('#'+id),points,{get:q=>q[k],format:fmt,color,axis:q=>day(q.at,false),
        onFocus:q=>label.textContent=day(q.at,false)+' · '+fmt(q[k]),select:i=>{if(i>0)rlTrade(i-1);}}));
    }
  }
}
function rlTradeTable(){
  const offset=rl.tradeOffset,n=rl.trades.length;
  $('#rlTrades').innerHTML=n?`<div class="between wrap"><small>${num(offset+1,0)}–${num(Math.min(n,offset+40),0)} de ${num(n,0)}</small><div class="row">
    ${btn('Anterior','rlTradePage','left','sm',rlArg(offset-40,offset?'':'disabled'))}${btn('Siguiente','rlTradePage','right','sm',rlArg(offset+40,offset+40<n?'':'disabled'))}</div></div>
    ${rlList(['Operación','Entrada','Salida','Motivo','PnL USDT','R','Gasto','Funding','Exposición'],rl.trades.slice(offset,offset+40).map((t,i)=>[
      btn('#'+(i+1+offset)+' · '+t.asset+' '+rlSide[t.side],'rlTrade','','text',rlArg(offset+i)),when(t.entry),when(t.exit),esc(t.reason),
      num(+t.net),num(+t.r),num(+t.fees + +t.spread + +t.slippage + +t.penalty),num(+t.funding,4),pc(+t.exposure)]))}`:
    note('No hubo cierres en el calendario evaluable. Esta fila se conserva en el informe.','clock');
}
actions.rlTradePage=(_,k)=>{rl.tradeOffset=+k;rlTradeTable();};
function rlTrade(i){
  const t=rl.trades[i], current=rl.summary.study==='ASD-07', j=rl.operation;
  const rule=j.rule[t.side];
  const entry=j.variant==='passive'?'Compra inicial de referencia':Object.entries(rlBlock).filter(([k])=>k!=='invalidation'&&rule[k])
    .map(([k,title])=>title+' · '+rlDescribe(rule[k])).join(' · ');
  dialog(`#${i+1} · ${t.asset} ${rlSide[t.side]}`,`<div class="stack">
    <div class="between wrap"><strong class="${signClass(+t.net)}">${num(+t.net,4)} USDT · ${num(+t.r,3)} R</strong><b>${esc(t.reason)}</b></div>
    ${current?`<div id="rlCandles" class="stack">${loading('Leyendo el tramo de la operación…')}</div>
      <p>${esc(entry)} · ${esc(rlModel[j.model])} · ${esc(rlRegime[j.regime])}</p>`:''}
    <div class="rl-summary">
    ${current?rlStat('Stop inicial · Objetivo',t.initial_stop?num(+t.initial_stop,5)+' · '+num(+t.initial_target,5):'Referencia pasiva'):''}
    ${rlStat('Señal',when(t.signal))+rlStat('Entrada',when(t.entry))+rlStat('Salida',when(t.exit))}
    ${rlStat('Apalancamiento',t.leverage+'×')+rlStat('Exposición efectiva',pc(+t.exposure))+rlStat('Distancia aproximada a liquidación',pc(+t.distance_liq))}
    </div><div class="rl-fields">${Object.entries({qty:'Cantidad',fill:'Precio entrada',nominal:'Nominal',margin:'Margen inicial',mm:'Mantenimiento',risk:'Riesgo USDT',buffer:'Margen libre mínimo',
    gross:'Bruto',net:'Neto',fees:'Comisiones',spread:'Spread',slippage:'Slippage',funding:'Funding',penalty:'Liquidación',capital:'Capital final',mfe:'MFE',mae:'MAE',r:'Neto en R'}).map(([k,label])=>metric(label,num(+t[k],k==='qty'?8:4))).join('')}</div>
    ${rlStat('Tamaño limitado por',esc(t.binding_cap))}
    ${t.indeterminate.length?note('Ejecución incierta por falta de negociación en '+esc(t.indeterminate.join(', '))+'.','shield','warn'):''}
    ${rlList(['Salida','Cantidad','Precio','Disparo previo','Motivo final'],t.exits.map(x=>[when(x.at),num(+x.qty,8),num(+x.fill,4),
      x.trigger?esc(x.trigger)+' · '+num(+x.trigger_level,4)+' · '+when(x.trigger_bar):'—',esc(x.reason)+(x.funding_proxy?' · marca aproximada de pago':'')]))}
    ${t.payments.length?rlList(['Pago UTC','Tasa','Marca aprox.','Flujo USDT'],t.payments.map(p=>[when(p.at),pc(+p.rate,5),num(+p.mark,4),num(+p.cash,6)])):'<small>Sin pagos durante esta posición.</small>'}
    </div>`,'rl-wide');
  if(current)rlTradeChart($('#rlCandles'),t,i);
}
actions.rlTrade=(_,i)=>rlTrade(+i);
actions.rlReplay=()=>dialog('Reproducir el interior',`<p>${rlPeriod('inner')} · Se volverá a calcular solo esta configuración en un diario separado con una carga, sin consultas ni selección exterior. Se cotejará toda la respuesta económica.</p>`,'',
    btn('Volver','close')+btn('Confirmar reproducción','rlReplayYes','restart','primary'));
actions.rlReplayYes=b=>pending(b,async()=>{
  rl.live=await rlApi('replay',{id:rl.sid,...rl.detail,confirm:'ASD-07'});
  closeDialog();return rlOpen('run');
});

async function rlTradeChart(host,t,i){
  let data;
  try{data=await rlApi('candles',{id:rl.sid,...rl.detail,trade:i});}
  catch(e){if(host.isConnected)host.innerHTML=note(esc(e.message),'data','warn');return;}
  if(!host.isConnected||!modal.open)return;
  const rows=data.candles, ms=data.step*60000;
  const entry=rows.findIndex(r=>r[0]===t.entry);
  const index=at=>Math.max(0,Math.min(rows.length-1,Math.floor((at-rows[0][0])/ms)));
  const levels=[['Entrada',+t.fill,'teal'],...t.initial_stop==null?[]:[['Stop',+t.initial_stop,'sell'],['Objetivo',+t.initial_target,'buy']]];
  const exits=t.exits.map(e=>[index(e.at),+e.fill]);
  const [min,max]=limits([...rows.flatMap(r=>[r[2],r[3]]),...levels.map(l=>l[1]),...exits.map(e=>e[1])],.1);
  host.innerHTML=`<canvas class="rl-chart" aria-label="${data.asset} · Velas de ${rlStep[data.step]}, flechas para recorrer" tabindex="0"></canvas>
    <small class="mono"></small><div class="row wrap">${levels.map(([k,v,color])=>`<span style="color:var(--${color})">${k} · ${num(v,5)}</span>`).join('')}
      <span>Salida · ${num(exits.at(-1)[1],5)}</span></div>`;
  const canvas=$('canvas',host), info=$('small',host);
  let key=entry;
  const plot=bindCanvas(canvas,({ctx,w,h,p,size},cursor)=>{
    const width=w-ctx.measureText(num(max,5)).width-24, height=h-40, pitch=width/rows.length;
    const x=j=>7+(j+.5)*pitch, y=value=>14+(max-value)*height/(max-min);
    for(let k=0;k<=4;k++){
      const value=min+(max-min)*k/4;
      line(ctx,6,y(value),width+7,y(value),p.grid);
      label(ctx,num(value,5),w-3,y(value),p.muted,'right');
    }
    const bar=Math.max(1,Math.min(pitch*.65,16));
    rows.forEach(([,open,high,low,close],j)=>{
      const color=close>=open?p.buy:p.sell;
      line(ctx,x(j),y(high),x(j),y(low),color);
      ctx.fillStyle=color;
      ctx.fillRect(x(j)-bar/2,y(Math.max(open,close)),bar,Math.max(1,Math.abs(y(open)-y(close))));
    });
    for(const [,v,color] of levels)line(ctx,x(entry)-bar,y(v),width+7,y(v),p[color],1.35,[5,3]);
    const marker=(j,v,color)=>{
      ctx.beginPath();ctx.arc(x(j),y(v),4.5,0,2*Math.PI);ctx.fillStyle=color;ctx.fill();
      ctx.strokeStyle=p.panel;ctx.lineWidth=1.4;ctx.stroke();
    };
    marker(entry,+t.fill,p.teal);
    exits.forEach(([j,v])=>marker(j,v,p.ink));
    const focus=cursor?Math.max(0,Math.min(rows.length-1,Math.floor((cursor.x-7)/pitch))):key;
    const [at,o,hi,lo,c]=rows[focus];
    line(ctx,x(focus),6,x(focus),h-23,p.muted,1,[3,4]);
    label(ctx,'Señal',x(index(t.signal-ms)),h-10,p.muted,'right');
    label(ctx,'Salida',x(exits.at(-1)[0])+size/2,h-10,p.ink);
    info.textContent=when(at)+' · '+rlStep[data.step]+' · O '+num(o,5)+' · H '+num(hi,5)+' · L '+num(lo,5)+' · C '+num(c,5);
  });
  canvas.onkeydown=e=>{
    if(!['ArrowLeft','ArrowRight'].includes(e.key))return;
    e.preventDefault();
    key=Math.max(0,Math.min(rows.length-1,key+(e.key==='ArrowLeft'?-1:1)));
    plot.clear();
  };
  rl.charts.push(plot);
  modal.addEventListener('close',()=>{plot.destroy();rl.charts=rl.charts.filter(p=>p!==plot);},{once:true});
}
