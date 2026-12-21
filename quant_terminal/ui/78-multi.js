/* ASD-05. Los parámetros económicos de la receta son de solo lectura. */
const multi={source:'asd05',preset:'night',scenario:'positive',quota:4,rev:0};
const multiApi=(action,p={})=>api('multi_'+action,p);
const multiTitle='Multi-Strategy Alpha Discovery';
const multiModes={asd05:'Histórica exploratoria ASD-05',synthetic:'Demostración sintética',calibration:'Calibración de especialistas'};
const multiCases={...alphaScenarios,partial:'Señal en un activo',both:'Señal en ambos sentidos',rare:'Régimen escaso',
  interaction:'Interacción de señales',redundant:'Confirmación redundante',decay:'Degradación',small:'Señal pequeña',stress:'Estrés de costos',gap:'Saltos y liquidación'};
const multiEntry=()=>`<section class="night-entry panel" id="multiEntry">
  <div class="night-glyph">${icon('layers',23)}</div>
  <div><h2>${multiTitle}</h2><p>ASD-05 · Combiná indicadores y estructura en cinco perpetuos. Especialistas Long y Short con margen simulado.</p></div>
  <div class="row wrap">${btn('Historial ASD-05','multiHistory','clock')}${btn(multiTitle,'multiSetup','arrow','primary')}</div></section>`;
const multiHistoryButton=()=>btn('Historial','multiHistory','clock');
actions.multiSetup=()=>multiSetup();
actions.multiHistory=()=>multiHistory();
actions.multiReview=(_,id)=>multiOpen(id);
actions.multiCheck=()=>multiCheck();
function multiRestore(){
  if(dl.screen==='multiHistory') return multiHistory();
  if(dl.screen==='multiRun'&&multi.run) return multiOpen(multi.run.id);
  if(dl.screen==='multiReport'&&msView.report) return multiReport(msView.report.id,true);
  return multiSetup();
}
async function multiSetup(){
  dl.run=null;
  dlShow('multiSetup',loading('Comprobando la receta local…'));
  const serial=dl.serial;
  try{
    const [opt,{items}]=await Promise.all([multiApi('options'),multiApi('history')]);
    if(serial!==dl.serial) return;
    const active=items.find(nightBusy);
    if(active) return multiTrack(active);
    multi.opt=opt;
    multi.primary=items.find(s=>s.config?.source==='asd05'&&!s.parent);
    multiForm();
  }catch(e){
    if(serial===dl.serial) dlShow('multiSetup',empty('No se pudo preparar el plan',esc(e.message),alphaBack()+multiHistoryButton(),'info'));
  }
}
function multiForm(){
  const {source,preset,scenario,opt:o}=multi;
  const real=source==='asd05', cal=source==='calibration', previous=real&&multi.primary;
  const modes=real?{night:alphaPresets.night,intensive:alphaPresets.intensive}:alphaPresets;
  const cases=Object.fromEntries(o.scenarios.map(k=>[k,multiCases[k]||k]));
  const profiles=Object.entries(o.contract.margin.profiles).map(([key,[mode,l,g,a]])=>
    [esc(key),mode==='isolated'?'Aislado':'Cruzado',l+'×',msRatio(g/10000),msRatio(a/10000)]);
  const caption=real?'2021–2022 UTC · Muestra reutilizada de cinco supervivientes. Las tres políticas se eligen antes de medir los exteriores.':
    cal?'Ruido y señales conocidas en 17 escenarios. Cada campaña reducida prueba 60 configuraciones por procedimiento.':
    'Precios ficticios. Practicá sin consumir la primaria. El perfil Prueba usa 63 días y los demás, 730 días.';
  dlShow('multiSetup',`${heading(multiTitle,'ASD-05 · Investigación autónoma local de futuros perpetuos',alphaBack()+multiHistoryButton())}
    <section class="dl-layout" id="multiSetup">
    <div class="stack">
      ${dlCard('Plan de investigación',`<div class="alpha-fields">
        ${fpField('Modalidad','MultiMode',multiModes,source)}
        ${fpField('Perfil de trabajo','MultiPreset',modes,preset)}
        ${source==='synthetic'?fpField('Escenario ficticio','MultiScenario',cases,scenario):''}
        ${fpField('Cuota con exportaciones','MultiQuota',Object.fromEntries([4,8,16,32,64].map(n=>[n,n+' GiB'])),String(multi.quota))}
        </div><p>${caption}</p>
        <div class="row wrap fp-coins">${fpCodes(o.assets)}</div>
        <div class="night-steps"><div><b>${real?'15 min · 1 h · 4 h':cal||preset==='test'?'1 h · 4 h':'5 min a 4 h'}</b><small>Relojes UTC</small></div>
        <div><b>Long y Short</b><small>Juntos o por separado</small></div><div><b>1× a 10×</b><small>Margen simulado</small></div></div>
        <details><summary>12 familias y sus combinaciones</summary><p>${Object.values(msFamilies).join(' · ')}</p>
        <small>Una preparación, un disparador, hasta tres confirmaciones y una salida. Reglas, Ridge, histogramas o boosting. Selector conjunto o individual. Activos fijos.</small></details>
        <details><summary>Perfiles de margen y exposición</summary>
        ${fpTable('Techos de entrada',['Perfil','Modo','Margen','Cartera','Activo'],profiles)}
        <p>Capital por cuenta de 10.000 USDT. Riesgo de 25 pb por posición y 100 pb conjunto. El apalancamiento configurado no multiplica el resultado de un mismo nominal.</p></details>`,tag('v0.31.0','local'))}
      ${dlCard('Límites del estudio',`<p>OHLCV con fills supuestos. Mantenimiento y liquidaciones hipotéticos. Sin acreditación de scalping ni ejecución real. 5 min histórico excluido por una marca ausente en ETH.</p>
        <p>La calibración reducida no demuestra sensibilidad suficiente. Ninguna estrategia está confirmada. Puede haber cero candidaturas.</p>
        ${documentLink('multi-strategy-user-guide.md','Guía y reproducción')}
        ${advanced()?`<details><summary>Contrato y huellas</summary>${alphaHash('Receta',o.recipe)}${alphaHash('Publicación',o.publication)}<pre style="white-space:pre-wrap;overflow-wrap:anywhere">${esc(JSON.stringify(o.contract,null,2))}</pre></details>`:''}`)}
    </div>
    ${dlCard(previous?'Primaria registrada':'Antes de iniciar',previous?`
      ${note('Ya se reservó una primaria. Abrí el diario para revisar o recuperar el trabajo.','clock')}
      ${btn('Abrir primaria','multiReview','right','primary',`data-value="${previous.id}"`)}`:`
      <div id="multiCheck" role="status"></div><div id="multiApproval"></div>
      ${btn(real?'Iniciar Deep Research':cal?'Iniciar calibración':'Iniciar demostración','multiStart','play','primary dl-start','id="multiStart" disabled')}
      <small>Al iniciar aceptás el presupuesto mostrado. Dejá la PC encendida y sin suspensión. El trabajo puede finalizar antes.</small>
      ${alphaHash('Diarios y exportaciones',o.folder)}`,tag(real?'Histórico':'Ficticio',real?'historical':'demo'),'alpha-preflight')}
    </section>`);
  $('#fpMultiMode').onchange=e=>{multi.source=e.target.value;multi.preset=multi.source==='asd05'?'night':'test';dlRestore(multiForm);};
  $('#fpMultiPreset').onchange=e=>{multi.preset=e.target.value;dlRestore(multiForm);};
  $('#fpMultiQuota').onchange=e=>{multi.quota=Number(e.target.value);multiCheck();};
  if($('#fpMultiScenario')) $('#fpMultiScenario').onchange=e=>{multi.scenario=e.target.value;multiCheck();};
  if(previous) $('#fpMultiPreset').disabled=$('#fpMultiQuota').disabled=true;
  else multiCheck();
}
async function multiCheck(){
  const root=$('#multiCheck'),start=$('#multiStart'),accept=$('#multiApproval'),rev=++multi.rev;
  const {source,preset,scenario,quota}=multi;
  const config=source==='synthetic'?{source,scenario,quota}:{source,quota};
  const payload={config,budget:{preset}};
  start.disabled=true;
  accept.innerHTML='';
  multi.plan=null;
  root.innerHTML=loading(source==='asd05'?'Verificando archivos locales sin simular…':'Comprobando recursos…');
  try{
    const {budget:b,hardware:h,proof:p}=await multiApi('check',payload);
    if(!root.isConnected||rev!==multi.rev) return;
    const cal=source==='calibration', n=cal?({test:1,balanced:2,night:200,intensive:200})[preset]*17:b.trials;
    root.innerHTML=`<div class="stack">
      <div class="row positive">${icon('verified')}<b>${p?p.months+' registros mensuales verificados':'Datos ficticios · Equipo preparado'}</b></div>
      ${p?`<small>Binance USDⓈ-M · Negociación, marcas y financiación. ${p.enabled.join(' · ')}. Marca de apertura aproximada para pagos.</small>`:''}
      <div class="alpha-target">${metric(cal?'Máximo de campañas':'Objetivo registrado',num(n,0),cal?'según tiempo disponible':'configuraciones × corte')}

        ${metric('Tiempo activo',nightClock(b.seconds),cal?'calibración reducida':'techo de 120.000 intentos')}</div>
      ${fpFacts([['CPU acumulada',nightClock(b.cpu)],['Procesos de cálculo',cal?'1 × 1 hilo':b.workers+' × 1 hilo'],
        ['RAM máxima',alphaSize(b.ram)],['Disco libre',alphaSize(h.free)],['Cuota',alphaSize(b.output)],['Reserva',alphaSize(b.reserve)]])}
      <small>El objetivo se basa en una medición ficticia. Un corte incompleto impide declarar una candidatura.</small></div>`;
    multi.plan={config,budget:{preset,trials:b.trials,accepted:true}};
    if(quota>4){
      accept.innerHTML=`<label class="row"><input type="checkbox" id="multiDisk">Acepto ampliar la cuota a ${quota} GiB.</label>`;
      $('#multiDisk').onchange=e=>{start.disabled=!e.target.checked;};
    }else start.disabled=false;
  }catch(e){
    if(root.isConnected&&rev===multi.rev) root.innerHTML=note(esc(e.message),'info','warn')+btn('Volver a comprobar','multiCheck','restart','text');
  }
}

async function multiControl(b,action,payload){
  const serial=dl.serial;
  await pending(b,async()=>{
    const s=await multiApi(action,payload);
    if(serial!==dl.serial) return;
    closeDialog();
    return multiTrack(s);
  });
}
actions.multiStart=b=>{
  if(!multi.plan||b.disabled&&$('#multiDisk')&&!$('#multiDisk').checked) return;
  if(multi.preset==='intensive'){
    return dialog('Confirmar Intensivo','<p>Hasta 24 h activas y 72 h de CPU. El techo histórico se mantiene en 120.000 intentos. No extiende otra campaña.</p>','',
      btn('Volver','close','','ghost')+btn('Iniciar 24 h','multiConfirm','play','primary'));
  }
  return multiControl(b,'start',multi.plan);
};
actions.multiConfirm=b=>multiControl(b,'start',{config:multi.plan.config,budget:{...multi.plan.budget,confirmed:true}});
actions.multiExit=(b,mode)=>pending(b,()=>multiApi('exit',{id:b.dataset.id,mode}));
actions.multiClose=()=>nightCloseDialog('multi');
actions.multiPause=b=>multiControl(b,'pause',{id:multi.run.id});
actions.multiResume=b=>multiControl(b,'resume',{id:multi.run.id});
actions.multiCancel=()=>dialog('Detener definitivamente','<p>El diario se conserva incompleto. No podrás reanudarlo ni sustituir una primaria detenida. Para continuar más tarde elegí Pausar.</p>','',
  btn('Volver','close','','ghost')+btn('Detener','multiStop','stop','danger'));
actions.multiStop=b=>multiControl(b,'cancel',{id:multi.run.id});
actions.multiRepeat=async(_,id)=>{
  const s=await multiApi('status',{id}),b=s.budget;
  dialog('Reproducción con presupuesto propio',`<p>Se repetirá la receta de #${dlName(s)} en un diario nuevo. Esto no añade evidencia independiente.</p>
    ${fpFacts([['Perfil',alphaPresets[b.preset]],['Tiempo de CPU',nightClock(b.cpu)],['Ensayos',num(s.total,0)],['Cuota',alphaSize(b.output)]])}`,'',
    btn('Volver','close','','ghost')+btn(b.preset==='intensive'?'Confirmar réplica de 24 h':'Iniciar réplica','multiReplica','play','primary',`data-value="${id}"`));
};
actions.multiReplica=(b,id)=>multiControl(b,'repeat',{id,accepted:true,confirmed:true});
async function multiHistory(){
  dlShow('multiHistory',loading('Consultando diarios privados…'));
  const serial=dl.serial,{items}=await multiApi('history');
  if(serial!==dl.serial) return;
  const rows=items.map(s=>!s.config?[dlName(s),'—',esc(s.error),'—',dlBadge(s.state),'—','Bloqueado']:
    [btn('#'+dlName(s),'multiReview','right','text',`data-value="${s.id}"`),when(Date.parse(s.created)),
    (s.parent?'Réplica · ':'')+multiModes[s.config.source]+`<small>${alphaPresets[s.budget.preset]}</small>`,
    s.total?num(s.done,0)+' / '+num(s.total,0):s.supplement_done+' diagnósticos',dlBadge(s.state),
    s.state==='completed'&&!s.parent&&!items.some(i=>i.parent===s.id)?btn('Reproducir','multiRepeat','restart','text',`data-value="${s.id}"`):'—',
    s.state==='completed'&&s.config.source!=='calibration'?calAuditButton(s.id):'No aplica']);
  dlShow('multiHistory',heading('Historial ASD-05','Abrí un diario para recuperar una pausa o revisar los resultados.',
    alphaBack()+btn('Actualizar','multiHistory','restart')+btn('Nuevo plan','multiSetup','moon','primary'))+
    `<section class="panel" id="multiHistory">${rows.length?fpTable('Campañas locales',['Diario','Inicio','Modalidad','Avance','Estado','Réplica','Solo lectura'],rows):note('Todavía no hay campañas ASD-05.','info')}</section>`+
    calEntry());
}
async function multiOpen(id){
  dlShow('multiRun',loading('Leyendo el diario…'));
  const serial=dl.serial,s=await multiApi('status',{id});
  if(serial===dl.serial) return multiTrack(s);
}
function multiTrack(s){
  multi.run=s;
  if(s.state==='completed') return multiReport(s.id);
  dlShow('multiRun',`<section class="stack" id="multiRun">
    ${heading(multiTitle,multiModes[s.config.source]+' · #'+dlName(s),multiHistoryButton()+btn('Actualizar','multiReview','restart','',`data-value="${s.id}"`))}
    <section class="panel dl-card"><div class="between wrap"><h2 id="multiPhase" role="status"></h2><div class="row wrap" id="multiActions"></div></div>
      <progress max="1" id="multiProgress" aria-label="Progreso de la fase"></progress>
      <div id="multiCounters" class="fp-band"></div><div id="multiNotice" role="alert"></div></section>
    <div class="dl-layout">${dlCard('Trabajo registrado','<div class="stack" id="multiStats"></div>')}
      ${dlCard('Recursos y puntos de control','<div id="multiUsage"></div>'+note('Los resultados exteriores siguen cerrados hasta terminar. Dejá la PC encendida y sin suspensión.','shield'))}</div></section>`);
  multiRefresh(s);
}
function multiRefresh(s){
  const root=$('#multiRun');
  if(!root||multi.run.id!==s.id) return;
  multi.run=s;
  const busy=nightBusy(s),a=s.stats,cal=s.phase==='supplement'||!s.total;
  if(root.dataset.state!==s.state) $('#multiActions').innerHTML=busy?
    btn('Minimizar','nightMinimize','down')+btn('Cerrar ventana','multiClose','moon')+
    btn('Pausar','multiPause','pause','primary',s.state==='running'?'':'disabled')+btn('Detener','multiCancel','stop','ghost'):
    dlPaused(s)?btn('Reanudar','multiResume','play','primary')+btn('Detener','multiCancel','stop','ghost'):btn('Volver al plan','multiSetup','left');
  root.dataset.state=s.state;
  root.dataset.done=s.done;
  const n=cal?s.supplement_done:s.done,goal=cal?s.supplement_limit:s.total;
  $('#multiPhase').innerHTML=dlBadge(s.state)+' '+(cal&&s.phase!=='report'?'Calibración de especialistas':alphaPhases[s.phase])+
    (cal||s.fold==null?'':' · Corte '+(s.fold+1));
  $('#multiProgress').value=n/goal;
  $('#multiCounters').innerHTML=metric(cal?'Calibración':'Búsqueda interior',num(n,0)+' / '+num(goal,0),pc(n/goal,1))+
    metric('Intentos',num(a.internal_dispatches,0),'Techo histórico · 120.000')+metric('Tiempo activo',nightClock(s.usage.seconds),'CPU '+nightClock(s.usage.cpu))+
    metric('Tiempo estimado',s.eta==null?'Por determinar':nightClock(s.eta),cal?'para el máximo de calibración':'hasta cerrar interiores');
  const msg={paused:'Pausa guardada. El presupuesto se conserva.',interrupted:'Interrupción detectada. Se verificará el prefijo al reanudar.',
    cancelled:'Campaña cancelada e incompleta.',limited:'Presupuesto agotado. Campaña incompleta.',pausing:'Guardando el trabajo en curso…',stopping:'Deteniendo trabajadores…'}[s.state];
  $('#multiNotice').innerHTML=(s.finished?note(s.config.source==='asd05'?'Búsqueda histórica completada':'Búsqueda ficticia completada','verified'):'')+
    (msg||s.error?note(esc([msg,s.error].filter(Boolean).join(' ')),'info','warn'):'');
  $('#multiStats').innerHTML=fpFacts([['Propuestas',a.proposed],['Reglas distintas',a.unique],['Podas',a.pruned],['Elegibles',a.eligible],
    ['Ajustes',a.fits],['Aciertos de caché',a.hits],['Predicciones',num(a.predictions,0)],['Último guardado',when(Date.parse(s.updated))]])+
    (a.done?`<h3>Familias</h3>${msFacts(a.families,msFamilies)}<h3>Especialistas y frecuencias</h3>${msFacts(a.assets,{all:'Generalista'})}${msFacts(a.steps,{5:'5 min',15:'15 min',60:'1 h',240:'4 h'})}`:'');
  $('#multiUsage').innerHTML=alphaUsage(s);
  if(!busy) return;
  const serial=dl.serial;
  dl.timer=setTimeout(async()=>{
    try{
      const next=await multiApi('status',{id:s.id});
      if(serial!==dl.serial) return;
      if(next.state==='completed') await multiTrack(next); else multiRefresh(next);
    }catch(e){if(serial===dl.serial) $('#multiNotice').innerHTML=note(esc(e.message),'info','warn');}
  },1500);
}
