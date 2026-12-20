/* Informes de perpetuos. Solo una campaña cerrada habilita la consulta de ventanas. */
const fpAmounts=v=>v==null?'No aplica':signed(Number(v));
const fpBp=v=>v==null?'No aplica':signed(v)+' pb';
const fpWindowKey=()=>'e'+fp.fold;
const fpChart=(id,label)=>`<canvas id="${id}" class="fp-plot" tabindex="0" role="img" aria-label="${label}. Usá las flechas para recorrer las fechas."></canvas>`;
const fpTable=(title,heads,rows)=>`<div class="scroll-table" tabindex="0" role="region" aria-label="${title}"><table>
  <thead><tr>${heads.map(h=>`<th scope="col">${h}</th>`).join('')}</tr></thead>
  <tbody>${rows.map(row=>'<tr>'+row.map(v=>`<td>${v}</td>`).join('')+'</tr>').join('')}</tbody></table></div>`;
const fpWhy={risk:'Se activó un freno de riesgo',score:'Puntuación de cero o menos',count:'Menos de 6 operaciones',
  days:'Menos de 3 días con cierres',concentration:'Una operación produjo más del 60 % de las ganancias',
  outscored:'Otra regla admisible quedó por delante',net:'Neto de cero o menos',excess:'No superó a la referencia',
  adverse:'El neto adverso medio no fue positivo'};
const fpName=r=>r?`Regla ${r.number} · ${dl.models[r.model]}`:'Efectivo';
const fpQuery=(action,p)=>fp.report.alpha?alphaApi(action,p):nightConfig(fp.report.config)?nightApi(action,p):dlApi(action,p);

function fpRun(s,keep){
  if(s.state==='completed') return fpReport(s,keep);
  dlShow('run',`<section id="dlRun" class="stack" data-done="${s.done}" data-state="${s.state}">
    <div class="page-head"><div><div class="row wrap"><h1>${esc(dlLabel(s.config))}</h1><span id="dlRunBadge"></span></div>
      <div class="dl-run-sub row wrap">${dlSource(s.config)} <span class="mono">#${dlName(s)}</span></div></div>
      <div class="row wrap" id="dlButtons"></div></div>
    <div id="dlContent" class="stack"></div></section>`);
  fpRefresh(s,$('#dlRun'));
  dlPoll();
}
function fpRefresh(s,root){
  if(s.state==='completed') return fpReport(s,false);
  const busy=dlBusy(s), paused=dlPaused(s), job=s.pending[0];
  if(root.dataset.state!==s.state||!$('#dlButtons').children.length) {
    $('#dlRunBadge').innerHTML=dlBadge(s.state);
    $('#dlButtons').innerHTML=(busy||paused?dlRunControls(s):'')+(busy?'':fpBack()+dlHistoryButton());
  }
  root.dataset.state=s.state;
  root.dataset.done=s.done;
  const stage=busy?(job?`Corte ${job.fold+1} · ${job.stage==='external'?'Evaluación posterior':'Entrenamiento y selección'}`:
    s.done?'Verificando y guardando':'Preparando las series y sus huellas'):paused?'Progreso guardado':'Búsqueda incompleta';
  const message=s.error?note(esc(s.error),'info','warn'):paused?dlOutcome(s):!busy?
    note('No hay veredicto económico. Se conservaron los ensayos confirmados y los intentos interrumpidos.','info','warn'):
    note('Entrenar ajusta el modelo al pasado. Para validarlo, el buscador lo compara en otro período. Los resultados se muestran al terminar.','clock');
  $('#dlContent').innerHTML=`<div class="panel dl-counts">
    ${metric('Reglas únicas',s.unique+' / 16') }${metric('Ensayos interiores',s.combinations+' / 48')}
    ${metric('Ajustes completos',s.trained)}${metric('Descartes',s.rejected)}
    ${metric('Tiempo restante',busy?dlTime(s.eta):'—',busy?'Estimación':'Reloj detenido')}</div>
    <div class="dl-layout">
      <div class="stack">${dlCard(stage,`<div class="dl-progress"><progress aria-label="Ensayos completados" value="${s.done}" max="${s.total}"></progress>
        <span>${s.done} de ${s.total}</span></div>${message}
        <p>El diario se guarda en este equipo. Si cerrás la ventana, podés volver al historial para retomar una pausa. Detener cierra el ejercicio.</p>`,tag(pc(s.done/s.total,0)))}
        ${dlCard('Registro de trabajo',fpFacts([['Semilla',s.config.seed],['Intentos interrumpidos',s.abandoned],
          ['Límite acumulado de CPU','6.600 s'],['Cuenta simulada','10.000 USDT por período']]),fpHelp())}</div>
      ${dlCard('Recursos',dlUsage(s),tag(dl.profiles[s.budget.profile],'local'))}
    </div>`;
}

async function fpStudy(keep=false){
  const serial=dl.serial;
  const report=await dlApi('study');
  if(serial!==dl.serial) return;
  dl.run=null;
  fpReport(report,keep);
}
actions.fpStudy=b=>pending(b,()=>fpStudy());
function fpReport(s,keep){
  fp.report=s;
  if(!keep) Object.assign(fp,{tab:'summary',fold:0,axis:'capital'});
  const archived=!s.id;
  const buttons=fpBack()+dlHistoryButton()+(archived?'':dlRunControls(s));
  dlShow(archived?'fpStudy':'run',`<section id="dlRun" class="stack" data-done="51" data-state="completed">
    <div class="page-head"><div><h1>${esc(dlLabel(s.config))}</h1><div class="dl-run-sub row wrap">
      ${dlSource(s.config)} <span>${archived?'Informe publicado':`#${dlName(s)} · Semilla ${s.config.seed}`}</span></div>
    </div><div class="row wrap">${buttons}</div></div>
    <div class="between wrap dl-tabs">
      ${choices({summary:'Resumen',rules:'Selección',decisions:'Decisiones',funded:'Fondeo'},fp.tab,'fpTab','Informe de futuros','tabs')}
      <div class="row">${btn('Ficha técnica',archived?'fpReceipt':'dlVerify','verified','text')}${fpHelp()}</div>
    </div>
    <div class="between wrap" id="fpCuts">
      ${choices({0:'Corte 1',1:'Corte 2',2:'Corte 3'},String(fp.fold),'fpFold','Período exterior')}
      <span id="fpDates" class="small"></span>
    </div>
    <div class="stack" id="fpPanel"></div></section>`);
  fpPanel();
}
actions.fpReceipt=()=>{
  const s=fp.report;
  const names={protocol:'Registro Git',recipe:'Receta',manifest:'Insumos',result_hash:'Resultado de los dos diarios'};
  dialog('Verificación de ASD-02',`<div class="stack">
    ${note('Coincidieron las 51 huellas del piloto y su réplica. El archivo publicado se comprueba al abrir este informe.','verified')}
    ${fpFacts([['Contratos y marca','87.600 horas por serie entre los 5 contratos'],['Financiación','10.950 marcas aproximadas · ±10 pb'],
      ['Ajustes por diario',s.runs[0].fits],['Decisiones exteriores',num(s.windows.reduce((n,w)=>n+w.size,0),0)]])}
    ${Object.entries(names).map(([k,v])=>`<div class="dl-hash"><small>${v}</small><code>${esc(s[k])}</code></div>`).join('')}
    <p>${Object.entries(s.versions).map(([k,v])=>esc(k)+' '+esc(v)).join(' · ')}</p>
    </div>`,'dl-help',btn('Cerrar','close','','primary'));
};
actions.fpTab=(b,v)=>{fp.tab=v;fpPanel();};
actions.fpFold=(b,v)=>{fp.fold=Number(v);fpPanel();};
function fpOuters(s){
  return s.windows||s.rows.filter(r=>r.stage==='external').sort((a,b)=>a.fold-b.fold);
}
async function fpPanel(){
  dlClear();
  const serial=dl.serial, s=fp.report, fold=fp.fold;
  const examples=!s.id&&fp.tab==='decisions';
  $('#fpCuts').hidden=examples||s.alpha&&['rules','calibration'].includes(fp.tab);
  const panel=$('#fpPanel');
  for(const [name,value] of [['fpTab',fp.tab],['fpFold',String(fold)]])
    $$('[data-do='+name+']').forEach(b=>b.setAttribute('aria-pressed',b.dataset.value===value));
  delete panel.dataset.fold;
  panel.innerHTML=loading('Leyendo el resultado guardado…');
  try{
    const selected=fpOuters(s)[fold];
    const w=s.id?await fpQuery('window',{id:s.id,key:fpWindowKey()}):selected;
    if(dl.serial!==serial) return;
    fp.w=w;
    w.rule=selected.rule;
    const from=day(w.curve[0][0]*1000), to=day(w.curve.at(-1)[0]*1000-1);
    $('#fpDates').textContent=`${from} – ${to} UTC · ${fpName(w.rule)}`;
    if(fp.tab==='rules') panel.innerHTML=s.alpha?alphaStats(s):nightConfig(s.config)?nightStats(s):fpRules(s,w);
    if(fp.tab==='calibration') panel.innerHTML=alphaCalibration(s);
    if(fp.tab==='explore') s.alpha?await alphaExplorer(s):nightExplorer(s);
    if(fp.tab==='summary'){
      panel.innerHTML=s.alpha?alphaSummary(s,w):fpSummary(s,w);
      fpDraw(w);
    }
    if(fp.tab==='funded') fpFunding(w.funded);
    if(fp.tab==='decisions') await fpDecisions();
    if(serial===dl.serial || panel.isConnected && fp.tab==='decisions' && fold===fp.fold) panel.dataset.fold=fold;
  }catch(e){
    if(dl.serial===serial) panel.innerHTML=note(esc(e.message),'info','warn');
  }
}

function fpSummary(s,w){
  const {failed,outcome,mean}=s.decision;
  const title={cash:'La cuenta se quedó en efectivo',candidate:'Candidato exploratorio',insufficient:'Ganancia insuficiente para pasar los filtros',
    loss:'La cuenta perdió en promedio',flat:'El promedio neto quedó en cero'}[outcome];
  const comment=outcome==='cash'?'Ninguna regla pasó la selección. La diferencia con la referencia se explica por haber evitado operar.':
    outcome==='candidate'?'Superó los tres cortes de este ejercicio. Todavía falta probarlo con una muestra independiente.':
    'El procedimiento no pasó todos los requisitos. En Selección podés revisar cada regla y su motivo de descarte.';
  const totals=fpOuters(s), m=w.metrics;
  const cost=totals.reduce((n,r)=>n+r.metrics.costs,0)*10000/3;
  const failedByFold=[0,1,2,null].map(k=>[k==null?'Conjunto':'Corte '+(k+1),failed.filter(r=>r[0]===k).map(r=>fpWhy[r[2]]).join(' · ')||'Cumple']);
  return `<section class="panel dl-card" id="fpVerdict">
    <div class="between wrap"><h2>${title}</h2>${tag(s.config.source==='asd02'||nightReal(s.config)?'Simulación histórica':'Datos ficticios')}</div>
    <p>${comment}</p>${nightConfig(s.config)?nightFinding(s):''}
    <div class="fp-band">${metric('Neto medio',signed(mean.net*10000),'USDT por corte',signClass(mean.net))}
      ${metric('Costo de operar',num(cost),'USDT por corte')}
      ${metric('Frente a la referencia',signed(mean.excess*10000),'USDT por corte',outcome==='cash'?'':signClass(mean.excess))}
      ${metric('Neto adverso',signed(mean.adverse*10000),'USDT por corte',signClass(mean.adverse))}</div>
    <small>Cada período empieza con 10.000 USDT nuevos. Los promedios incluyen el efectivo. Calibración inconclusa y confirmación independiente pendiente.</small>
    ${s.match==null?'':note(s.match?'La réplica coincide con la huella original.':'La huella difiere del original. Revisá la ficha técnica.','info',s.match?'':'warn')}
  </section>
  <div class="dl-layout">
    ${dlCard('Corte '+(fp.fold+1)+' · '+fpName(w.rule),`<div class="row wrap fp-key">
        <span>Cuenta <b id="fpValue"></b></span><span>Referencia <b id="fpRef"></b></span><small id="fpWhen"></small></div>
        ${fpChart('fpEquity','Capital o caída de cuenta y referencia')}
        <small>${s.id?'Cierres horarios':'Muestras diarias'} en UTC. La caída máxima incluye controles entre cierres. La línea discontinua sigue la última dirección horaria.</small>`,
        choices({capital:'Capital',drop:'Caída'},fp.axis,'fpAxis','Medida de la curva'))}
    ${dlCard('Del bruto al neto',fpFacts([['Bruto',signed(m.gross*10000)],['Comisiones',signed(-m.fees)],
      ['Diferencia entre puntas',signed(-m.spread)],['Deslizamiento',signed(-m.slippage)],
      ['Financiación',signed(m.funding)],['Neto',signed(m.net*10000)],['Capital final',num(10000*(1+m.net))],
      ['Operaciones',num(m.count,0)],['Caída máxima',pc(m.drawdown)]]),tag('USDT'))}
  </div>
  <div id="fpPeriods">${dlCard('Los tres períodos por separado',fpTable('Resultados exteriores en USDT',
    ['Corte','Elección','Cierres','Bruto','Costos','Financiación','Neto','Adverso','Referencia','Caída'],
    totals.map(({rule,metrics:a},i)=>[i+1,rule?'Regla '+rule.number:'Efectivo',a.count,signed(10000*a.gross),num(10000*a.costs),
      signed(a.funding),signed(10000*a.net),signed(10000*a.adverse),signed(10000*a.reference),pc(a.drawdown)])),tag('USDT'))}</div>
  ${dlCard('¿Qué falta para confiar?',fpFacts(failedByFold)+(nightConfig(s.config)?nightEvidence(s):`<p>En la calibración previa con 48 ejercicios de ruido, 7 tuvieron algún corte favorable. Ninguno pasó el criterio completo. La muestra sintética es pequeña y usa un calendario reducido.</p>`))}
  ${fpEconomics(w)}
  ${nightConfig(s.config)?nightComparison(w):''}
  ${s.id?dlCard('Consumo acumulado',nightConfig(s.config)?nightUsage(s):dlUsage(s),tag(dl.profiles[s.budget.profile])):''}`;
}
function fpDraw(w){
  const drop=fp.axis==='drop', value=row=>drop?-row[2]*100:row[1], fmt=v=>drop?num(v,2)+' %':num(v,0);
  const rows=w.curve.map((r,i)=>[r[0],value(r),value(w.reference_curve[i])]);
  dl.charts.push(trend($('#fpEquity'),rows,{get:r=>r[1],compare:r=>r[2],axis:r=>day(r[0]*1000,false),format:fmt,
    onFocus:r=>{
      $('#fpValue').textContent=fmt(r[1]);
      $('#fpRef').textContent=fmt(r[2]);
      $('#fpWhen').textContent=when(r[0]*1000);
    }}));
}
actions.fpAxis=(b,v)=>{
  fp.axis=v;
  $$('[data-do=fpAxis]').forEach(item=>item.setAttribute('aria-pressed',b===item));
  dlClear();
  fpDraw(fp.w);
};
function fpEconomics(w){
  const m=w.metrics;
  const methods=[['Elección',m,w.scenarios.stress],['Referencia',w.controls.reference.base,w.controls.reference.adverse],
    ['Pasiva',w.controls.passive.base,w.controls.passive.adverse]];
  if(fp.report.alpha){
    if(w.ablation) methods.push(['Sin contexto',w.ablation.base,w.ablation.adverse]);
    if(w.mechanism) methods.push(['Control de familia',w.mechanism.base,w.mechanism.adverse]);
  }
  const rows=methods.map(([name,a,b])=>[name,a.count,signed(a.gross*10000),num(a.costs*10000),signed(a.funding),
    signed(a.net*10000),signed(b.net*10000),pc(a.drawdown),pc(a.exposure),num(a.turnover)+'×']);
  const proxy=v=>v.payments?`${v.proxy_count}/${v.payments} · ±${num(v.proxy_uncertainty,4)} USDT`:'Sin pagos';
  const limits=v=>v.map(x=>signed(x*10000,3)).join(' a ')+' pb';
  return dlCard('Alternativas para el mismo corte',`
    ${fpTable('Comparación en USDT',['Procedimiento','Cierres','Bruto','Costos','Financiación','Neto','Adverso','Caída','Exposición','Rotación'],rows)}
    <p>Importes en USDT. El efectivo mantiene los 10.000 iniciales. La referencia usa la última hora y la pasiva ${fp.report.alpha||nightConfig(fp.report.config)?'toma posiciones largas con tope conjunto de 0,50×':'abre hasta un 10 % por contrato'}. La exposición es la media bruta y la rotación suma ambos lados sobre capital inicial.</p>
    <details ${advanced()?'open':''}><summary>Costos, riesgo e incertidumbre</summary><div class="stack">
    <div class="fp-pair">${fpFacts([['Días con cierres',m.days],['Operaciones positivas',m.count?pc(m.win_rate):'No aplica'],
      ['Ganancia media · USDT',fpAmounts(m.avg_win)],['Pérdida media · USDT',fpAmounts(m.avg_loss)],
      ['Neto por operación · USDT',fpAmounts(m.expectancy)],['Mayor aporte a ganancias',m.concentration==null?'No aplica':pc(m.concentration)]])}
      ${fpFacts([['Costo por operación · USDT',fpAmounts(m.cost_per_trade)],['Costo a cubrir sobre nominal',fpBp(m.break_even_bp)],
        ['Soporte con financiación',fpBp(m.affordable_bp)],['Neto sin fricción · USDT',signed(10000*w.scenarios.free.net)],
        ['Neto con una hora extra · USDT',signed(10000*w.scenarios.delay.net)],['Exposición máxima',pc(m.max_exposure)]])}</div>
    ${fpTable('Frenos y financiación',['Método','Freno base','Freno adverso','Pagos con marca aproximada · sensibilidad'],methods.map(([name,a,b])=>
      [name,(a.base_risk??a.risk)?'Sí':'No',b.risk?'Sí':'No',proxy(a)]))}
    <p>Las marcas aproximadas se desplazan ±10 pb. El soporte mide el costo máximo que absorberían el bruto y la financiación sobre el nominal de entrada. Si es negativo, ni operar gratis alcanzaría.</p>
    ${fpFacts([['Neto diario medio · 90 %',limits(w.intervals.net)],['Exceso diario medio · 90 %',limits(w.intervals.excess)]])}
    <small>399 remuestreos de bloques de ${fp.report.alpha?'cinco':'dos'} días. Intervalos para la elección ya hecha. No incluyen la incertidumbre de buscar entre ${fp.report.alpha?'las configuraciones de ASD-04':nightConfig(fp.report.config)?'5.600 configuraciones posibles':'16 reglas'}. Sin reconstrucción de colas de órdenes, liquidaciones ni mínimos históricos.</small></div></details>`);
}

function fpRules(s,w){
  const rows=w.interiors||s.rows.filter(r=>r.fold===fp.fold&&r.stage==='internal').sort((a,b)=>a.rule.number-b.rule.number);
  const counts=Object.entries(s.reasons).sort((a,b)=>b[1]-a[1]);
  const data=rows.map(r=>{
    const rule=r.rule, m=r.metrics;
    const why=[...new Set(r.reasons.map(a=>a[2]))].map(k=>fpWhy[k]).join(' · ');
    const label=why||(w.rule?.number===rule.number?'Elegida':fpWhy.outscored);
    const title=`${rule.number} · ${rule.model==='ridge'?'Ridge':'Boosting'}`;
    const link=s.id?btn(title,'fpInside','right','text',`data-value="${rule.number}" aria-label="Ver decisiones de regla ${title}"`):`<b>${title}</b>`;
    const item=link+`<small>${rule.group==='basis'?'Con marca':'Sin marca'} · ${rule.model==='ridge'?'α '+rule.params.alpha:rule.params.n_estimators+' árboles'}</small>`;
    return [item,rule.threshold,m.count,signed(10000*m.net),signed(10000*m.adverse),signed(r.score),
      `<span class="fp-reason">${label}</span>`];
  });
  const best=Math.max(...rows.map(r=>r.score));
  return `<div id="fpReasons">${dlCard('Por qué se descartaron reglas',`<p>Cada regla se revisó dos veces por corte. Una combinación puede fallar por más de una causa.</p>
    ${counts.length?fpTable('Motivos acumulados',['Motivo','Casos entre 48 combinaciones'],counts.map(([k,n])=>[fpWhy[k],n])):'Sin descartes.'}`,
    tag('Los tres cortes'))}</div>
    ${dlCard('Corte '+(fp.fold+1)+' · '+fpName(w.rule),`<p>La mejor puntuación fue ${fpBp(best)}. Para salir del efectivo hacía falta superar cero y cumplir los requisitos en ambos períodos interiores.</p>
      ${fpTable('Evaluaciones interiores',['Regla','Margen · pb','Cierres','Neto','Adverso','Puntos · pb','Decisión'],data)}
      <small>Margen exigido después de 16 pb estimados. Cierres totales y resultados medios interiores en USDT. La puntuación penaliza caída, rotación, dispersión y complejidad. Solo la elección pasó al exterior.</small>
      ${s.id?'':note('En Historial, abrí el diario local ASD-02 si está disponible para consultar todas las decisiones individuales.','clock')}`,
      btn('Ver criterios','fpLimits','info','text'))}`;
}
actions.fpInside=(b,v)=>{
  fp.tab='decisions';
  fp.inside=v;
  main.scrollTop=0;
  fpPanel();
};
