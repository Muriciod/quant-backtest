function dlRunControls(s) {
  if(dlBusy(s)) return btn(s.state==='pausing'?'Pausando…':'Pausar','dlPause','pause','primary',`id="dlPause" ${s.state==='running'?'':'disabled'}`)
    +btn('Detener','dlCancel','stop','danger',s.state==='stopping'?'disabled':'');
  if(dlPaused(s)) return btn('Reanudar','dlResume','play','primary','id="dlResume"')+btn('Detener','dlCancel','stop','danger');
  return btn('Repetir','dlRepeat','restart')+btn('Exportar','dlExport','download');
}
function dlDashboard() {
  const s=dl.run,c=s.config;
  const title=`<div class="row wrap"><h1>${esc(dlLabel(c))}</h1><span id="dlRunBadge">${dlBadge(s.state)}</span></div>`;
  dlShow('run',`<section id="dlRun" data-state="${s.state}" data-done="${s.done}" class="stack">
    <div class="page-head"><div>${title}<div class="dl-run-sub row wrap">${dlSource(c)}
      <span class="mono">#${dlName(s)}</span></div></div>
      <div class="row wrap">${dlHistoryButton()}<div class="row wrap" id="dlButtons">${dlRunControls(s)}${dlBusy(s)?'':dlNewButton()}</div></div>
    </div>
    <div class="between wrap dl-tabs">${choices({summary:'Resumen',explorer:'Explorador',stats:'Estadísticas'},dl.tab,'dlTab','Resultados de investigación','tabs')}
      <div class="row">${btn('Ficha técnica','dlVerify','verified','text')}${dlHow()}</div></div>
    <div class="stack" id="dlContent"></div></section>`);
  dlRefresh(true);
  dlPoll();
}
actions.dlTab=(b,v)=>{
  dl.tab=v;
  $$('[data-do=dlTab]').forEach(item=>item.setAttribute('aria-pressed',item===b));
  dlRefresh(true);
};
function dlPoll() {
  clearTimeout(dl.timer);
  if(!dlBusy(dl.run)) return;
  const serial=dl.serial;
  dl.timer=setTimeout(async()=>{
    try {
      const next=await dlApi('status',{id:dl.run.id});
      if(serial!==dl.serial) return;
      const changed=dl.run.state!==next.state || dl.run.done!==next.done;
      dl.run=next;
      dlRefresh(changed);
    } catch(error) {
      if(serial===dl.serial) toast(error.message,true);
    }
    if(serial===dl.serial) dlPoll();
  },450);
}
function dlRefresh(changed) {
  const s=dl.run, root=$('#dlRun'), panel=$('#dlContent');
  if(!root) return;
  if(fpConfig(s.config)) return fpRefresh(s,root);
  if(root.dataset.state!==s.state) {
    $('#dlRunBadge').innerHTML=dlBadge(s.state);
    $('#dlButtons').innerHTML=dlRunControls(s)+(dlBusy(s)?'':dlNewButton());
  }
  root.dataset.state=s.state;
  root.dataset.done=s.done;
  if(dl.tab==='summary') {
    const update=()=>panel.innerHTML=dlSummary(s);
    if(panel.contains(document.activeElement)) dlRestore(update);
    else update();
  } else if(dl.tab==='stats'&&changed) {
    dlRestore(()=>panel.innerHTML=dlStats(s));
  } else if(dl.tab==='explorer') {
    if(!$('#dlRows')) panel.innerHTML=dlExplorer(s);
    if(changed) dlRows();
  }
}
function dlActivity(e) {
  const id=e.fold==null?'':`C${e.fold+1} · `;
  const number=e.number?`regla ${e.number}`:'efectivo';
  const text={
    running:'Preparando datos, variables y modelos locales',
    prepared:'Panel y reloj verificados',
    training:e.model?`Ajustando ${dl.models[e.model]} · ${number}`:'Simulando efectivo y referencia pasiva',
    selected:`Elección guardada · ${number}`,
    finished:`${e.stage==='external'?'Exterior':number} · ${e.state}`,
    paused:'Pausa guardada',cancelled:'Investigación detenida',failed:'Error de cálculo',
    completed:'Diario cerrado',limited:'Presupuesto agotado',
  };
  return `<li><time>${time(Date.parse(e.at),true)}</time><span>${esc(id+(text[e.kind]||''))}</span></li>`;
}
function dlOutcome(s) {
  if(s.error) return note(esc(s.error),'info','warn');
  if(dlPaused(s)) return note(s.state==='interrupted'?'Se interrumpió el proceso. Podés retomar desde el último ensayo confirmado.':
    'Pausa guardada. Se liberaron los procesos y el reloj del presupuesto está detenido.','pause');
  if(s.state==='completed') return note((s.candidates?
    (s.candidates===3?'El procedimiento pasó los tres cortes.':'Solo una parte de los cortes pasó el filtro.')+' La evidencia independiente sigue pendiente.':
    'Ningún candidato superó los dos períodos internos y su exterior.')+
    (s.cash?` Se mantuvo efectivo en ${s.cash} de 3 cortes.`:'')+
    (s.match===true?' La réplica coincidió en todos los resultados.':s.match===false?' La huella de la réplica es diferente.':''),
    s.match===false?'info':'research',s.match===false?'warn':'');
  if(s.state==='cancelled') return note(`La campaña se detuvo con ${s.done} resultados guardados y ${s.abandoned} intentos interrumpidos.`,'stop');
  const jobs=s.pending.map(t=>`C${t.fold+1} · ${t.model?dl.models[t.model]+' '+t.number:'Efectivo'}${t.stage==='external'?' exterior':''}`);
  return note(jobs.length?`En cálculo · ${jobs.join('   /   ')}`:s.hashes&&Object.keys(s.hashes).length?'Coordinando los siguientes ensayos.':'Preparando el panel y las variables.','discovery');
}
function dlCuts(s) {
  const n=s.grid.length;
  return `<div class="dl-cuts">
    ${[0,1,2].map(fold=>{
      const inside=s.rows.filter(r=>r.fold===fold&&r.stage==='internal');
      const out=s.rows.find(r=>r.fold===fold&&r.stage==='external');
      const periods=s.grid.map(r=>{
        const row=inside.find(x=>x.rule.number===r.number);
        const on=s.pending.some(e=>e.trial===`i${fold}-${r.number}`);
        return `<i class="${row?'done':on?'on':''}" title="Regla ${r.number} · ${esc(row?.state||(on?'En entrenamiento':'Generado'))}"></i>`;
      }).join('');
      return `<div class="dl-cut"><b>Corte ${fold+1}</b><div class="dl-strip" aria-hidden="true">${periods}</div>
        <span>${inside.length}/${n}</span>${icon('right',14)}<strong class="${out?'finished':''}">${out?(out.rule?'Regla '+out.rule.number:'Efectivo'):s.pending.some(t=>t.trial==='e'+fold)?'En cálculo':'Pendiente'}</strong></div>`;
    }).join('')}
    <div class="dl-key"><span><i></i>Generado</span><span><i class="on"></i>En entrenamiento</span><span><i class="done"></i>Evaluado</span></div></div>`;
}
function dlUsage(s) {
  const {usage:u,budget:b}=s;
  const meter=(title,v,max,show)=>`<div class="dl-meter"><div class="between wrap"><span>${title}</span><b>${show}</b></div>
    <progress aria-label="${title}" value="${v}" max="${max}"></progress></div>`;
  return `<div class="dl-budget-use">
    ${meter('Procesos',s.workers.length,b.workers,`${s.workers.length} / ${b.workers} · ${b.threads} hilo${b.threads===1?'':'s'} c/u`)}
    ${meter('Memoria',u.ram,b.ram,`${num(u.ram,0)} / ${num(b.ram,0)} MiB`)}
    ${meter('Diario',s.bytes,b.storage*2**20,`${bytes(s.bytes)} / ${b.storage} MiB`)}
    ${meter('Tiempo activo',u.seconds,b.seconds,`${dlTime(u.seconds)} / ${dlTime(b.seconds)}`)}
    <div class="between wrap"><small>CPU acumulada</small><b>${num(u.cpu,2)} s</b></div>
    <div class="between wrap"><small>Pico de memoria</small><b>${num(u.peak,1)} MiB</b></div></div>`;
}

function dlSummary(s) {
  const pct=s.done/s.total, experiments=s.rows.filter(r=>r.stage==='internal').length;
  return `<section class="panel dl-counts">
    ${metric('Ensayos internos',experiments+' / '+s.grid.length*3)}
    ${metric('Modelos ajustados',s.trained)}
    ${metric(term('Candidato','Candidatos'),s.candidates,'Exploratorios')}
    ${metric('Descartados',s.rejected)}
    ${metric('Tiempo activo',dlTime(s.usage.seconds),dlBusy(s)?'Restante · '+dlTime(s.eta):'Reloj detenido')}
    </section>
    <div class="dl-layout">
      <div class="stack">
        ${dlCard('Avance de la investigación',`<div class="dl-progress"><progress aria-label="Avance total" max="${s.total}" value="${s.done}"></progress>
          <span>${s.done} / ${s.total}</span></div>${dlCuts(s)}
          <div role="status">${dlOutcome(s)}</div>`,`<b class="accent">${pc(pct,0)}</b>`)}
        ${dlCard('Evaluación exterior',dlExteriors(s),btn('Ver ensayos','dlExplore','arrow','text'))}
      </div>
      <div class="stack">
        ${dlCard('Recursos',dlUsage(s),tag(dl.profiles[s.budget.profile],'local'))}
        ${dlCard('Actividad reciente',`<ol class="dl-log">${s.activity.slice(-5).reverse().map(dlActivity).join('')}</ol>`,tag('UTC'))}
      </div>
    </div>
    ${note('Exploración local y validación interna. La confirmación independiente está bloqueada.','shield')}`;
}
actions.dlExplore=()=>actions.dlTab($('[data-do=dlTab][data-value=explorer]'),'explorer');
function dlExteriors(s) {
  const outs=s.rows.filter(r=>r.stage==='external');
  if(!outs.length) return `<p>Cada exterior recibe una regla elegida solo con información anterior. Si ninguna cumple los mínimos, se conserva el efectivo.</p>`;
  return `<div class="scroll-table"><table aria-label="Resultados exteriores">
    <thead><tr><th>Corte</th><th>Elección</th><th>Neto</th><th>Adverso</th><th>Pasiva</th><th>Operaciones</th></tr></thead>
    <tbody>${outs.map(r=>`<tr><td>${dlInspectButton(r)}</td><td>${dl.models[r.rule?.model]||'Efectivo'}</td>
    <td class="${signClass(r.metrics.net)}">${pc(r.metrics.net,3)}</td><td>${pc(r.metrics.adverse,3)}</td>
    <td>${pc(r.metrics.passive,3)}</td><td>${r.metrics.count}</td></tr>`).join('')}</tbody></table></div>`;
}
