function rlMeter(label,amount,total,unit=''){
  return `<div class="rl-meter">${rlStat(label,num(amount,0)+' / '+num(total,0)+unit)}
    <progress aria-label="${label}" value="${Math.min(total,amount)}" max="${Math.max(1,total)}"></progress></div>`;
}
function rlRun(s,seq) {
  if(!s?.id)return rlOpen('history');
  const u=s.usage,cal=s.source==='calibration',done=rlClosed(s),active=s.active,remaining=Math.max(0,s.seconds-u.seconds);
  const batch=s.state==='outer_validation'?[s.outer,s.selected]:cal?[s.done,18]:[s.done,s.done+s.pending];
  const left=Math.max(0,batch[1]-batch[0]);
  const eta=left&&s.done&&active&&!done?rlDuration(Math.min(remaining,left*u.seconds/s.done)):null;
  const next={created:'Comprobar límites y disponibilidad',preflight:'Iniciar procesos y verificar bibliotecas',ready:'Programar primer lote',
    generating:'Validar y deduplicar propuestas',backtesting:'Guardar el siguiente resultado',analyzing:'Evaluar controles y presupuesto',
    requesting:'Validar la respuesta estructurada',freezing:'Evaluar solo firmas seleccionadas',outer_validation:'Cerrar sin nuevas propuestas',
    reporting:'Verificar el informe y crear el ZIP'};
  const content=`<div class="rl-layout"><div class="stack">
    ${rlPanel(esc(rlPhases[s.state]),`<div class="metrics">
      ${metric('Tiempo activo',rlDuration(u.seconds),'Desde el primer inicio')}
      ${metric('Tiempo disponible',rlDuration(done?0:remaining),done?'Sesión cerrada':'Puede acabar antes')}
      ${metric('Ensayos cargados',num(s.trials,0),num(s.budget-s.trials,0)+' restantes')}
      </div>
      ${done?'':s.state==='preflight'||s.state==='reporting'||s.state==='requesting'?`<progress aria-label="${rlPhases[s.state]}"></progress>`:
        batch[1]?rlMeter(cal?'Paneles ficticios':s.state==='outer_validation'?'Finalistas':'Simulaciones programadas',...batch):''}
      <div class="rl-summary">${rlStat('Próxima acción',active?(done?'Verificar ZIP':next[s.state]||'Continuar cálculo local'):done?'Consultar informe':'Reanudar desde el diario')}
        ${rlStat('Último registro',when(Date.parse(s.saved)))}${rlStat('Cargos sin resultado',num(s.trials-(cal?135*s.done:s.done),0))}
        ${active&&!done&&batch[1]?rlStat('Pendientes en esta fase',num(left,0))+rlStat('Tiempo estimado del lote',eta||'Calculando…'):''}</div>
      ${eta?'<small>Estimación al ritmo medio de esta sesión. Puede cambiar al incorporar nuevas variantes y controles.</small>':''}
      ${done&&s.pending?note(num(s.pending,0)+' propuestas únicas quedaron sin resultado interior. El diario conserva el orden y los cargos.','info'):''}
      ${s.error?note(esc(s.error),'info','warn'):''}${s.export_error?note(esc(s.export_error),'info','warn'):''}
      ${s.package?note(`ZIP compacto verificado · <span class="path">${esc(s.package)}</span>`,'verified'):''}
      <div class="row wrap">${active&&!done?btn('Pausar','rlPause','pause')+btn('Cancelar','rlCancel','stop','danger')+
        btn('Minimizar y continuar','rlMinimize','shrink')+(!s.local?btn('Suspender Codex y seguir local','rlLocal','offline'):''):
        done&&!active?btn('Ver informe','rlReport','chart','primary',rlArg(s.id)):!active?btn('Reanudar','rlResume','play','primary',rlArg(s.id)):''}
        ${btn('Abrir carpeta','rlFolder','folder')}</div>`,tag(rlSource[s.source],s.source==='historical'?'historical':'demo'))}
    ${cal?'':rlPanel('Investigación realizada',`<div class="rl-fields">
      ${metric('Hipótesis',num(s.hypotheses,0))}${metric('Propuestas',num(s.proposed,0))}
      ${metric('Variantes únicas',num(s.variants,0))}${metric('Trayectorias distintas',num(s.distinct,0))}
      ${metric('Especialistas',num(s.specialists,0),num(s.asset_specialists,0)+' por activo')}${metric('Controles',num(s.controls,0))}${metric('Simulaciones',num(s.done,0))}
      ${metric('Superan el interior',num(s.inner,0))}${metric('Descartes interiores',num(s.discarded,0))}
      ${metric('Finalistas congeladas',num(s.selected,0))}</div>
      <small>Las propuestas y los ensayos no son muestras independientes. Se omiten resultados exteriores durante la ejecución.</small>`)}
    ${rlPanel('Actividad · UTC',`<ol class="rl-events">${[...s.events].reverse().map(e=>
      `<li><time>${time(Date.parse(e.at),true)}</time><span>${esc(rlPhases[e.state])} ${e.message?' · '+esc(e.message):''}</span></li>`).join('')}</ol>`)}
    </div><div class="stack">
    ${rlPanel('Recursos locales',`${rlMeter('CPU consumida',u.cpu,s.cpu,' s')}${rlMeter('RAM de procesos',u.memory,s.memory,' MiB')}
      ${rlMeter('Diario',s.bytes/1048576,s.storage,' MiB')}
      ${rlStat('Procesos',s.workers)}${rlStat('CPU del equipo',num(s.busy,1)+' %')}
      <small>La cuota de disco incluye el diario y ambos ZIP. Una pausa conserva los cargos, incluso los del lote interrumpido.</small>`)}
    ${rlPanel('Asistencia',`${rlStat('Modo',s.local?'Procesamiento local':'Codex CLI')}
      ${rlStat('Consultas consumidas',s.calls+' de '+s.cli_limit)}
      ${rlStat('Tokens observados',num(s.tokens,0))}${rlStat('Entrada estimada',num(s.estimated,0))}
      <small>La cuota de suscripción restante no se puede deducir de estos contadores.</small>`)}
    ${note(`Diario local · <span class="mono">${esc(s.id.slice(0,12))}</span>${s.replay?' · Reproducción interior':''}`,'data')}
    </div></div>`;
  if(!rlCurrent(seq))return;
  const focus=document.activeElement?.dataset?.do;
  rlFrame(content,false);
  if(focus && !modal.open) $$('button',rl.root).find(b=>b.dataset.do===focus)?.focus({preventScroll:true});
  if(active) rl.timer=setTimeout(async()=>{
    try{
      const data=await rlApi('status',{id:s.id});
      if(!rlCurrent(seq))return;
      rl.live=data;
      rlRun(data,seq);
    }catch(e){if(rlCurrent(seq)){toast(e.message,true);rlRun(s,seq);}}
  },1800);
}
function rlRunAction(action,b){
  return pending(b,async()=>{
    await rlApi(action,{id:rl.live.id});
    closeDialog();
    toast(action==='pause'?'Pausa solicitada. Se guarda el avance.':action==='local'?'Se continúa sin nuevas consultas.':'Cancelación solicitada.');
  });
}
actions.rlPause=b=>rlRunAction('pause',b);
actions.rlLocal=b=>rlRunAction('local',b);
actions.rlMinimize=()=>api('night_minimize');
actions.rlCancel=()=>dialog('Cancelar investigación','El diario conserva todos los cargos y resultados. La cancelación cierra la campaña y no permite reanudarla.','',''+btn('Volver','close')+btn('Confirmar cancelación','rlCancelYes','stop','danger'));
actions.rlCancelYes=b=>rlRunAction('cancel',b);
actions.rlResume=(b,id)=>pending(b,async()=>{
  rl.live=await rlApi('resume',{id});
  return rlOpen('run');
});
function rlHistory(rows,closedOnly){
  const list=rows.filter(r=>!closedOnly||rlClosed(r)&&!r.active);
  const table=rlList(['Inicio · UTC','Fuente','Estado','Cargos','Tiempo','Diario','Acciones'],list.map(s=>[
    s.created?when(Date.parse(s.created)):'—',esc(rlSource[s.source]||'—')+(s.replay?' · Réplica':''),esc(rlPhases[s.state]),num(s.trials,0),
    s.usage?rlDuration(s.usage.seconds):'—',`<code>${esc(s.id.slice(0,10))}</code>`,
    s.active?rlGo('run','Panel','live','sm'):rlClosed(s)?btn('Informe','rlReport','chart','sm',rlArg(s.id)):
    s.state==='incompatible'?'Usar la revisión original':s.state==='corrupt'?'Revisar archivo':btn('Reanudar','rlResume','play','sm',rlArg(s.id))]));
  rlFrame(rlPanel(closedOnly?'Resultados guardados':'Historial de Research Lab',list.length?table:empty('Sin diarios para mostrar','Cada investigación conserva un identificador y sus resultados locales.',rlGo('start','Nueva investigación','plus','primary')),
    btn('Abrir carpeta','rlFolder','folder','sm'))+note('Al reanudar se conservan el presupuesto consumido y el orden de propuestas. Se sigue localmente para proteger la cuota.','shield')+
    `<div class="row wrap">${link('Herramientas y campañas anteriores','discovery','discovery')}</div>`);
}
actions.rlReport=(_,id)=>{rl.sid=id;rl.filters={};rl.compare=[];return rlOpen('results');};

function rlScience(pub){
  const labels={long:'Long',short:'Short',both:'Ambos',localized:'Localizada',interaction:'Interacción',hidden:'Oculta',redundant:'Redundante',
    decay:'Cambio de régimen',weak:'Débil',iid:'Ruido',dependent:'Dependencia',tails:'Colas pesadas',volatility:'Volatilidad',friction:'Fricción',
    stress:'Estrés',sequential:'Secuencia',unknown:'Interacción desconocida',spurious:'Correlación espuria'};
  const cell=r=>[r.exact,r.functional,r.candidate].map(x=>x?'Sí':'—').join(' · ');
  rlFrame(rlPanel('CAL-033 · Evaluación sintética cerrada',`<div class="metrics">
    ${metric('Motor 0.32.0','2 / 5','Recuperación exacta')}${metric('Pares 0.33.0','3 / 5','Recuperación exacta')}
    ${metric('Reglas humanas','3 / 5','Recuperación exacta')}${metric('Casos totales',pub.rows.length,'Un panel por escenario')}</div>
    ${note('Evidencia insuficiente para certificar el buscador. La interacción conocida se recuperó. Persisten fallos en la localizada y la desconocida. CAL-032 se mantiene desfavorable.','shield','warn')}
    <p>En cada celda se indica recuperación exacta, equivalencia funcional y candidatura económica, en ese orden. Los cinco primeros casos son los positivos principales.</p>
    ${rlList(['Escenario','0.32.0','0.33.0','Humana','Oráculo','Causal'],pub.rows.map(r=>[esc(labels[r.case]||r.case),
      ...['0.32.0','0.33.0','human'].map(k=>cell(r.arms[k])),r.oracle?'Sí':'—',r.causal?'Sí':'—']))}
    <small>2.430 ensayos · 0 consultas de IA · Sin aportación estimable de Codex. La ronda de evaluación no se vuelve a abrir.</small>`,
    btn('Comprobar desarrollo ficticio','rlDevelopment','lab')));
}
actions.rlDevelopment=async()=>{await rlOpen('start');actions.rlChoose({dataset:{group:'source'}},'calibration');};
function rlSettings(reset=true){
  const c=rl.cfg,a=rl.cli||{flags:{},reason:'Verificando compatibilidad local…'};
  rlFrame(`<div class="rl-layout"><div class="stack">
    ${rlPanel('Investigador IA · Codex CLI',`<div class="rl-summary">
      ${rlStat('Instalación',esc(a.version||'Sin verificar'))}${rlStat('Autenticación',esc(a.auth||'Sin verificar'))}
      ${rlStat('Ejecución no interactiva',a.compatible?'Compatible':'Sin acreditar')}
      ${rlStat('Aislamiento sin herramientas',a.isolated?'Verificado':'Sin acreditar')}</div>
      ${note(esc(a.reason),'shield',a.ready?'':'warn')}
      ${a.tools?.length?`<p>La vista previa conserva herramientas · <code>${esc(a.tools.join(', '))}</code></p>`:''}
      <details><summary>Ejecutable y capacidades</summary><div class="stack"><span class="path">${esc(a.binary||'No localizado')}</span>
      ${Object.entries(a.flags).map(([k,v])=>rlStat(esc(k),v?'Disponible':'Falta')).join('')}</div></details>
      <div class="row wrap">${btn('Verificar de nuevo','rlProbe','restart')}${rlGo('editor','Intercambio manual','document')}</div>`)}
    ${rlPanel('Protección de gasto',`<p>El procesamiento local usa cero consultas. No se conoce un límite oficial por ejecución que asegure usar solo la cuota incluida. La suscripción podría consumir créditos existentes.</p>
      <div class="rl-fields">${rlSelect('Perfil',rlBudget,c.preset,'id="rlPreset"')}${rlNumber('calls','Máximo personalizado',0,25)}
      ${rlNumber('context','Entrada (bytes)',4096,65536)}${rlInput('Modelo',c.model,'id="rlModel" maxlength="64" pattern="[a-zA-Z0-9][a-zA-Z0-9._\\-]{0,63}"')}</div>
      <label class="row"><input type="checkbox" id="rlConsent" ${a.ready?'':'disabled'}>Entiendo el riesgo y autorizo usar la suscripción en el próximo inicio.</label>
      <div class="row wrap">${btn('Aplicar a la investigación','rlApply','check','primary')}
        ${btn('Probar una consulta','rlConnect','agent','',a.ready?'':'disabled')}</div>`)}
    </div><div class="stack">
    ${rlPanel('Máximo de consultas',Object.entries(rlBudget).map(([k,v])=>rlStat(v,k==='custom'?'0 a 25':rlCalls[k])).join('')+
      '<small>Incluye fallos. Las consultas se agrupan por lotes. La cuota restante y el costo no se deducen contando consultas.</small>')}
    ${note('La aplicación no compra créditos, no configura API ni cambia tu cuenta. Ante agotamiento o respuesta inválida se conserva el diario y continúa el motor local.','shield')}
    </div></div>`,reset);
}
actions.rlProbe=b=>pending(b,rlProbe);
function rlReadCli(){
  const c=rl.cfg;
  for(const input of $$('.rl input'))if(!input.reportValidity())throw new Error('Revisá los límites.');
  c.model=$('#rlModel').value;
  c.preset=$('#rlPreset').value;
  c.context=$('[data-setting="context"]').valueAsNumber;
  c.calls=c.preset==='custom'?$('[data-setting="calls"]').valueAsNumber:rlCalls[c.preset];
  c.consent=!!(rl.cli?.ready&&$('#rlConsent').checked);
  c.mode=c.calls?'codex':'local';
}
actions.rlApply=()=>{rlReadCli();return rlOpen('start');};
actions.rlConnect=b=>pending(b,async()=>{
  rlReadCli();
  const c=rl.cfg;
  if(!c.consent||!c.calls)throw new Error('Se requiere consentimiento expreso y un perfil con consultas.');
  c.consent=false;$('#rlConsent').checked=false;
  const r=await rlApi('connection',{consent:true,model:c.model,text:'Comprobación técnica única. Informá datos faltantes para una idea sin reglas.'});
  dialog('Respuesta estructurada',`<p>${esc(r.value.review)}</p><p>Tokens de entrada observados · ${num(r.usage.input_tokens,0)}</p>`);
});
