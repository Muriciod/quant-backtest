/* CAL-032 · El diagnóstico no expone operaciones, precios ni ejecuciones históricas nuevas. */
const calApi=(action,p={})=>api('cal_'+action,p);
const calTitle='Diagnóstico del investigador';
const calModes={test:'Comprobación breve',night:'Calibración nocturna',pilot:'Piloto publicado'};
const calTabs={compare:'Comparación',trace:'Señal paso a paso',setup:'Nueva comprobación',history:'Historial',audit:'Auditoría ASD-05'};
const cal={preset:'test',workers:2,revision:0,fold:0,filters:{},history:[]};
const calAuditButton=id=>btn('Auditar','calAudit','verified','text',`data-value="${esc(id)}"`);
const calEntry=()=>`<section class="night-entry panel cal-entry" id="calEntry">
  <div class="night-glyph">${icon('search',23)}</div>
  <div><h2>${calTitle}</h2><p>Compará las versiones 0.31 y 0.32. Seguí una señal conocida desde la propuesta hasta la decisión.</p></div>
  <div class="row wrap">${btn('Historial CAL-032','calHistory','clock')}${btn('Abrir diagnóstico','calHome','arrow','primary')}</div></section>`;
const calBack=()=>btn('Volver al diagnóstico','calHome','left');
const calCount=x=>num(x,0);
const calLabel=(a,b)=>calCount(a)+' / '+calCount(b);
const calExportButtons=(full=false)=>`<div class="row wrap">
  ${btn('Exportar ZIP compacto','calExport','download','primary','data-value="report"')}
  ${full?btn('Exportación completa','calExport','download','ghost','data-value="full"'):''}
  <div class="cal-transfer" role="status" id="calTransfer"></div></div>`;
function calPage(tab,body,reset=true){
  cal.tab=tab;
  dl.run=null;
  dlShow('cal'+tab,`<section class="stack cal-page" id="calPage">
    ${heading(calTitle,'CAL-032 · Descubrimiento de señales en cinco futuros perpetuos',
      alphaBack()+documentLink('guia-cal-032.md','Guía del diagnóstico'))}
    <div class="between wrap cal-nav">${choices(calTabs,tab,'calTab','Diagnóstico del investigador','tabs')}
      ${tab==='run'?tag('Proceso local','local'):''}</div>
    <div id="calBody" class="stack">${body}</div>
    </section>`,reset);
}
function calRestore(){
  if(cal.tab==='run'&&cal.run) return calOpen(cal.run.id);
  if(cal.tab==='trace'&&cal.example) return calTraceView();
  if(cal.tab==='audit'&&cal.audit) return calAuditView();
  if(cal.tab==='compare'&&cal.report) return calCompare();
  return calTab(cal.tab);
}
function calTab(tab){
  if(tab==='trace') return calTrace();
  if(tab==='setup') return calSetup();
  if(tab==='history') return calHistory();
  if(tab==='audit') return calAudit();
  return cal.report?calCompare():calHome();
}
actions.calTab=(_,tab)=>calTab(tab);
actions.calHome=()=>calHome();
actions.calHistory=()=>calHistory();
actions.calOpen=(_,id)=>calOpen(id);
actions.calSetup=()=>calSetup();
actions.calFolder=()=>calApi('folder');
actions.calExit=(b,mode)=>pending(b,()=>calApi('exit',{id:b.dataset.id,mode}));
actions.calClose=()=>nightCloseDialog('cal');
actions.calExport=(b,kind)=>pending(b,async()=>{
  const audit=cal.tab==='audit',root=$('#calTransfer');
  const action=audit?'archive':cal.id?'export':'share';
  const payload=audit?{hash:cal.audit.result_hash}:{full:kind==='full',...(cal.id?{id:cal.id}:{})};
  const file=await calTransfer(root,'Exportación',()=>calApi(action,payload));
  if(!root.isConnected) return;
  root.innerHTML=`<div class="row wrap"><strong>${bytes(file.bytes)} · ${esc(file.path.split(/[\\/]/).pop())}</strong>
    ${btn('Abrir carpeta','calFolder','folder','ghost')}</div>${advanced()?alphaHash('SHA-256 del ZIP',file.sha256):''}`;
});
async function calTransfer(root,title,request){
  root.innerHTML=`<span>${title} en curso</span> <progress aria-label="${title}"></progress>`;
  let timer,working=true;
  const refresh=async()=>{
    try{
      const s=await calApi('transfer');
      if(working&&root.isConnected&&s.state==='running'){
        root.innerHTML=`<span>${title} · ${calLabel(s.done,s.total)} · pendientes ${calCount(s.total-s.done)}</span>
          <progress value="${s.done}" max="${s.total}" aria-label="${title}"></progress>`;
      }
    }catch(e){
      if(working&&root.isConnected) root.innerHTML=note('Sin lectura del avance. Esperando el resultado…','clock');
    }finally{if(working&&root.isConnected) timer=setTimeout(refresh,700);}
  };
  timer=setTimeout(refresh,350);
  try{return await request();}
  catch(e){if(root.isConnected) root.innerHTML=note(esc(e.message),'info','warn');throw e;}
  finally{working=false;clearTimeout(timer);}
}
async function calSetup(){
  calPage('setup',loading('Consultando trabajos guardados…'));
  const serial=dl.serial;
  try{
    const [{items},opts]=await Promise.all([calApi('history'),calApi('options')]);
    if(serial!==dl.serial) return;
    cal.options=opts;cal.history=items;
    const active=items.find(nightBusy);
    if(active) return calTrack(active);
    calForm();
  }catch(e){if(serial===dl.serial) calPage('setup',note(esc(e.message),'info','warn'));}
}
function calForm(){
  const large=cal.preset==='night', prior=cal.history.find(r=>r.config?.preset==='night');
  const scope=large?'200 campañas por escenario principal y tres presupuestos en un mismo mercado de 730 días. La prueba de escala se hace una sola vez.':'Tres mercados ficticios con flujo bidireccional, ruido independiente y una señal oculta. Sirve para comprobar la instalación.';
  const hours=large?{28800:'8 horas',21600:'6 horas',14400:'4 horas',7200:'2 horas'}:{180:'3 minutos',120:'2 minutos',90:'90 segundos'};
  const quota=large?{4096:'4 GiB',6144:'6 GiB',8192:'8 GiB'}:{256:'256 MiB',512:'512 MiB',1024:'1 GiB'};
  calPage('setup',`<div class="dl-layout" id="calSetup">
    ${dlCard('Elegí el alcance',`${choices(calModesForStart(),cal.preset,'calMode','Duración del trabajo')}
      <p>${scope}</p><div class="cal-fields">
      ${fpField('Trabajadores como máximo','CalWorkers',{1:'1 trabajador',2:'2 trabajadores'},cal.workers)}
      ${fpField('Tiempo activo máximo','CalSeconds',hours,cal.seconds||cal.options.profiles[cal.preset].seconds)}
      ${fpField('Cuota con exportaciones','CalQuota',quota,cal.quota||cal.options.profiles[cal.preset].quota)}
      </div>${note(large?'La muestra nocturna se reserva al iniciar. Si se agota el tiempo, se conserva lo completado sin agregar ensayos. Un solo par a escala completa deja la aptitud pendiente.':'La prueba breve se puede repetir. No consume la muestra nocturna.','info')}
      <p>Ambos motores reciben los mismos precios ficticios, capital, costos y límites. Ninguna elección se convierte en una orden real.</p>
      <div class="row wrap">${fpCodes(assets)}</div>
      ${advanced()?alphaHash('Receta',cal.options.recipe)+alphaHash('Protocolo',cal.options.protocol):''}`,synthetic())}
    ${dlCard('Antes de iniciar',large&&prior?`${note('Ya existe una reserva nocturna. Abrí el diario para consultar su estado.','clock')}
        ${btn('Abrir trabajo','calOpen','right','primary',`data-value="${prior.id}"`)}`:
        `<div id="calPlan" class="stack" role="status"></div>
        ${btn(large?'Revisar inicio nocturno':'Iniciar comprobación','calStart',large?'moon':'play','primary dl-start','id="calStart" disabled')}
        <small>No se descarga información. Si cerrás la ventana podés dejar el trabajo en segundo plano.</small>`,tag('0.31.0 y 0.32.0','local'),'alpha-preflight')}
  </div>`);
  if(!$('#calPlan')) return;
  $('#fpCalWorkers').onchange=e=>{cal.workers=Number(e.target.value);calCheck();};
  $('#fpCalSeconds').onchange=e=>{cal.seconds=Number(e.target.value);calCheck();};
  $('#fpCalQuota').onchange=e=>{cal.quota=Number(e.target.value);calCheck();};
  calCheck();
}
const calModesForStart=()=>({test:calModes.test,night:calModes.night});
actions.calMode=(_,value)=>{cal.preset=value;cal.seconds=cal.quota=null;dlRestore(calForm);};
actions.calCheck=()=>calCheck();
async function calCheck(){
  const preset=cal.preset,large=preset==='night',r=++cal.revision,root=$('#calPlan'),start=$('#calStart');
  cal.plan=null;start.disabled=true;
  root.innerHTML=loading('Midiendo recursos del equipo…');
  const config={workers:cal.workers,seconds:Number($('#fpCalSeconds').value),quota:Number($('#fpCalQuota').value)};
  try{
    const {budget:b,hardware:h}=await calApi('check',{budget:{preset},config});
    if(!root.isConnected||r!==cal.revision) return;
    const estimate=large?(b.workers===2?'3–6 h':'5–8 h'):(b.workers===2?'15–45 s':'25–65 s');
    root.innerHTML=`<div class="alpha-target">${metric('Duración estimada',estimate,'según carga y densidad')}
      ${metric('Pares previstos',calCount(b.pairs),calCount(b.trials/2)+' ensayos por motor')}</div>
      ${fpFacts([['Tope de tiempo',nightClock(b.seconds)],['CPU acumulada',nightClock(b.cpu)],
        ['Trabajadores',b.workers+' × 1 hilo'],['RAM disponible',alphaSize(h.available)],['RAM máxima',alphaSize(b.ram)],
        ['Espacio libre',alphaSize(h.free)],['Cuota total',alphaSize(b.output)],['Reserva',alphaSize(b.reserve)]])}
      ${large&&b.seconds<21600?note('Con este tope el plan nocturno podría quedar incompleto.','clock','warn'):''}`;
    cal.plan={config,budget:{preset,trials:b.trials,accepted:true}};
    start.disabled=false;
  }catch(e){
    if(root.isConnected&&r===cal.revision) root.innerHTML=note(esc(e.message),'info','warn')+btn('Volver a medir','calCheck','restart');
  }
}
actions.calStart=b=>{
  if(!cal.plan||b.disabled) return;
  if(cal.preset==='night') return dialog('Iniciar calibración nocturna',
    `<p>Se reserva una única muestra sintética de 2.017 pares. Máximo de ${nightClock(cal.plan.config.seconds)} y ${alphaSize(cal.plan.config.quota)}. Podés pausar y continuar. Si detenés el trabajo definitivamente, esa reserva se considera consumida.</p>`,'',
    btn('Volver','close','','ghost')+btn('Confirmar inicio nocturno','calConfirm','moon','primary'));
  return calControl(b,'start',cal.plan);
};
actions.calConfirm=b=>calControl(b,'start',{...cal.plan,budget:{...cal.plan.budget,confirmed:true}});
actions.calPause=b=>calControl(b,'pause',{id:cal.run.id});
actions.calResume=b=>calControl(b,'resume',{id:cal.run.id});
actions.calStop=()=>dialog('Detener definitivamente','<p>El diario conservará los gastos y el avance. Para continuar más tarde, elegí Pausar.</p>','',
  btn('Volver','close','','ghost')+btn('Detener trabajo','calCancel','stop','danger',`data-value="${cal.run.id}"`));
actions.calCancel=(b,id)=>calControl(b,'cancel',{id});
function calControl(b,action,payload){
  const serial=dl.serial;
  return pending(b,async()=>{
    const s=await calApi(action,payload);
    if(serial===dl.serial){closeDialog();calTrack(s);}
  });
}

async function calHistory(){
  calPage('history',loading('Leyendo el historial local…'));
  const serial=dl.serial;
  try{
    const {items}=await calApi('history');
    if(serial!==dl.serial) return;
    const rows=items.map(s=>s.config?[btn('#'+dlName(s),'calOpen','right','text',`data-value="${s.id}"`),when(Date.parse(s.created)),
      calModes[s.config.preset],calLabel(...s.progress.calibration),dlBadge(s.state),nightClock(s.usage.seconds)]:
      [dlName(s),'Sin datos','Bloqueado','Sin datos',dlBadge(s.state),esc(s.error)]);
    calPage('history',dlCard('Trabajos en este equipo',rows.length?fpTable('Historial CAL-032',['Diario','Inicio UTC','Plan','Pares','Estado','Tiempo activo'],rows):
      note('Todavía no se inició ninguna comprobación local.','clock'),btn('Nueva comprobación','calSetup','play','primary'))+
      dlCard('Campañas anteriores','<p>La auditoría de ASD-05 verifica los resultados guardados sin volver a simular precios. Requiere el informe compacto y su diario.</p>',
       btn('Historial ASD-05','multiHistory','clock')));
  }catch(e){if(serial===dl.serial) calPage('history',note(esc(e.message),'info','warn'));}
}
async function calOpen(id){
  calPage('run',loading('Comprobando el estado…'));
  const serial=dl.serial;
  try{
    const s=await calApi('status',{id});
    if(serial===dl.serial) return calTrack(s);
  }catch(e){if(serial===dl.serial) calPage('run',note(esc(e.message),'info','warn'));}
}
function calTrack(s){
  cal.run=s;
  if(s.state==='completed') return calHome(s.id);
  calPage('run',`<section class="panel dl-card" id="calRun">
    <div class="between wrap"><h2 id="calState" role="status"></h2><div id="calActions" class="row wrap"></div></div>
    <div id="calMeters" class="cal-meters"></div>
    <div id="calNotice" role="alert"></div></section>
    <div class="dl-layout">${dlCard('Actividad y presupuesto','<div id="calStats"></div>')}
      ${dlCard('Recursos del equipo','<div id="calUsage"></div>',tag('Cálculo local','local'))}</div>`);
  calRefresh(s);
}
const calPhase={prepare:'Preparación de paneles',search:'Búsqueda de reglas',calibration:'Calibración por pares',report:'Verificación final'};
function calRefresh(s){
  const root=$('#calRun');
  if(!root||s.id!==cal.run.id) return;
  cal.run=s;
  const active=nightBusy(s);
  if(root.dataset.state!==s.state){
    $('#calActions').innerHTML=active?
      btn('Minimizar','nightMinimize','down')+btn('Cerrar ventana','calClose','moon')+
      btn('Pausar','calPause','pause','primary',s.state==='running'?'':'disabled')+btn('Detener','calStop','stop','ghost'):
      dlPaused(s)?btn('Reanudar','calResume','play','primary')+btn('Detener','calStop','stop','ghost'):calBack();
    root.dataset.state=s.state;
  }
  root.dataset.done=s.progress.search[0];
  $('#calState').innerHTML=dlBadge(s.state)+' '+calModes[s.config.preset]+' · #'+dlName(s);
  $('#calMeters').innerHTML=Object.entries(calPhase).map(([key,label])=>{
    const [n,total]=s.progress[key];
    return `<div class="dl-meter ${s.phase===key&&active?'current':''}">
      <div class="between wrap"><b>${label}</b><span>${calLabel(n,total)} · pendientes ${calCount(total-n)}</span></div>
      <progress aria-label="${label}" max="${total}" value="${n}"></progress></div>`;
  }).join('');
  const msg={paused:'Pausa guardada. Se conserva el consumo.',pausing:'Terminando los lotes en curso…',
    stopping:'Cerrando los trabajadores…',cancelled:'Trabajo incompleto. Se conserva el diario.',
    limited:'Presupuesto agotado. Dictamen de aptitud bloqueado.',failed:'No se puede validar la muestra.'}[s.state];
  $('#calNotice').innerHTML=note(esc([msg,s.error].filter(Boolean).join(' ')||
    'Las elecciones permanecen cerradas hasta verificar el último par. Podés usar otras secciones mientras tanto.'),'info',s.error?'warn':'');
  $('#calStats').innerHTML=fpFacts([['Etapa',calPhase[s.phase]],['Intentos con reintentos',calCount(s.attempts)],
    ['Propuestas brutas',calCount(s.proposed)],['Tiempo activo',nightClock(s.usage.seconds)],
    ['Tiempo restante estimado',active?(s.eta==null?'Sin estimación fiable':nightClock(s.eta)):'No aplica'],
    ['Último registro',when(Date.parse(s.updated))]])+btn('Verificar estado','calOpen','restart','text',`data-value="${s.id}"`);
  $('#calUsage').innerHTML=alphaUsage(s);
  if(!active) return;
  const serial=dl.serial;
  dl.timer=setTimeout(async()=>{
    try{
      const next=await calApi('status',{id:s.id});
      if(serial!==dl.serial) return;
      if(next.state==='completed') await calTrack(next);else calRefresh(next);
    }catch(e){if(serial===dl.serial) $('#calNotice').innerHTML=note(esc(e.message),'info','warn');}
  },1200);
}
