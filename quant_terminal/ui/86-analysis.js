async function rlDetail(seq){
  rlFrame(loading('Verificando la estrategia y sus operaciones…'));
  const data=await rlApi('detail',{id:rl.sid,...rl.detail});
  if(!rlCurrent(seq))return;
  const {job,row:r,result:x,adjusted,related,comparisons}=data;
  const m=x.base,trades=rl.trades=x.trades;
  const summary=rlPanel('#'+r.ordinal+' · '+esc(r.name),`
    <div class="row wrap">${tag(rlPeriod(r.phase),rl.summary.source==='historical'?'historical':'demo')}<span>${rlStyle[r.style]} · ${rlStep[r.step]} · ${r.assets.join(', ')} · ${rlSide[r.direction]} · ${rlModel[r.model]} · ${rlRegime[r.regime]}</span></div>
    <div class="metrics">${metric('Neto',pc(m.rate),num(m.net)+' USDT',signClass(m.net))}
    ${metric('Costo adverso',pc(r.stress),'Retorno neto',signClass(r.stress))}
    ${metric('Máxima caída',pc(m.drawdown),'Intrabar conservador')}
    ${metric('Operaciones',num(m.count,0),pc(m.win_rate)+' positivas')}
    ${metric('Resultado',rlVerdict(r),esc(r.candidate&&r.is_control?'También sirve de control':r.control||'Exploración'))}</div>
    ${note(esc(r.reasons.join(' · ')||'Cumple los filtros económicos de esta etapa. Se requiere confirmación independiente.'),'shield',r.reasons.length?'warn':'')}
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
    ${x.fits.length?rlList(['Activo','Muestra','Etiqueta final','Inicio','Cambio escala','Brier','Estado'],x.fits.map(f=>
    [f.asset,f.samples,when(f.last_label*1000),when(f.first_test*1000),num(f.shift),num(f.brier,4),esc(f.reason||'Evaluado')])):''}</div></details>`);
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
    ${r.phase==='inner'?`<div>${btn('Reproducir interior','rlReplay','restart')}</div>`:''}`);
  rlFrame(summary+curves+rlPanel('Operaciones individuales',`<div id="rlTrades" class="stack"></div>`)+stats+plots+evolution);
  rlTradeTable();
  if(trades.length){
    let peak=m.initial;
    const points=[{at:x.window[0],balance:m.initial,drop:0},...trades.map(t=>{
      peak=Math.max(peak,+t.capital);return {at:t.exit,balance:+t.capital,drop:+t.capital/peak-1};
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
  const t=rl.trades[i];
  dialog(`#${i+1} · ${t.asset} ${rlSide[t.side]}`,`<div class="stack"><div class="rl-summary">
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
}
actions.rlTrade=(_,i)=>rlTrade(+i);
actions.rlReplay=()=>dialog('Reproducir el interior',`<p>${rlPeriod('inner')} · Se volverá a calcular solo esta configuración en un diario separado con una carga, sin consultas ni selección exterior. Se cotejará toda la respuesta económica.</p>`,'',
    btn('Volver','close')+btn('Confirmar reproducción','rlReplayYes','restart','primary'));
actions.rlReplayYes=b=>pending(b,async()=>{
  rl.live=await rlApi('replay',{id:rl.sid,...rl.detail,confirm:'ASD-06'});
  closeDialog();return rlOpen('run');
});
