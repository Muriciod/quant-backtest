async function nightOpen(id){
  dl.run=null;
  dlShow('nightRun',loading('Abriendo la investigación guardada…'));
  const serial=dl.serial;
  try{
    const s=await nightApi('status',{id});
    if(serial===dl.serial) nightTrack(s);
  }catch(e){
    if(serial===dl.serial) dlShow('nightHistory',empty('No se pudo abrir el diario',esc(e.message),nightHistoryButton(),'info'));
  }
}
async function nightHistory(){
  dlShow('nightHistory',loading('Consultando diarios nocturnos…'));
  const serial=dl.serial;
  const {items}=await nightApi('history');
  if(serial!==dl.serial) return;
  const rows=items.map(s=>s.state==='corrupt'?[dlName(s),'—',esc(s.error),'—','—',dlBadge(s.state)]:
    [nightView(s,'#'+dlName(s)),when(Date.parse(s.created)),nightTitle(s.config)+
      `<small>${s.parent?'Réplica de '+esc(s.parent.slice(0,8).toUpperCase()):nightReal(s.config)?'Primaria · 2021–2022':esc(nightScenarios[s.config.scenario])}</small>`,
      s.done+' / '+s.total,nightClock(s.usage.seconds),dlBadge(s.state)]);
  dlShow('nightHistory',`${heading('Historial nocturno','ASD-03 · Abrí una investigación por su identificador. Las pausas se conservan hasta que elijas continuar.',
    fpBack()+btn('Actualizar','nightHistory','restart')+btn('Investigación nocturna','nightSetup','moon','primary'))}
    <section class="panel" id="nightHistory">${rows.length?
      fpTable('Investigaciones nocturnas guardadas',['Diario','Inicio','Modalidad','Ensayos','Tiempo activo','Estado'],rows):
      empty('Todavía no hay campañas nocturnas','Al iniciar una campaña vas a poder abrir su diario desde acá.','','moon')}</section>
    ${note('Los resultados, incluso los rechazos, quedan en este equipo. Cada réplica conserva la primaria y utiliza otro diario.','shield')}`);
}
async function nightControl(b,action,payload){
  const serial=dl.serial;
  await pending(b,async()=>{
    const s=await nightApi(action,payload);
    nightUpdate(s);
    if(serial!==dl.serial) return;
    closeDialog();
    nightTrack(s);
  });
}
actions.nightPause=b=>nightControl(b,'pause',{id:night.run.id});
actions.nightResume=b=>nightControl(b,'resume',{id:night.run.id});
actions.nightExtend=b=>nightControl(b,'resume',{id:night.run.id,budget:{preset:'night',profile:night.run.budget.profile}});
actions.nightCancel=()=>dialog('Detener investigación',`<p>El diario quedará incompleto y no se podrá reanudar. Los resultados exteriores seguirán cerrados.</p>
  <p>Elegí Pausar si querés continuar más adelante.</p>`,'',btn('Volver','close','','ghost')+btn('Detener definitivamente','nightStop','stop','danger'));
actions.nightStop=b=>nightControl(b,'cancel',{id:night.run.id});
actions.nightMinimize=()=>nightApi('minimize');
actions.nightClose=()=>nightCloseDialog();

async function nightCloseDialog(study='night'){
  try{
    const v2=study==='alpha', multi=study==='multi', cal=study==='cal';
    const s=await (cal?calApi:multi?multiApi:v2?alphaApi:nightApi)('status');
    if(!nightBusy(s)) {toast('El investigador ya se detuvo. Podés cerrar la ventana.');return;}
    const choice=(label,key,glyph,cls='')=>btn(label,study+'Exit',glyph,cls,`data-value="${key}" data-id="${s.id}"`);
    dialog('Investigación en curso',`<div class="stack">
      <p>${cal?'CAL-032':multi?'ASD-05':v2?'ASD-04':'ASD-03'} · #${dlName(s)} · ${cal?s.progress.search.join(' de '):s.done+' de '+s.total} ensayos interiores.</p>
      ${choice('Cerrar ventana y seguir','continue','moon','primary')}
      <small>El investigador sigue en esta PC. Dejala encendida y sin suspensión. Abrí la terminal de nuevo para ver el estado.</small>
      ${choice('Pausar y salir','pause','pause')}
      <small>Deja de enviar trabajos y conserva el avance para reanudarlo.</small>
      ${choice('Detener y salir','cancel','stop','danger')}
      <small>La campaña quedará incompleta y no se podrá reanudar.</small>
      </div>`,'night-close',btn('Volver a la terminal','close','left','ghost'));
  }catch(e){toast(e.message,true);}
}
window.nightCloseDialog=nightCloseDialog;
actions.nightExit=(b,mode)=>pending(b,()=>nightApi('exit',{id:b.dataset.id,mode}));

function nightUsage(s){
  const b=s.budget, u=s.usage;
  const meter=(name,value,cap,amount)=>`<div class="dl-meter"><div class="between wrap"><span>${name}</span><b>${amount}</b></div>
    <progress max="${cap}" value="${Math.min(value,cap)}" aria-label="${name}"></progress></div>`;
  const ceiling=b.preset==='test'?900:28800;
  return `<div class="dl-budget-use">
    ${meter('Trabajo activo',u.seconds,ceiling,nightClock(u.seconds)+' / '+nightClock(ceiling))}
    ${meter('CPU acumulada',u.cpu,86400,num(u.cpu,1)+' s / 86.400 s')}
    ${meter('RAM en uso',u.ram,b.ram,num(u.ram,0)+' / '+num(b.ram,0)+' MiB')}
    ${meter('Diario',s.bytes,b.storage*2**20,bytes(s.bytes)+' / '+b.storage+' MiB')}
    ${fpFacts([['Pico de RAM',num(u.peak,1)+' MiB'],['Disco libre al medir',u.free?bytes(u.free*2**20):'Midiendo…'],
      ['Perfil',nightProfiles[b.profile]+' · '+b.workers+' procesos'],['Duración elegida',nightPresets[b.preset]]])}
    </div>`;
}
function nightControls(s){
  if(nightBusy(s)) return btn('Minimizar','nightMinimize','down')+btn('Cerrar ventana','nightClose','moon')+
    btn('Pausar','nightPause','pause','primary',s.state==='pausing'||s.state==='stopping'?'disabled':'')+
    btn('Detener','nightCancel','stop','ghost',s.state==='stopping'?'disabled':'');
  if(dlPaused(s)) return btn('Reanudar','nightResume','play','primary')+
    (s.budget.preset==='balanced'?btn('Continuar hasta 8 h','nightExtend','moon'):'')+btn('Detener','nightCancel','stop','ghost');
  return btn('Investigación nocturna','nightSetup','left');
}
function nightTrack(s){
  night.run=s;
  if(nightBusy(s)||s.id===night.latest?.id) nightUpdate(s);
  if(s.state==='completed') return nightReport(s);
  dlShow('nightRun',`<section class="stack" id="nightRun" data-state="${s.state}">
    ${heading('Investigación nocturna','ASD-03 · '+nightTitle(s.config)+' · #'+dlName(s),nightHistoryButton()+btn('Ver estado','nightReview','restart','',`data-value="${s.id}"`))}
    <section class="panel dl-card">
      <div class="between wrap"><div id="nightPhase" role="status"></div><div id="nightControls" class="row wrap">${nightControls(s)}</div></div>
      <progress id="nightProgress" max="1" aria-label="Trabajos confirmados"></progress>
      <div id="nightCounters" class="fp-band"></div>
    </section>
    <div class="dl-layout">
      <div class="stack"><div id="nightNotice"></div>
        ${dlCard('Registro de actividad','<div class="stack" id="nightActivity"></div>',btn('Verificar diario','nightVerify','verified','text'))}
        ${note('Los resultados económicos se abren cuando terminan todos los cortes. Mantené el equipo encendido y sin suspensión.','shield')}
      </div>
      ${dlCard('Recursos','<div id="nightUsage"></div>',tag('CPU local','local'))}
    </div>
  </section>`);
  nightRefresh(s);
}
function nightRefresh(s){
  const root=$('#nightRun');
  if(!root||s.id!==night.run?.id) return;
  const active=nightBusy(s),u=s.usage,b=s.budget;
  const phase={control:'Controles de referencia',internal:'Validación interior',external:'Evaluación exterior',prepare:'Preparando datos'}[s.phase];
  if(root.dataset.state!==s.state) $('#nightControls').innerHTML=nightControls(s);
  root.dataset.state=s.state;
  root.dataset.done=s.done;
  night.run=s;
  $('#nightPhase').innerHTML=`<div class="row wrap">${dlBadge(s.state)}<h2>${phase} · Corte ${s.fold+1}${s.batch==null?'':' · Lote '+(s.batch+1)}</h2></div>`;
  $('#nightProgress').value=s.progress;
  const remaining=Math.max(0,(b.preset==='test'?900:28800)-u.seconds);
  $('#nightCounters').innerHTML=metric('Plan confirmado',pc(s.progress,1),s.work+' de '+(s.total+15)+' trabajos')+
    metric('Ensayos interiores',s.done+' / '+s.total,s.unique+' reglas distintas')+
    metric('Tiempo activo',nightClock(u.seconds),nightClock(remaining)+' de saldo total')+
    metric('Tiempo estimado restante',s.eta?s.eta.map(nightClock).join(' – '):active?'Midiendo…':'En espera','Estimación según trabajos guardados');
  const explanation={paused:'Pausa guardada. Reanudá el mismo diario para conservar el presupuesto.',
    interrupted:'Se interrumpió el coordinador. Al reanudar se verificarán los lotes y se cobrará el margen de recuperación.',
    cancelled:'Campaña incompleta por detención definitiva.',limited:'Campaña incompleta por límite de recursos.',
    failed:'Campaña incompleta por un error de cálculo.',pausing:'Se están guardando los trabajos en curso.',
    stopping:'Cerrando trabajadores y conservando el diario.'}[s.state];
  const notice=$('#nightNotice');
  notice.hidden=!explanation&&!s.error;
  notice.innerHTML=note([explanation,esc(s.error)].filter(Boolean).join(' '),'info',active||s.state==='paused'?'':'warn');
  $('#nightActivity').innerHTML=`<div class="fp-pair">
    ${fpFacts([['Propuestas',s.proposed],['En evaluación interior',s.pending],['Podas tempranas',s.pruned],['Descartes por filtros',s.rejected],['Admisibles en interiores',s.eligible]])}
    ${fpFacts([['Ajustes interiores',s.fits],['Intentos con controles',s.attempts],['Intentos interrumpidos',s.abandoned],['Errores registrados',s.errors],['Integridad','Cadena verificada']])}</div>
    <small>Última escritura · ${when(Date.parse(s.updated))} · Una poda también cuenta como descarte. El progreso incluye controles y evaluaciones exteriores.</small>`;
  $('#nightUsage').innerHTML=nightUsage(s);
  if(active){
    const serial=dl.serial;
    dl.timer=setTimeout(async()=>{
      try{
        const next=await nightApi('status',{id:s.id});
        nightUpdate(next);
        if(serial!==dl.serial) return;
        if(next.state==='completed') await nightTrack(next); else nightRefresh(next);
      }catch(e){
        if(serial===dl.serial) {notice.hidden=false;notice.innerHTML=note(esc(e.message)+' Usá Ver estado para volver a consultar.','info','warn');}
      }
    },1000);
  }
}

actions.nightVerify=b=>pending(b,async()=>{
  const serial=dl.serial,s=await nightApi('verify',{id:night.run.id});
  if(serial!==dl.serial) return;
  const entry=(label,v)=>`<div class="dl-hash"><small>${esc(label)}</small><code>${esc(v)}</code></div>`;
  const r=night.run,info=r.identity;
  dialog('Diario de investigación',`<div class="stack">
    ${note('Cadena y detalles verificados hasta la escritura de '+when(Date.parse(s.updated))+'. '+s.done+' ensayos interiores guardados.','verified')}
    ${fpFacts([['Versión',esc(s.version)],['Semilla',s.config.seed],['Primer registro',when(Date.parse(s.created))],['Último registro',when(Date.parse(s.updated))]])}
    ${entry('Identificador',s.id)}${s.parent?entry('Diario original',s.parent):''}
    ${s.result_hash?entry('Huella de resultados',s.result_hash)+entry('Registro publicado',r.protocol)+entry('Receta',r.recipe):''}
    ${r.difference?note('Primera diferencia con el original en '+esc(r.difference),'info','warn'):''}
    ${info?Object.entries(info.hashes).map(([k,v])=>entry(k,v)).join('')+'<small>'+Object.entries(info.versions).map(([k,v])=>esc(k)+' '+esc(v)).join(' · ')+'</small>':''}
    </div>`,'dl-help',btn('Cerrar','close','','primary'));
});
