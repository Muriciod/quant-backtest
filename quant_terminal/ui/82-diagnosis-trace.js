/* La clave solo está disponible al leer una campaña finalizada. */
const calEngines={'0.31.0':'0.31.0 · Referencia','0.32.0':'0.32.0 · Variante'};
const calStages={setup:'Patrón',armed:'Patrón vigente',trigger:'Disparador',side:'Activo y lado',context:'Contexto',
  volume:'Volumen',macd:'MACD',discount:'Descuento',equal:'Pivotes',rsi:'RSI',slope:'Pendiente',
  model:'Modelo',costs:'Umbral económico',secondary:'Rama adicional',opposed:'Conflicto',selected:'Señal aprobada',executed:'Ejecución'};
const calMeaning={propuesta:'Faltó proponer la regla equivalente.',ranking:'Una regla elegible obtuvo un puntaje mayor o ganó el desempate.',
  actividad:'No reunió la cantidad mínima de cierres.',días:'Faltaron días con cierres.',concentración:'Muy pocas operaciones explicaron las ganancias.',
  riesgo:'Falló un límite de riesgo o de ejecución.',neto:'El neto medio no fue positivo.',estrés:'No resistió los costos adversos.',
  consistencia:'Faltaron ventanas interiores positivas.',score:'El puntaje no superó cero.',poda:'El control de riesgo detuvo la evaluación.'};
const calModels={rule:'Regla sin ajuste',boost:'Boosting',ridge:'Ridge',hist:'Histograma'};
const calUtc=t=>Number.isFinite(t)?when(1000*t):'Sin datos';
const calPick=(label,key,values)=>fpField(label,key,{'':'Todas las opciones',...values},cal.filters[key]||'');
const calNumbers=(o,names)=>Object.keys(names||o||{}).filter(k=>o?.[k]>0).map(k=>esc(names?.[k]||k)+' · '+calCount(o[k])).join(' / ')||'Ninguno';
actions.calTrace=(_,name)=>calTrace(name);
actions.calTraceIndex=(_,index)=>calLoad(Number(index));
actions.calFold=(_,index)=>{cal.fold=Number(index);dlRestore(calTraceView);};
actions.calReset=()=>{cal.filters={};dlRestore(calTraceView);};
async function calTrace(name){
  if(!cal.report) await calHome();
  if(!cal.report||!dl.root.isConnected) return;
  const example=cal.report.examples.find(x=>x.case===(name||'both'))||cal.report.examples[0];
  if(!example) return calPage('trace',note('Sin pares completos para inspeccionar.','info'));
  cal.filters={};
  return calLoad(example.index);
}
async function calLoad(index){
  const item=cal.report.examples.find(x=>x.index===index);
  if(!item) return;
  calPage('trace',loading('Leyendo las elecciones y sus controles…'));
  const serial=dl.serial;
  try{
    const pair=cal.id?await calApi('inspect',{id:cal.id,index}):await calApi('example',{index});
    if(serial!==dl.serial) return;
    cal.example=item;cal.pair=pair;cal.fold=0;
    calTraceView();
  }catch(e){if(serial===dl.serial) calPage('trace',note(esc(e.message),'info','warn'));}
}
function calRoute(ver,fold,known){
  const result=cal.pair.engines[ver],f=result.folds[fold],m=f.matches,e=f.eligible_matches;
  const ok=f.loss==='recuperada en el corte',chosen=f.match_rank===1;
  const steps=known?[
    ['Propuesta',calLabel(m,f.stats.done),m>0],
    ['Elegibilidad',m?calLabel(e,m):'No aplica',e>0],
    ['Ranking',f.match_rank?'Puesto '+calCount(f.match_rank):'Sin puesto',chosen],
    ['Exterior',chosen?(ok?'Cumple':'Rechazada'):'No aplica',ok]]:
    [['Ensayos',calCount(f.stats.done),true],['Elegibles',calCount(f.stats.eligible),true],
      ['Elección',f.choice?'Regla':'Efectivo',true],['Candidatura',calYes(result.candidate),!result.candidate]];
  const stop=steps.findIndex(([,v,p])=>!p);
  const reason=known?(calMeaning[f.loss]||(!ok?'Falló el control '+esc(f.loss)+'.':'La regla llegó al exterior y pasó los controles de este corte.')):
    (cal.example.case==='hidden'?'El oráculo conoce el signo oculto. La búsqueda no lo recibe.':'No hay señal plantada. Una candidatura sería un falso positivo.');
  return `<div class="cal-route"><div class="between wrap"><h3>${calEngines[ver]}</h3>
    <span>${msName(f.choice?.rule)}</span></div>
    <ol class="cal-path">${steps.map(([label,value],i)=>`<li class="${stop===i?'stopped':stop<0||i<stop?'passed':''}">
      <span>${icon(i===stop?'info':stop<0||i<stop?'check':'minus',15)}${label}</span><b>${value}</b></li>`).join('')}</ol>
    <p>${reason}</p></div>`;
}
function calTraceView(){
  const x=cal.example,controls=cal.pair.control,known=controls.causal,fold=cal.fold;
  const cases=Object.fromEntries(cal.report.examples.map(e=>[e.case,calCases[e.case]]));
  const repeats=cal.report.examples.filter(e=>e.case===x.case);
  const versions=cal.filters.CalEngine?[cal.filters.CalEngine]:Object.keys(calEngines);
  const table=versions.map(v=>{
    const r=cal.pair.engines[v],f=r.folds[fold];
    return [v,calYes(controls.oracle.profitable),calYes(known?.viable),calYes(r.injected?.success),known?calYes(r.mechanism):'No aplica',
      calYes(r.candidate),known?calYes(r.success):'No aplica',r.cash+' / 3'];
  });
  const cfg=known?known.rule:null,opportunities=controls.opportunities[fold];
  const visible=cfg?`La regla buscada usa ${msName(cfg)}, con horizonte de ${cfg.horizon} barras${cfg.confirm.length?' y confirmación de volumen':''}. Puede construirse con lo observado al cierre.`:
    x.case==='hidden'?'La ventaja está oculta al investigador.':'Este mercado se generó sin ventaja plantada.';
  calPage('trace',`<section class="panel dl-card" id="calTrace">
    <div class="between wrap"><h2>Seguí una señal conocida</h2>${synthetic()}</div>
    <div class="cal-fields">${fpField('Escenario','CalCase',cases,x.case)}
      ${repeats.length>1?fpField('Par y presupuesto','CalRepeat',Object.fromEntries(repeats.map(e=>[e.index,'Par '+(e.index+1)+' · '+calTiers[e.tier]])),x.index):''}
      ${advanced()?calPick('Motor','CalEngine',calEngines):''}</div>
    <div class="between wrap"><p>${calModes[cal.report.preset]} · Par ${x.index+1} · ${calTiers[x.tier]} por motor</p>
      ${choices({0:'Corte 1',1:'Corte 2',2:'Corte 3'},String(fold),'calFold','Corte elegido')}</div>
    <p>${visible} En el exterior de este corte se plantaron <b>${calCount(opportunities.reduce((a,b)=>a+b.count,0))}</b> oportunidades válidas.</p>
    ${versions.map(v=>calRoute(v,fold,known)).join('')}
    <small>De izquierda a derecha se sigue la regla buscada. Otra regla puede ganar la competencia aunque se pierda la señal. La elección queda congelada antes de medir el exterior.</small></section>
    ${dlCard('Los cuatro controles de la campaña',fpTable('Resultados de los tres cortes',
      ['Motor','Oráculo','Regla sola viable','Inyectada','Mecanismo','Candidatura','Recuperación','Cortes en efectivo'],table)+
      '<p>La regla sola usa únicamente información disponible al decidir. La inyectada compite sin premio especial. Solo la búsqueda autónoma puede sumar una recuperación.</p>'+calGlossary())}
    ${advanced()?calInvestigate(versions,fold,known):note('En modo Avanzado podés ver umbrales, horarios UTC, descartes y puntajes.','filter')}`);
  $('#fpCalCase').onchange=e=>calTrace(e.target.value);
  const repeat=$('#fpCalRepeat');
  if(repeat) repeat.onchange=e=>calLoad(Number(e.target.value));
  if(advanced()) for(const el of $$('.cal-page select[id^="fpCal"]')){
    if(el.id==='fpCalCase'||el.id==='fpCalRepeat') continue;
    el.onchange=()=>{cal.filters[el.id.slice(2)]=el.value;dlRestore(calTraceView);};
  }
}
function calMatch(r,withStage=true){
  const f=cal.filters,q=r.rule;
  if(f.CalAsset&&q.asset!=='all'&&q.asset!==f.CalAsset&&q.meta!=='pair') return false;
  if(f.CalDirection&&q.side!=='both'&&q.side!==f.CalDirection.toLowerCase()) return false;
  if(f.CalStep&&q.step!==Number(f.CalStep)||f.CalFamily&&f.CalFamily!==q.family||
    f.CalModel&&f.CalModel!==q.model||f.CalChecks&&Number(f.CalChecks)!==q.confirm.length) return false;
  if(!withStage||!f.CalStage) return true;
  const stages={selected:r.funnel.selected,executed:r.metrics.count,pruned:r.pruned,eligible:r.eligible,
    rejected:!r.eligible,veto:Object.values(r.veto).some(n=>n>0)};
  return !!(stages[f.CalStage]||r.funnel[f.CalStage]);
}
function calRuleRow(r,v,choice){
  const q=r.rule;
  const parts=r.parts?fpFacts(Object.entries(r.parts).map(([k,x])=>[({floor:'Piso',dd:'Caída',dispersion:'Dispersión',complexity:'Complejidad'})[k],fpBp(x)])):
    '<small>No aplica. La poda interrumpió la evaluación.</small>';
  return [v+' · '+r.ordinal,msName(q),esc(calModels[q.model]),calCount(q.confirm.length),
    r.metrics.long+' / '+r.metrics.short,r.score==null?'No aplica':fpBp(r.score),
    choice?.ordinal===r.ordinal?'Elegida':r.eligible?'Elegible':r.pruned?'Poda':esc(r.reasons[0]),
    `<details><summary>Inspeccionar</summary><div class="cal-rule">${parts}
     ${fpFacts([['Contexto',esc(q.context)],['Disparador',esc(q.trigger)],['Segunda rama',q.meta==='pair'?'Cruce EMA8/21 en 5 activos':'No aplica'],
       ['Umbral bruto',calCount((q.step<60?21:15)+q.threshold)+' pb'],['Horizonte',q.horizon+' barras'],
       ['Perfil',esc(q.profile)],['Oportunidades',calCount(r.metrics.opportunities)],['Días',r.metrics.days],
       ['Mínimo de cierres',r.required??'No aplica'],['Neto base',pc(r.net)],['Adverso',pc(r.stress)]])}
     <p>Rechazos de regla · ${esc(r.reasons.join(' · '))||'Ninguno'}</p>
     <p>Vetos operativos · ${calNumbers(r.veto)}</p>
     <p>Embudo · ${calNumbers(r.funnel,msFlowNames)}</p>
     ${alphaHash('Firma interior',r.signature)}<pre>${esc(JSON.stringify(q,null,2))}</pre></div></details>`];
}

function calTraceCells(trace,title,rule=trace.rule){
  const f=cal.filters;
  const cells=trace.cells.filter(c=>(!f.CalDirection||f.CalDirection===c.direction)&&(!f.CalAsset||f.CalAsset===c.asset));
  // El JSON canónico ordena claves alfabéticamente. La tasa depende del paso causal anterior.
  const order=['setup','armed','trigger','side','context',...rule.confirm,'model','costs','secondary','opposed','selected','executed'];
  const rows=cells.map(c=>{
    const x=c.example;
    const labels=order.map(k=>[esc(calStages[k]),['secondary','opposed'].includes(k)&&rule.meta!=='pair'?'No aplica':calCount(c.stages[k]),
      isNum(c.rates[k])?pc(c.rates[k],1):'No aplica',c.first[k]??'No aplica',c.overlap[k]??'No aplica']);
    const time=x?fpFacts([['Abre la vela',calUtc(x.open)],['Cierre y decisión',calUtc(x.available)],
       ['Contexto disponible',calUtc(x.context_available)],['Primera apertura posible',calUtc(x.entry)],
       ['Predicción firmada',x.raw_bp==null?'No aplica':fpBp(x.raw_bp)],['Magnitud alineada',fpBp(x.gross_bp)],
       ['Umbral bruto',fpBp(x.threshold_bp)],['Resultado firmado',fpBp(x.expected_bp)],
       ['Filtros del ejemplo que fallan',esc(x.failed.map(k=>calStages[k]||k).join(' · '))||'Ninguno']]):'Sin ejemplo disponible';
    return `<details><summary>${esc(c.asset+' · '+c.direction)} · ${calCount(c.stages.selected)} aprobaciones · ${calCount(c.stages.executed)} ejecuciones · ${num(c.hours,1)} h de exposición</summary>
      ${fpTable('Flujo de señales por activo y lado',['Etapa','Pasan','Tasa condicional','Primera exclusión','Superpuestos'],labels)}
      <p>Vetos tras la aprobación · ${calNumbers(c.veto)}</p><h4>Ejemplo UTC</h4>${time}</details>`;
  });
  if(!rows.length) return '';
  return `<section class="cal-cells"><h3>${title}</h3>${rows.join('')}
    <details><summary>Huellas del ejemplo</summary>${Object.entries(trace.hashes).map(([k,v])=>alphaHash(({rule:'Configuración',signals:'Señales',accepted:'Órdenes aceptadas',exposure:'Exposición',pnl:'PnL'})[k],v)).join('')}
    ${alphaHash('Cierres',trace.trajectory)}<small>Última etiqueta de entrenamiento en barras · ${trace.trained_until??'No aplica'}</small></details></section>`;
}
function calInvestigate(versions,k,known){
  const f=cal.filters,rows=[],samples=[],totals=[];
  for(const version of versions){
    const fold=cal.pair.engines[version].folds[k],trials=[...fold.trials];
    if(fold.choice&&!trials.some(r=>r.ordinal===fold.choice.ordinal)) trials.push(fold.choice);
    for(const r of trials) if(calMatch(r)) rows.push(calRuleRow(r,version,fold.choice));
    const a=fold.trace;
    if(a&&trials.some(t=>t.ordinal===a.ordinal&&calMatch(t))) samples.push(calTraceCells(a,
      version+' · '+(fold.choice?'Elección':'Ejemplo ante abstención')+' · '+msName(a.rule)));
    totals.push(`<div><h3>${version} · Todas las reglas del corte</h3>
      <p>Primera exclusión · ${calNumbers(fold.first)}</p><p>Con solapamiento · ${calNumbers(fold.overlap)}</p>
      <p>Vetos de cartera · ${calNumbers(fold.execution)}</p>
      <p>Concordancia de signos con la regla causal · ${fold.agreement==null?'No comparable':pc(fold.agreement)}</p></div>`);
  }
  const prices=cal.pair.control.opportunities[k].filter(c=>(!f.CalAsset||f.CalAsset===c.asset)&&(!f.CalDirection||f.CalDirection===c.direction));
  const causal=known?calTraceCells(known.traces[k],'Control causal · Exterior · '+msName(known.rule),known.rule):'';
  const filters=`<div class="cal-fields">
    ${calPick('Dirección','CalDirection',{Long:'Long',Short:'Short'})}
    ${calPick('Activo','CalAsset',Object.fromEntries(assets.map(x=>[x,x])))}
    ${calPick('Temporalidad','CalStep',{15:'15 min',60:'1 h',240:'4 h'})}
    ${calPick('Familia','CalFamily',msFamilies)}
    ${calPick('Modelo','CalModel',calModels)}
    ${calPick('Confirmaciones','CalChecks',{0:'Ninguna',1:'Una',2:'Dos',3:'Tres'})}
    ${calPick('Etapa','CalStage',{setup:'Patrón observado',trigger:'Disparador activo',context:'Superó contexto',confirm:'Superó confirmaciones',model:'Superó modelo',costs:'Superó costos',selected:'Señal aprobada',executed:'Con ejecución',veto:'Con veto de cartera',pruned:'Con poda',eligible:'Elegible',rejected:'Rechazada'})}
    </div>`;
  return dlCard('Configuraciones interiores',filters+`<small>La dirección y el activo filtran el alcance permitido. Los cierres de cada fila son de toda la cartera. En lotes de más de 100 filas se muestran las primeras 20 y la elegida. El ZIP completo guarda todos los ensayos.</small>`+
    (rows.length?fpTable('Reglas del corte',['Motor · orden','Familia','Modelo','Confirm.','Long / Short','Score','Estado','Detalle'],rows):
    note('Sin datos para estos filtros.','filter')),btn('Limpiar filtros','calReset','restart','ghost'))+
    dlCard('Señales y ejecución por lado',`<p>Primera ventana interior de cada motor. Las tasas se condicionan al paso anterior desde el patrón vigente. Un veto de cartera afecta una operación. La exclusión de una regla se calcula después.</p>
      ${samples.join('')||note('Sin traza de muestra para estos filtros.','info')}
      <h3>Ventana exterior · Verdad del generador</h3>${prices.length?fpTable('Oportunidades plantadas',['Activo','Lado','Oportunidades','Primera disponible UTC'],prices.map(c=>[esc(c.asset),esc(c.direction),c.count,calUtc(c.available)])):'Sin oportunidades plantadas para el activo y sentido elegidos.'}
      ${causal||'<small>Sin control causal aplicable a la muestra.</small>'}`)+
    dlCard('Rechazos antes de filtrar',totals.join('')+alphaHash('Sello de las seis elecciones',cal.pair.frozen)+
      Object.entries(cal.pair.panel).map(([clock,hash])=>alphaHash(clock+' min',hash)).join(''));
}
