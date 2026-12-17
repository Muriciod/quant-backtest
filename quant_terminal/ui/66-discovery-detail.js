const dlParams = r=>Object.entries(r.params).map(([k,v])=>esc(k)+'='+esc(v)).join(' · ');
const dlWindowName = (r,i)=>r.stage==='external'?'Exterior':'Interior '+(i+1);
const dlSpan = w=>{
  const a=w.curve[0][0], b=w.curve.at(-1)[0];
  const moment=t=>day(t*1000)+' · '+time(t*1000);
  return a%86400||b%86400?moment(a)+' – '+moment(b):day(a*1000)+' – '+day((b-1)*1000);
};
const dlTrain = w=>day(w.fit.first[0]*1000)+' – '+day(w.fit.last[2]*1000);
function dlExplanation(w,key) {
  const m=w.metrics,p=w.prediction;
  if(key==='drawdown') {
    const base=Math.max(...Object.values(m.account_drawdown)), stress=Math.max(...Object.values(w.stress.metrics.account_drawdown));
    return `La peor caída de una cuenta fue ${pc(base)} en base y ${pc(stress)} con costos adversos. El límite por cuenta es 8 %.`;
  }
  if(key==='count') return `Cerró ${m.count} operaciones. Hacen falta al menos 6 en cada período para poder comparar la regla.`;
  if(key==='net') return m.gross>0?
    `El bruto de ${pc(m.gross,3)} no alcanzó para cubrir los costos de ${pc(m.costs,3)}. Quedó ${pc(m.net,3)} neto.`:
    `El bruto ya era de ${pc(m.gross,3)}. Al descontar ${pc(m.costs,3)} de costos, el neto fue ${pc(m.net,3)}.`;
  if(key==='adverse') return `El neto de ${pc(m.net,3)} en base bajó a ${pc(m.adverse,3)} con costos adversos. Debe seguir siendo positivo.`;
  if(key==='margin') return `Se pide al menos 0,10 % neto y 0,10 % de exceso sobre la compra pasiva. Obtuvo ${pc(m.net,3)} y ${pc(m.excess,3)}, respectivamente.`;
  if(key==='concentration') return `Una operación concentró ${pc(m.concentration,1)} de las ganancias positivas. El límite es 60 %.`;
  if(key==='prediction') return `El error ${p.metric} de ${num(p.error,6)} no mejoró el de predecir un valor constante (${num(p.constant,6)}). Menor es mejor.`;
  return '';
}
function dlReasonList(r) {
  return r.windows.map((w,i)=>{
    const failures=r.reasons.filter(([j])=>j===i);
    const lines=failures.map(([,state,key])=>`<li><b>${esc(dlReason(state))}</b> · ${dlExplanation(w,key)}</li>`).join('');
    return `<div><h3>${dlWindowName(r,i)} · ${dlSpan(w)}</h3>
      ${lines?`<ul class="dl-misses">${lines}</ul>`:`<p>Cumplió los mínimos con ${w.metrics.count} cierres, ${pc(w.metrics.net,3)} neto y ${pc(w.metrics.adverse,3)} en adverso.</p>`}</div>`;
  }).join('');
}
actions.dlWhy=()=>{
  const r=dl.detail,s=dl.run;
  const selected=s.rows.find(o=>o.stage==='external'&&o.fold===r.fold);
  const picked=selected&&selected.rule?.number===r.rule?.number;
  let explanation='';
  if(r.rule && r.stage==='internal') {
    if(r.eligible) explanation=`<p>El puntaje interno fue ${num(r.score)}. ${picked?'Se eligió esta regla para el exterior.':selected?
      `La regla ${selected.rule?.number} obtuvo prioridad por puntaje, complejidad y orden prefijados. Esta regla no tuvo evaluación exterior.`:
      'La elección exterior todavía no está disponible.'}</p>`;
    else explanation='<p>La regla no pudo competir. Se requieren al menos seis cierres y respetar el límite de riesgo en cada interior.</p>';
  }
  if(!r.rule) {
    const inner=s.rows.filter(i=>i.fold===r.fold && i.stage==='internal');
    explanation=`<p>Ninguna de las ${inner.length} reglas de este corte cumplió a la vez el mínimo de operaciones y el límite de riesgo en ambos interiores. Se mantuvo el capital inicial de ${num(dlCash(s.config),0)} USDT.</p>`;
  }
  dialog(esc(dlStatus(r))+' · '+dlID(r),`<div class="stack">${dlSource(s.config)}${explanation}
    ${dl.inside?dlReasonList(dl.inside):''}${r.rule?dlReasonList(r):''}
    ${note('Esta clasificación describe las ventanas observadas. La confirmación independiente sigue bloqueada.','shield')}</div>`,
    'dl-compare',btn('Entendido','close','','primary'));
};
function dlImportance(w,rule) {
  if(!w.fit) return dlCard('Sin ajuste exterior','<p>Se sostuvo efectivo. No se estimaron probabilidades ni importancia de variables.</p>');
  const ranked=Object.entries(w.fit.importance).sort((a,b)=>b[1]-a[1]);
  const explanation=rule.model==='ridge'||rule.model==='logit'?'Magnitud relativa de coeficientes estandarizados.':'Reducción relativa de impureza en los árboles.';
  return dlCard(term('Importancia de variables'),`<div class="dl-importance">${ranked.map(([k,v])=>
    `<div><span>${dl.variables[k]}</span><progress max="1" value="${v}" aria-label="${dl.variables[k]}"></progress><b>${pc(v,1)}</b></div>`).join('')}</div>
    <small>${explanation} Los pesos pueden repartirse entre variables relacionadas. No demuestran causalidad.</small>`);
}
function dlDescription(w,r,c) {
  if(!r.rule) return dlCard('Efectivo','<p>No hubo entradas. La referencia pasiva usa el mismo capital y las mismas fricciones.</p>');
  const rule=r.rule, fit=w.fit, p=w.prediction;
  const method=({logit:'Regresión logística regularizada',tree:'Árbol de decisión limitado',boost:'Boosting de árboles',ridge:'Regresión lineal regularizada'})[rule.model];
  return dlCard(dl.targets[c.target],`<p class="dim">${dlRuleText(rule,c)}</p>
    <p>${method} con ${num(fit.samples,0)} ejemplos anteriores, del ${dlTrain(w)}. La media y la escala se aprendieron solo ahí. Se excluyeron ${c.horizon+2} orígenes antes del corte.</p>
    <div class="dl-specs">${metric(p.metric==='Brier'?term('Brier'):'Error · pb²',num(p.error,5))}
      ${metric('Constante',num(p.constant,5))}${metric('Acierto',pc(p.accuracy,1))}</div>
    <small>Menor error es mejor. Referencia de signo o retorno reciente · ${num(p.reference,5)}. Media del ajuste · ${num(p.training,5)}.</small>
    <details ${advanced()?'open':''}><summary>Parámetros y parentesco</summary>
      <p>${esc(rule.family)} · ${esc(rule.parent)} · K = ${rule.complexity}</p><code>${dlParams(rule)}</code>
      <p>${p.observations} etiquetas solapadas. Última salida del ajuste · ${when(fit.last[2]*1000)}.</p></details>`);
}

function dlDistribution(sim) {
  const counts=[0,0,0,0,0];
  for(const {net:x} of sim.trades) counts[x<=-10?0:x<0?1:x===0?2:x<10?3:4]++;
  const labels=['≤ −10','−10 a 0','0','0 a 10','≥ 10'];
  return sim.trades.length?`<div class="dl-hist">${counts.map((n,i)=>`<div><b>${n}</b>
    <div><i class="${i<2?'loss':i>2?'gain':''}" style="height:${100*n/Math.max(...counts)}%"></i></div>
    <small>${labels[i]}</small></div>`).join('')}</div>
    <small>Operaciones por resultado neto en USDT. Los intervalos centrales excluyen sus extremos.</small>`:
    '<p>El período no tiene operaciones cerradas para distribuir.</p>';
}
function dlPeriodTable(r) {
  return `<div class="scroll-table"><table aria-label="Sensibilidad por período"><thead>
    <tr><th>Período</th><th>Bruto</th><th>Neto</th><th>Adverso</th><th>Pasiva</th><th>Exceso</th><th>Cierres</th></tr></thead>
    <tbody>${r.windows.map((w,i)=>`<tr><td>${dlWindowName(r,i)}</td>
      ${['gross','net','adverse','passive','excess'].map(k=>`<td class="${signClass(w.metrics[k])}">${pc(w.metrics[k],3)}</td>`).join('')}
      <td>${w.metrics.count}</td></tr>`).join('')}</tbody></table></div>
    <small>Bruto, neto, pasiva, exceso y cierres corresponden al escenario base. Adverso vuelve a simular con fricciones más altas y el mismo límite de riesgo.</small>`;
}

function dlTrades(sim) {
  if(!sim.trades.length) return '<p>Sin operaciones cerradas en este escenario.</p>';
  const stamp=t=>day(1000*t,false)+' · '+time(1000*t);
  return `<div class="scroll-table" tabindex="0" role="region" aria-label="Operaciones del período en UTC"><table>
    <thead><tr><th>Activo</th><th>Órdenes</th><th>Observación UTC</th><th>Entrada UTC</th><th>Salida UTC</th>
    <th>Bruto</th><th>Costos</th><th>Neto</th></tr></thead>
    <tbody>${sim.trades.map(t=>`<tr><td>${esc(t.asset)}</td><td>#${t.buy} · #${t.sell}</td>
      <td>${stamp(t.signal)}</td><td>${stamp(t.entry)}</td><td>${stamp(t.exit)}</td>
      <td>${signed(t.gross)}</td><td>${num(t.costs)}</td><td class="${signClass(t.net)}">${signed(t.net)}</td></tr>`).join('')}</tbody>
    </table></div>`;
}
function dlCurves(sim,c) {
  const m=sim.metrics;
  if(!sim.trades.length) return dlCard('Capital simulado',`<p>Se mantuvieron ${num(dlCash(c),0)} USDT en efectivo durante todo el período. La caída fue de 0 %.</p>`);
  return `<div class="dl-lines panel">
    <div class="between wrap"><h2>Capital simulado</h2><b id="dlEquityLabel"></b></div>
    <div class="canvas-wrap"><canvas tabindex="0" id="dlEquity" aria-label="Capital simulado en USDT. Usá las flechas para recorrer las velas."></canvas></div>
    <div class="between wrap"><h3>${term('Drawdown','Caída desde el máximo')}</h3><b id="dlDrawdownLabel"></b></div>
    <div class="canvas-wrap dl-drop"><canvas tabindex="0" id="dlDrawdown" aria-label="Caída porcentual en cada cierre. Usá las flechas para consultar los valores."></canvas></div>
    <div class="dl-chart-note between wrap"><small id="dlMoment"></small>
      <small>Inicio · ${num(dlCash(c),0)} USDT · Caída máxima ${pc(m.drawdown,3)}</small></div>
    </div>`;
}
function dlPaintCurves(sim,c) {
  if(!sim.trades.length) return;
  const series=sim.curve;
  const seconds=series.at(-1)[0]-series[0][0];
  const axis=r=>seconds<=86400?time(1000*r[0]):day(1000*r[0],false);
  const make=(id,get,format,color,baseline)=>trend($('#'+id),series,{
    get,format,color,baseline,axis,
    onFocus:r=>{
      $('#dlEquityLabel').textContent=num(r[1])+' USDT';
      $('#dlDrawdownLabel').textContent=pc(-r[2],3);
      $('#dlMoment').textContent=when(1000*r[0]);
    },
  });
  dl.charts=[make('dlEquity',r=>r[1],v=>num(v)+' USDT','teal',dlCash(c)),
             make('dlDrawdown',r=>-r[2],v=>pc(v,2),'sell',0)];
}
function dlCosts(sim,ref) {
  const m=sim.metrics;
  return `<div class="dl-facts">
    ${['fees','spread','slippage'].map((k,i)=>`<div><span>${['Comisiones','Medio spread','Deslizamiento'][i]}</span><b>${num(m[k])} USDT</b></div>`).join('')}
    <div><span>Rotación</span><b>${num(m.turnover)} × capital</b></div>
    <div><span>Tiempo en posición</span><b>${pc(m.exposure)}</b></div>
    <div><span>Entradas omitidas por liquidez</span><b>${m.liquidity_skips}</b></div>
    <div><span>Neto de la pasiva</span><b>${pc(ref.metrics.net,3)}</b></div>
    <div><span>Exceso frente a pasiva</span><b>${pc(m.net-ref.metrics.net,3)}</b></div>
    <div><span>Peor caída de una cuenta</span><b>${pc(Math.max(...Object.values(m.account_drawdown)),3)}</b></div>
  </div>`;
}
function dlDetailView() {
  const s=dl.run,r=dl.detail,c=s.config,w=r.windows[dl.part],sim=dl.stress?w.stress:w;
  const m=sim.metrics, rejected=dlStatus(r).startsWith('Descartado');
  const title=dlID(r)+' · '+dlRule(r.rule);
  const why=rejected?'¿Por qué fue descartada esta estrategia?':r.rule?'Ver clasificación':'¿Por qué quedó en efectivo?';
  const controls=btn('Volver a resultados','dlBack','left','','id="dlBack"')+btn(why,'dlWhy','help','primary','id="dlWhy"');
  const parts=Object.fromEntries(r.windows.map((w,i)=>[i,dlWindowName(r,i)]));
  const status=esc(dlStatus(r))+(dlStatus(r)==='Candidato exploratorio'?' · Pendiente de evaluación independiente':'');
  const related=s.rows.find(o=>r.rule&&o.stage!==r.stage&&o.fold===r.fold&&o.rule?.number===r.rule.number);
  dlShow('detail',`<div class="page-head"><div><h1>${title}</h1><div class="dl-run-sub row wrap">${dlSource(c)}<span>${dlStage(r)} · Corte ${r.fold+1} · ${status}</span></div></div>
      <div class="row wrap">${controls}</div></div>
    <div class="between wrap">
      <div class="row wrap">${r.windows.length>1?choices(parts,''+dl.part,'dlPart','Período'):'<b>Evaluación exterior</b>'}
        <span class="label">${dlSpan(w)} · UTC</span>
        ${related?btn('Ver '+dlStage(related).toLowerCase(),'dlInspect','upRight','text',`data-value="${related.key}"`):''}
      </div>
      ${choices({base:'Base',adverse:'Adverso'},dl.stress?'adverse':'base','dlStress','Escenario económico')}
    </div>
    <section class="panel dl-counts">
      ${metric(term('Rentabilidad bruta','Bruto'),pc(m.gross,3))}
      ${metric(term('Rentabilidad neta','Neto'),pc(m.net,3),'',signClass(m.net))}
      ${metric(term('Costos'),pc(m.costs,3))}
      ${metric(term('Sharpe'),num(m.sharpe))}
      ${metric('Operaciones',m.count)}
    </section>
    <div class="dl-layout">
      <div class="stack">
        ${dlCurves(sim,c)}
        ${dlCard('Resultado por período',dlPeriodTable(r),tag('Sensibilidad'))}
        ${dlCard('Distribución de resultados',dlDistribution(sim))}
      </div>
      <div class="stack">
        ${dlImportance(w,r.rule)}
        ${dlDescription(w,r,c)}
        ${dlCard('Costos y exposición',dlCosts(sim,w.benchmarks[dl.stress?'adverse':'base']),btn('Límites','dlRules','shield','text'))}
      </div>
    </div>
    ${dlCard('Operaciones · USDT',dlTrades(sim),tag(dl.stress?'Adverso':'Base'),'dl-trades')}
    ${note('Los costos son supuestos. La liquidez de una vela no garantiza una ejecución. Las señales simultáneas y los períodos solapados pueden depender entre sí. La confirmación está bloqueada.','shield')}`);
  dlPaintCurves(sim,c);
}

actions.dlInspect=(b,key)=>pending(b,async()=>{
  const serial=dl.serial, id=dl.run.id;
  if(dl.screen==='run') {
    const table=$('#dlTable');
    dl.returnTo={key,top:main.scrollTop,x:table?.scrollLeft,y:table?.scrollTop};
  }
  const r=await dlApi('detail',{id,key});
  const inside=r.stage==='external'&&r.rule?await dlApi('detail',{id,key:`i${r.fold}-${r.rule.number}`}):null;
  if(serial!==dl.serial) return;
  dl.detail=r;
  dl.inside=inside;
  dl.part=0;
  dl.stress=false;
  dlDetailView();
});
actions.dlBack=b=>pending(b,async()=>{
  const serial=dl.serial;
  const run=await dlApi('status',{id:dl.run.id});
  if(serial!==dl.serial) return;
  dlStartView(run,true);
  const {key,top,x,y}=dl.returnTo;
  main.scrollTop=top;
  $('#dlTable')?.scrollTo(x,y);
  $(`[data-do=dlInspect][data-value="${key}"]`)?.focus({preventScroll:true});
});
actions.dlPart=(_,i)=>{dl.part=Number(i);dlRestore(dlDetailView);};
actions.dlStress=(_,v)=>{dl.stress=v==='adverse';dlRestore(dlDetailView);};
