const alphaPhases={prepare:'Preparación de datos',control:'Referencias',explore:'Exploración inicial',adapt:'Búsqueda adaptativa',
  audit:'Auditoría y robustez',external:'Evaluación exterior',report:'Cierre e informe',calibration:'Calibración sintética',
  supplement:'Calibración adicional'};
const alphaReasons={risk:'Freno de riesgo',count:'Faltaron cierres',days:'Faltaron días',drawdown:'Caída excesiva',exposure:'Exposición',
  consistency:'Inconsistencia',dependency:'Dependencia de ganancias',concentration:'Concentración',score:'Puntaje insuficiente',
  adverse:'Neto adverso',net:'Neto base',pooled_days:'Días en conjunto',pooled_count:'Cierres en conjunto',outscored:'Otra regla fue preferida',cash:'Efectivo'};
const alphaFolder=()=>btn('Abrir carpeta de la investigación','alphaFolder','folder','ghost');
const alphaUsage=s=>{
  const u=s.usage,b=s.budget;
  const meter=(name,x,cap,format)=>`<div class="dl-meter"><div class="between wrap"><span>${name}</span>
    <b>${format(x)} / ${format(cap)}</b></div>
    <progress max="${cap}" value="${Math.min(x,cap)}" aria-label="${name}"></progress></div>`;
  return `<div class="dl-budget-use">
    ${meter('Tiempo activo',u.seconds,b.seconds,nightClock)}
    ${meter('CPU acumulada',u.cpu,b.cpu,nightClock)}
    ${meter('Memoria de trabajo',u.ram,b.ram,alphaSize)}
    ${meter('Diario',s.bytes,b.storage*2**20,bytes)}
    ${fpFacts([['Pico de memoria',alphaSize(u.peak)],['Libre al medir',u.free?alphaSize(u.free):'Midiendo…'],
      ['Tope con ZIP',alphaSize(b.output)],['Trabajadores',b.workers+' × 1 hilo'],['Perfil',s.config?.source==='cal032'?calModes[b.preset]:alphaPresets[b.preset]]])}</div>`;
};
async function alphaHistory(){
  dl.run=null;
  dlShow('alphaHistory',loading('Consultando el historial privado…'));
  const serial=dl.serial;
  const {items}=await alphaApi('history');
  if(serial!==dl.serial) return;
  const rows=items.map(s=>s.state==='corrupt'?[dlName(s),'—',esc(s.error),'—','—',dlBadge(s.state)]:
    [alphaView(s,'#'+dlName(s)),when(Date.parse(s.created)),alphaLabel(s)+`<small>${alphaPresets[s.budget.preset]}</small>`,
      num(s.done,0)+' / '+num(s.total,0),nightClock(s.usage.seconds),dlBadge(s.state)]);
  dlShow('alphaHistory',`${heading('Historial de Alpha Discovery V2','ASD-04 · Abrí un diario para ver el informe, recuperar una pausa o iniciar una réplica.',
    alphaBack()+nightHistoryButton('Historial ASD-03')+btn('Actualizar','alphaHistory','restart')+btn('Preparar investigación','alphaSetup','moon','primary'))}
    <section class="panel" id="alphaHistory">${rows.length?
      fpTable('Diarios de ASD-04',['Diario','Inicio','Modalidad','Ensayos','Tiempo activo','Estado'],rows):
      empty('Todavía no hay campañas de ASD-04','Las investigaciones que inicies quedarán guardadas en este equipo.','','moon')}</section>`);
}
async function alphaOpen(id,keep=false){
  dl.run=null;
  dlShow('alphaRun',loading('Leyendo la investigación guardada…'));
  const serial=dl.serial;
  try{
    const s=await alphaApi('status',{id});
    if(serial===dl.serial) await alphaTrack(s,keep);
  }catch(e){
    if(serial===dl.serial) dlShow('alphaHistory',empty('No se pudo leer el diario',esc(e.message),alphaHistoryButton(),'info'));
  }
}
async function alphaControl(b,action,payload){
  const serial=dl.serial;
  await pending(b,async()=>{
    const s=await alphaApi(action,payload);
    if(serial!==dl.serial) return;
    closeDialog();
    await alphaTrack(s);
  });
}
actions.alphaPause=b=>alphaControl(b,'pause',{id:alpha.run.id});
actions.alphaResume=b=>alphaControl(b,'resume',{id:alpha.run.id});
actions.alphaCancel=()=>dialog('Detener investigación',`<p>El intento quedará incompleto y se cerrará de forma definitiva. Una primaria detenida no se podrá reiniciar. Para continuar más tarde elegí Pausar.</p>`,'',
  btn('Volver','close','','ghost')+btn('Detener definitivamente','alphaStop','stop','danger'));
actions.alphaStop=b=>alphaControl(b,'cancel',{id:alpha.run.id});
actions.alphaClose=()=>nightCloseDialog('alpha');
actions.alphaExit=(b,mode)=>pending(b,()=>alphaApi('exit',{id:b.dataset.id,mode}));
actions.alphaFolder=b=>pending(b,()=>alphaApi('folder',{id:alpha.run.id}));

function alphaControls(s){
  if(nightBusy(s)) return btn('Minimizar','nightMinimize','down')+btn('Cerrar ventana','alphaClose','moon')+
    btn('Pausar','alphaPause','pause','primary',['pausing','stopping'].includes(s.state)?'disabled':'')+
    btn('Detener','alphaCancel','stop','ghost',s.state==='stopping'?'disabled':'');
  if(dlPaused(s)) return btn('Reanudar','alphaResume','play','primary')+btn('Detener','alphaCancel','stop','ghost');
  return btn('Volver al plan','alphaSetup','left');
}
function alphaTrack(s,keep=false){
  alpha.run=s;
  if(s.state==='completed') return alphaReport(s,keep);
  dlShow('alphaRun',`<section class="stack" id="alphaRun">
    ${heading('Alpha Discovery V2','ASD-04 · '+alphaLabel(s)+' · #'+dlName(s),alphaHistoryButton()+btn('Ver estado','alphaReview','restart','',`data-value="${s.id}"`))}
    <section class="panel dl-card">
      <div class="between wrap"><div id="alphaPhase" role="status"></div><div id="alphaControls" class="row wrap"></div></div>
      <progress id="alphaProgress" max="1" aria-label="Avance del contrato"></progress>
      <div id="alphaCounters" class="fp-band"></div>
    </section>
    <div class="dl-layout">
      <div class="stack"><div id="alphaNotice" role="alert"></div>
        ${dlCard('Exploración interna',`<small>Los ensayos comparten datos y no son resultados independientes.</small><div class="stack" id="alphaActivity"></div>`,
          btn('Verificar diario','alphaVerify','verified','text'))}
        ${note('Los resultados exteriores siguen cerrados hasta terminar la campaña. Mantené el equipo encendido y sin suspensión.','shield')}
      </div>
      ${dlCard('Recursos','<div id="alphaUsage"></div>'+alphaFolder(),tag('Equipo local','local'))}
    </div></section>`);
  alphaRefresh(s);
}
function alphaRefresh(s){
  const root=$('#alphaRun');
  if(!root||s.id!==alpha.run.id) return;
  const active=nightBusy(s),b=s.budget,u=s.usage;
  if(root.dataset.state!==s.state) $('#alphaControls').innerHTML=alphaControls(s);
  root.dataset.state=s.state;
  root.dataset.done=s.done;
  alpha.run=s;
  const eta=s.eta?s.eta.map(nightClock).join(' – '):active?'Midiendo…':'En espera';
  const detail=s.phase==='supplement'?' · '+s.supplement_done+' de '+s.supplement_limit+' campañas ficticias':
    s.fold==null?'':' · Corte '+(s.fold+1);
  $('#alphaPhase').innerHTML=`<div class="row wrap">${dlBadge(s.state)}<h2>${alphaPhases[s.phase]}${detail}</h2></div>`;
  $('#alphaProgress').value=s.progress;
  // Hasta sellar el informe, el redondeo del último tramo no debe anunciar 100 %.
  $('#alphaCounters').innerHTML=metric('Avance del contrato',pc(Math.min(s.progress,.999),1),s.batches+' de '+s.batch_total+' lotes')+
    metric('Ensayos / objetivo',num(s.done,0)+' / '+num(s.total,0),'Tope histórico · 120.000')+
    metric('Tiempo activo',nightClock(u.seconds),nightClock(Math.max(0,b.seconds-u.seconds))+' disponibles')+
    metric('Estimación restante',s.done===s.total?'Cierre y control':eta,s.done&&u.seconds?num(s.done*60/u.seconds,1)+' ensayos por minuto':'Según trabajos confirmados');
  const explanation={paused:'Pausa guardada. Conservás el mismo diario y presupuesto.',
    interrupted:'El coordinador se interrumpió. Al reanudar se comprobarán los lotes y se contará el trabajo perdido.',
    cancelled:'El titular detuvo la campaña. El resultado quedó incompleto.',limited:'Campaña incompleta por límite de recursos.',
    failed:'Campaña incompleta por fallo técnico.',pausing:'Guardando el trabajo en curso.',stopping:'Cerrando trabajadores y conservando el diario.'}[s.state];
  const notice=$('#alphaNotice');
  notice.hidden=!explanation&&!s.error;
  notice.innerHTML=note([explanation,esc(s.error)].filter(Boolean).join(' '),'info',active||s.state==='paused'?'':'warn');
  const families=Object.entries(s.families).map(([k,v])=>[nightFamilies[k]||k,v]);
  const reasons=Object.entries(s.veto).sort((a,b)=>b[1]-a[1]).map(([k,v])=>[alphaReasons[k]||k,v]);
  $('#alphaActivity').innerHTML=`<div class="fp-pair">
    ${fpFacts([['Propuestas',num(s.proposed,0)],['Reglas distintas',num(s.unique,0)],['Duplicadas por corte',num(s.counts.duplicates||0,0)],
      ['Evaluaciones completas',num(s.done-s.pruned,0)],['Podas',num(s.pruned,0)],['Elegibles',num(s.eligible,0)]])}
    ${fpFacts([['Ajustes',num(s.fits,0)],['En evaluación',s.pending],['Intentos interrumpidos',s.abandoned],
      ['Errores',s.errors],['Saldo de fase',nightClock(s.phase_remaining)],['Último guardado',when(Date.parse(s.updated))]])}</div>
    ${s.eta?`<small>Proyección prudente al cierre de la búsqueda · ${num(Math.min(s.total,s.done+Math.floor(s.done*Math.max(0,b.seconds-b.close-u.seconds)/(1.5*u.seconds))),0)} ensayos según el ritmo actual.</small>`:''}
    ${families.length?'<h3>Cobertura por familia</h3>'+nightBars(families,s.done):''}
    ${reasons.length?'<h3>Motivos de descarte</h3>'+nightBars(reasons,s.done):''}`;
  $('#alphaUsage').innerHTML=alphaUsage(s);
  if(active){
    const serial=dl.serial;
    dl.timer=setTimeout(async()=>{
      try{
        const next=await alphaApi('status',{id:s.id});
        if(serial!==dl.serial) return;
        if(next.state==='completed') await alphaTrack(next); else alphaRefresh(next);
      }catch(e){
        if(serial===dl.serial){notice.hidden=false;notice.innerHTML=note(esc(e.message)+' Usá Ver estado para volver a consultar.','info','warn');}
      }
    },1500);
  }
}
actions.alphaVerify=b=>pending(b,async()=>{
  const serial=dl.serial,r=alpha.run,s=await alphaApi('verify',{id:r.id});
  if(serial!==dl.serial) return;
  const info=r.identity;
  dialog('Trazabilidad de ASD-04',`<div class="stack">
    ${note('Registro verificado hasta la escritura de '+when(Date.parse(s.updated))+'.','verified')}
    ${fpFacts([['Versión',esc(s.version)],['Semilla',s.config.seed??'Por escenario'],['Inicio',when(Date.parse(s.created))],['Ensayos',num(s.done,0)]])}
    ${alphaHash('Identificador',s.id)}${s.parent?alphaHash('Original',s.parent):''}
    ${s.result_hash?alphaHash('Resultado',s.result_hash)+alphaHash('Registro',r.protocol)+alphaHash('Receta',r.recipe):''}
    ${r.difference?note('Primera diferencia con el original en '+esc(r.difference),'info','warn'):''}
    ${info?.hashes?Object.entries(info.hashes).map(([k,v])=>alphaHash(k,v)).join('')+'<small>'+Object.entries(info.versions).map(([k,v])=>esc(k)+' '+esc(v)).join(' · ')+'</small>':''}
    </div>`,'dl-help',alphaFolder()+btn('Cerrar','close','','primary'));
});
