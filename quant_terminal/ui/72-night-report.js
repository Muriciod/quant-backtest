async function nightReport(item,keep=false){
  dlShow('nightReport',loading('Armando el informe a partir del diario cerrado…'));
  const serial=dl.serial;
  try{
    const s=await nightApi('report',{id:item.id});
    if(serial!==dl.serial) return;
    night.run=fp.report=s;
    if(!keep) Object.assign(fp,{fold:0,tab:'summary',axis:'capital',inside:null});
    const canRepeat=!s.parent||!nightReal(s.config);
    dlShow('nightReport',`<section class="stack" id="nightReport">
      ${heading('Informe de la mañana',`ASD-03 · ${nightTitle(s.config)} · #${dlName(s)}`,
        nightHistoryButton()+btn('Nueva investigación','nightSetup','plus')+btn('Exportar informe','nightExport','download','primary'))}
      <div class="night-meta">
        <div class="row wrap">${dlBadge('completed')}<b>Plan completo en ${nightClock(s.usage.seconds)}</b>
          <span>${Object.keys(s.stats.families).length} familias · ${s.evaluated} ensayos · ${s.unique} reglas distintas · ${num(s.simulations,0)} simulaciones</span></div>
        <div class="row wrap">${canRepeat?btn('Réplica fiel','nightRepeat','restart','text'):''}${btn('Ficha técnica','nightVerify','verified','text')}</div>
      </div>
      <div class="between wrap dl-tabs">${choices({summary:'Resumen',rules:'Selección',explore:'Configuraciones',decisions:'Decisiones',funded:'Fondeo'},
        fp.tab,'fpTab','Informe de investigación nocturna','tabs')}${nightSource(s.config)}</div>
      <div class="between wrap" id="fpCuts">
        ${choices({0:'Corte 1',1:'Corte 2',2:'Corte 3'},String(fp.fold),'fpFold','Período exterior')}
        <span id="fpDates" class="small"></span>
      </div><div class="stack" id="fpPanel"></div></section>`);
    await fpPanel();
  }catch(e){
    if(serial===dl.serial) dlShow('nightHistory',empty('No se pudo verificar el informe',esc(e.message),nightHistoryButton(),'info'));
  }
}
actions.nightExport=b=>pending(b,async()=>{
  const serial=dl.serial;
  const r=await nightApi('export',{id:night.run.id});
  if(serial!==dl.serial) return;
  dialog('Informe exportado',`<div class="stack"><p>Se verificó el diario y se guardó un ZIP local de ${bytes(r.bytes)}.</p>
    <code class="path" id="nightSaved">${esc(r.path)}</code>
    <p>Abrí informe.html sin conexión o leé informe.md. Las operaciones, las decisiones y la auditoría están en CSV y JSON.</p>
    ${note('Para compartir un resumen, revisá solo informe.md. Conservá el ZIP y el diario en privado. No se envió ningún archivo.','shield')}</div>`,
    'dl-help',btn('Entendido','close','','primary'));
});
actions.nightRepeat=()=>{
  const s=night.run;
  dialog('Reproducir la campaña completa',`<div class="stack">${nightSource(s.config)}
    <p>Se volverá a calcular el plan de #${dlName(s)} en otro diario, con la misma receta, entradas y semilla. La comparación incluye las propuestas, elecciones y huellas de cada trabajo.</p>
    ${fpFacts([['Duración',nightPresets[s.budget.preset]],['Perfil',nightProfiles[s.budget.profile]],['Ensayos',s.total],['Almacenamiento','Hasta 4 GiB']])}
    ${note('Una reproducción comprueba la repetibilidad y no agrega evidencia independiente.','shield')}</div>`,'',
    btn('Volver','close','','ghost')+btn('Iniciar réplica','nightReplicate','play','primary'));
};
actions.nightReplicate=b=>nightControl(b,'repeat',{id:night.run.id});

function nightFinding(s){
  const a=s.stats,selection=s.decision.candidate?'1 candidatura exploratoria':'0 candidaturas exploratorias';
  return `<div class="night-result"><b>${selection}</b>
    <span>${s.favorable} de 3 cortes superaron los filtros individuales. ${a.positive} de ${s.evaluated} ensayos interiores tuvieron neto medio positivo en las ventanas observadas. ${s.pruned} se podaron tras la primera.</span></div>`;
}
function nightEvidence(s){
  return `<p>Independiente sin evaluar. ${nightReal(s.config)?'Los cinco contratos son supervivientes conocidos y las fechas ya se estudiaron.':'Estos precios se inventaron para comprobar el procedimiento.'}</p>
    <p>En cinco escenarios de ruido hubo cero candidaturas completas en diez campañas. Con solo dos repeticiones por escenario, el límite superior simultáneo de Wilson ronda el 79 %. La calibración sigue inconclusa.</p>
    ${note('Haría falta congelar la decisión y el código, registrar la prueba, calibrar el error y la potencia y autorizar una muestra nueva. El resultado no habilita operar.','shield')}`;
}
function nightComparison(w){
  const m=w.metrics, rows=[['Elección',m],['Referencia',w.controls.reference.base],['Pasiva',w.controls.passive.base]];
  return dlCard('Tiempo en el mercado',fpTable('Horas, riesgo y operaciones',
    ['Cuenta','Horas activa','Largos','Cortos','Caída más larga','Volatilidad horaria','Factor de beneficio','Ambigüedades'],
    rows.map(([name,a])=>[name,num(a.active_hours,0),a.long,a.short,num(a.drawdown_hours,0)+' h',pc(a.volatility_hourly,3),
      a.profit_factor==null?'No aplica':num(a.profit_factor),a.ambiguities]))+
    `<small>Las horas activas cuentan al menos una posición abierta. Las caídas se miden a cierres horarios. Si una vela alcanza ambas barreras, se supone primero el stop. Los gastos son supuestos y la financiación usa las marcas disponibles o una aproximación registrada.</small>`);
}
function nightBars(rows,max){
  return `<div class="night-bars">${rows.map(([label,n])=>`<div><span>${esc(label)}</span>
    <progress value="${n}" max="${Math.max(1,max)}" aria-label="${esc(label)}"></progress><b>${num(n,0)}</b></div>`).join('')}</div>`;
}
function nightHistogram(scores){
  if(!scores.length) return '<p>Ninguna regla completó las tres ventanas interiores.</p>';
  const min=Math.floor(Math.min(...scores)), max=Math.ceil(Math.max(...scores));
  const step=Math.max(1,Math.ceil((max-min+1)/7));
  const bins=Array.from({length:Math.ceil((max-min+1)/step)},(_,i)=>[`${num(min+i*step,0)} a < ${num(min+(i+1)*step,0)}`,0]);
  scores.forEach(x=>bins[Math.floor((x-min)/step)][1]++);
  return nightBars(bins,Math.max(...bins.map(x=>x[1])));
}
function nightStats(s){
  const a=s.stats, n=s.evaluated, c=s.counts;
  const fold=s.rows.filter(r=>r.stage==='internal'&&r.fold===fp.fold);
  const groups=(map,vary)=>Object.entries(map).map(([k,v])=>{
    const all=s.rows.filter(r=>r.stage==='internal'&&String(r.rule[vary])===k);
    const here=fold.filter(r=>String(r.rule[vary])===k);
    const net=here.reduce((total,x)=>total+x.metrics.net,0)*10000/here.length;
    return [nightFamilies[k]||k+' h',v,all.filter(r=>r.pruned).length,here.length,signed(net)];
  });
  const filters=Object.keys(a.reasons).sort((x,y)=>a.reasons[y]-a.reasons[x]);
  return `<div class="fp-pair">${dlCard('Embudo de los tres cortes',nightBars(['Ensayos interiores','Con puntuación','Admisibles','Elegidos'].map((k,i)=>[k,a.funnel[i]]),n)+
      `<small>${s.pruned} podas tras la primera ventana. El efectivo cubre los cortes que quedaron sin regla elegible.</small>`)}
    ${dlCard('Puntuaciones interiores en pb',nightHistogram(a.scores)+`<small>${a.scores.length} reglas con tres interiores completos. No se asigna una puntuación parcial.</small>`)}</div>
    <div class="fp-pair">
    ${dlCard('Antes y después de gastos',nightBars([['Bruto positivo',a.gross_positive],['Neto positivo',a.positive]],n)+
      `<small>Sobre ${n} ensayos. Media por cuenta observada, incluidos los podados. El neto incorpora los pagos de financiación.</small>`)}
    ${dlCard('Por qué se descartaron',filters.length?fpTable('Filtros aplicados',['Causa','Casos','Primer veto'],filters.map(k=>[s.why[k],a.reasons[k],a.first[k]||0]))+
      `<small>Sobre ${n} ensayos. Cada causa cuenta hasta una vez por ensayo y puede superponerse con otras.</small>`:'<p>Sin descartes.</p>')}
    </div>
    ${dlCard('Familias y temporalidades · Validación interior',fpTable('Cobertura por familia y frecuencia',
      ['Grupo','Ensayos totales','Podas totales','Corte '+(fp.fold+1),'Neto medio del corte · USDT'],[...groups(a.families,'family'),...groups(a.clocks,'step')])+
      `<small>Una regla figura en su familia y en su temporalidad. Se promedian sus ventanas observadas y luego las reglas. Es información interior, sin exteriores para las alternativas descartadas.</small>`)}
    ${dlCard('Trabajo computado',`<div class="fp-pair">${fpFacts([['Propuestas',c.proposals],['Duplicadas o inválidas',c.duplicates+c.invalid],
      ['Lotes',c.batches],['Intentos con controles',c.attempts],['Reglas de salida temporal',a.exits.time||0],['Reglas con barreras',a.exits.atr||0],
      ['Errores e interrupciones',s.errors+s.abandoned]])}
      ${fpFacts([['Ajustes',num(s.fits,0)],['Predicciones',num(s.predictions,0)],['Cierres interiores',num(s.operations,0)],
      ['Simulaciones base',c.base],['Adversas',c.adverse],['De control',c.controls],['Sin fricción o con demora',c.diagnostic]])}</div>
      <p>La primera ronda cubre todas las familias y frecuencias. Las rondas siguientes prueban variantes de las reglas mejor puntuadas y reservan uno de cada cinco lugares para explorar. Solo se usan ventanas interiores.</p>`,btn('Ver límites','nightLimits','info','text'))}`;
}

function nightParams(r){
  return `${nightFamilies[r.family]} · ${dl.models[r.model]}${r.level?(r.model==='ridge'?' α '+r.level:' · '+r.level+' pasos'):''} · ${r.lookback} velas de ${r.step} h · ${r.horizon} h de tenencia · margen ${r.threshold} pb · riesgo ${r.risk_bp} pb · techo ${pc(r.gross_bp/10000,0)} · ${r.exit==='time'?'vencimiento':'stop y objetivo'}`;
}
const nightSelection=(r,s)=>s.selected[r.fold]===r.rule.number?'selected':r.pruned?'pruned':r.eligible?'eligible':'failed';
const nightLabels={selected:'Elegida',pruned:'Podada',eligible:'Admisible sin elegir',failed:'Descartada'};
function nightExplorer(s){
  const field=(label,key,values)=>fpField(label,key,{"":'Todas',...values},'');
  $('#fpPanel').innerHTML=dlCard('Configuraciones · Validación interior',`<div class="fp-selectors">
    ${field('Familia','Family',nightFamilies)}${field('Frecuencia','Step',{1:'1 hora',4:'4 horas'})}
    ${field('Estimador','Model',{rule:'Regla simple',ridge:'Ridge',boost:'Boosting',hist:'Histogramas'})}
    ${field('Estado','State',nightLabels)}</div>
    <div class="between wrap"><label class="field">Número de regla<input id="nightNumber" type="search" inputmode="numeric" placeholder="1 a 5600"></label>
    ${fpField('Orden','Sort',{ordinal:'Orden de propuesta',score:'Mayor puntaje interior',net:'Mayor neto interior'},'ordinal')}
    <span class="small" id="nightMatches" role="status"></span></div>
    <div id="nightTable"></div>
    <small>El neto interior promedia las ventanas que se completaron. Las podas no tienen puntaje. Solo la elección guardada pasa a la evaluación exterior.</small>`);
  for(const field of $$('#fpPanel select,#nightNumber')) field.oninput=()=>nightRows(0);
  nightRows(0);
}
function nightRows(offset){
  const s=fp.report, sort=$('#fpSort').value;
  const match=(k,v)=>!$('#fp'+k).value||$('#fp'+k).value===String(v);
  const inside=s.rows.filter(r=>r.fold===fp.fold&&r.stage==='internal'&&match('Family',r.rule.family)&&match('Step',r.rule.step)&&
    match('Model',r.rule.model)&&match('State',nightSelection(r,s))&&String(r.rule.number).includes($('#nightNumber').value.trim()));
  if(sort==='score') inside.sort((a,b)=>(b.score??-Infinity)-(a.score??-Infinity));
  if(sort==='net') inside.sort((a,b)=>b.metrics.net-a.metrics.net);
  const n=inside.length, rows=inside.slice(offset,offset+20).map(r=>{
    const rule=r.rule, m=r.metrics, choice=nightSelection(r,s);
    return [btn('#'+rule.number,'nightInspect','right','text',`data-value="${r.key}" aria-label="Detalle de la regla ${rule.number}"`)+
      `<small>${rule.step} h · ${nightFamilies[rule.family]}</small>`,dl.models[rule.model],r.periods+' / 3',signed(10000*m.net),
      signed(10000*m.adverse),r.score==null?'Sin puntuar':signed(r.score),nightLabels[choice],choice==='selected'?signed(s.outer[r.fold].net*10000):'Sin evaluar'];
  });
  $('#nightMatches').textContent=n+' de '+s.total/3+' reglas del corte '+(fp.fold+1);
  $('#nightTable').innerHTML=n?fpTable('Reglas del corte',
    ['Regla','Modelo','Ventanas','Neto · USDT','Adverso','Puntaje · pb','Estado','Exterior · USDT'],rows)+`<div class="between night-pager">
      ${btn('Anteriores','nightPage','left','ghost',`data-value="${offset-20}" ${offset?'':'disabled'}`)}<span>${offset+1}–${Math.min(offset+20,n)} de ${n}</span>
      ${btn('Siguientes','nightPage','right','ghost',`data-value="${offset+20}" ${offset+20>=n?'disabled':''}`)}</div>`:
    empty('No hay coincidencias','Cambiá los filtros o borrá el número de regla.','','search');
}
actions.nightPage=(_,v)=>{nightRows(Number(v));$('#nightTable .scroll-table').focus();};
actions.nightInspect=(_,key)=>{
  const s=fp.report,r=s.rows.find(v=>v.key===key), choice=nightSelection(r,s);
  const names={base:'Neto base',stress:'Neto adverso',reference:'Referencia',drawdown:'Caída',turnover:'Rotación',dispersion:'Dispersión',complexity:'Complejidad'};
  const failures=r.reasons.map(([i,_,k])=>[i==null?'Conjunto':'Interior '+(i+1),fpWhy[k]]);
  const m=r.metrics;
  dialog('Regla '+r.rule.number+' · '+nightLabels[choice],`<div class="stack">
    <p>${nightParams(r.rule)}</p>
    ${fpFacts([['Ventanas observadas',r.periods+' de 3'],['Neto medio · USDT',signed(m.net*10000)],
      ['Adverso medio · USDT',signed(m.adverse*10000)],['Exceso medio · USDT',signed(m.excess*10000)],
      ['Cierres',m.count],['Caída máxima',pc(m.drawdown)],['Puntaje interior',r.pruned?'Sin puntuar':fpBp(r.score)],
      ['Evaluación exterior',choice==='selected'?signed(s.outer[fp.fold].net*10000)+' USDT':'Sin evaluar']])}
    ${failures.length?fpTable('Incumplimientos',['Ventana','Filtro'],failures):note(choice==='selected'?'Elegida antes de abrir el exterior.':fpWhy.outscored,'info')}
    ${r.pruned?'':`<h3>Aportes al puntaje</h3>${fpFacts(Object.entries(r.components).map(([k,v])=>[names[k],fpBp(v)]))}`}
    <h3>Variables de entrenamiento</h3><p>${r.rule.columns.map(k=>nightTerms[k]).join(' · ')}</p>
    ${fpFacts([['Ordinal de propuesta',r.rule.ordinal],['Ajustes',r.fits],['Valores calculados',num(r.predictions,0)],['Contabilidad',esc(r.audit)]])}
    </div>`,'dl-help',btn('Volver','close','','ghost')+btn('Ver decisiones','nightInside','right','primary',`data-value="${r.key}"`));
};
actions.nightInside=(_,key)=>{closeDialog();fp.inside=key;fp.tab='decisions';return fpPanel();};
