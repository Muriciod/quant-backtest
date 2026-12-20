async function dlHistory(offset=0) {
  const id=epoch;
  dlShow('history',loading('Leyendo diarios locales…'));
  const serial=dl.serial;
  let entries;
  try {entries=await dlApi('history',{offset});}
  catch(error) {
    if(id===epoch && serial===dl.serial) dlShow('history',empty('No se pudo leer el historial',esc(error.message),dlNewButton(),'info'));
    return;
  }
  if(id!==epoch || serial!==dl.serial) return;
  dl.offset=offset;
  const {items,total}=entries;
  const row=s=>{
    if(s.state==='corrupt') return `<tr><td>${dlName(s)}</td><td colspan="4">${esc(s.error)}</td><td>${dlBadge(s.state)}</td></tr>`;
    const c=s.config;
    return `<tr>
      <td>${btn('#'+dlName(s),'dlReview','right','text mono',`data-value="${s.id}" aria-label="Abrir campaña ${dlName(s)}"`)}<small>${day(Date.parse(s.created))} · ${time(Date.parse(s.created),true)}</small></td>
      <td>${dlData(c)}<b>${esc(dlLabel(c))}</b><small>${dlAssets(c)} · ${dlPeriod(c)}</small></td>
      <td>${c.models.map(k=>dl.models[k]).join(' · ')}<small>Semilla ${c.seed} · ${dlTrials(c)} reglas</small></td>
      <td>${s.done} / ${s.total}<small>${dlTime(s.usage.seconds)}</small></td>
      <td>${s.candidates}<small>${s.rejected} descartados</small></td>
      <td>${dlBadge(s.state)}${s.parent?`<small>Réplica de ${esc(s.parent.slice(0,8).toUpperCase())}</small>`:s.duplicate?'<small>Búsqueda repetida</small>':''}</td>
    </tr>`;
  };
  const buttons=alphaHistoryButton('Historial V2')+nightHistoryButton('Historial nocturno')+(dl.run?btn('Volver','dlReview','left','ghost',`data-value="${dl.run.id}"`):'');
  dlShow('history',`${heading('Historial de campañas','Abrí un ID para ver los resultados. Las campañas interrumpidas solo se reanudan cuando lo indicás.',buttons+dlNewButton())}
    <section class="panel" id="dlHistory">
      <div class="panel-head wrap"><h2>${total} ${total===1?'investigación':'investigaciones'}</h2>
        <div class="row">${ibtn('Actualizar historial','dlHistory','restart')}
        ${total>25?`<small>${offset+1}–${offset+items.length} de ${total}</small>
        ${ibtn('Página anterior','dlHistory','left',`data-value="${offset-25}" ${offset?'':'disabled'}`)}
        ${ibtn('Página siguiente','dlHistory','right',`data-value="${offset+25}" ${offset+25<total?'':'disabled'}`)}`:''}</div></div>
      ${total?`<div class="scroll-table" tabindex="0" role="region" aria-label="Campañas locales"><table>
        <thead><tr><th>ID · Inicio UTC</th><th>Investigación</th><th>Modelos</th><th>Progreso</th><th>Candidatos</th><th>Estado</th></tr></thead>
        <tbody>${items.map(row).join('')}</tbody></table></div>`:
        empty('Todavía no hay investigaciones','Las campañas aparecerán aquí desde el inicio, aunque no produzcan candidatos.','','clock')}
    </section>
    ${note('Repetir conserva el original, comprueba las huellas y guarda un nuevo registro. Las evaluaciones independientes siguen bloqueadas.','shield')}`);
}
actions.dlHistory=(_,offset)=>dlHistory(Number(offset)||0);

actions.dlVerify=b=>pending(b,async()=>{
  const serial=dl.serial;
  const s=await dlApi('verify',{id:dl.run.id});
  if(serial!==dl.serial) return;
  const c=s.config, budget=s.budget, futures=fpConfig(c);
  const versions=Object.entries(s.versions).map(([k,v])=>esc(k)+' '+esc(v)).join(' · ');
  const digest=(name,value,id='')=>`<div class="dl-hash"><small>${name}</small><code id="${id}">${esc(value)}</code></div>`;
  dialog('Ficha técnica · '+dlName(s),`<div class="stack">
    ${dlSource(c)}
    ${note(`Cadena y detalles verificados. ${s.done} evaluaciones íntegras · ${s.abandoned} intentos interrumpidos.`,'verified')}
    <div class="dl-facts">
      <div><span>Inicio UTC</span><b>${when(Date.parse(s.created))}</b></div>
      <div><span>Objetivo</span><b>${dl.targets[c.target]}</b></div>
      <div><span>Semilla</span><b>${c.seed} · ${s.grid.length} reglas de ${c.trials} máximas</b></div>
      <div><span>Modelos</span><b>${c.models.map(k=>dl.models[k]).join(' · ')}</b></div>
      <div><span>Familias</span><b>${c.features.map(k=>dl.groups[k]).join(' · ')}</b></div>
      <div><span>Perfil</span><b>${dl.profiles[budget.profile]} · ${budget.workers} procesos × ${budget.threads} hilos</b></div>
      <div><span>Límites</span><b>${budget.ram} MiB RAM · ${budget.storage} MiB disco · ${budget.seconds} s</b></div>
    </div>
    ${digest('Identificador',s.id)}
    ${s.parent?digest('Réplica de',s.parent):s.duplicate?digest('Misma búsqueda que',s.duplicate):''}
    ${s.match!=null?note(s.match?'Huella idéntica a la de origen.':'La huella difiere de la de origen.','info',s.match?'':'warn'):''}
    ${digest('Resultados guardados · SHA-256',s.result_hash,'dlDigest')}
    ${digest('Configuración',s.signature)}${digest('Protocolo registrado · Git',s.protocol)}
    ${Object.entries(s.hashes).map(([k,v])=>digest(esc(k),v)).join('')}
    <p>Quant Terminal ${esc(s.version)} · ${versions||'Sin panel de cálculo preparado'}</p>
    ${s.error?note(esc(s.error),'info','warn'):''}
    <details><summary>Grilla de reglas</summary>
      <div class="scroll-table"><table><thead><tr><th>ID</th><th>Modelo · Familia</th><th>${futures?'Margen · pb':'Umbral'}</th><th>${futures?'Variables':'Mín. RMS'}</th><th>K</th><th>Parámetros</th></tr></thead>
      <tbody>${s.grid.map(r=>`<tr><td>${r.number}</td><td>${dlRule(r)}</td><td>${num(r.threshold)}</td><td>${futures?r.columns.length:r.min_rms+' pb'}</td>
        <td>${r.complexity}</td><td>${dlParams(r)}</td></tr>`).join('')}</tbody></table></div>
    </details>
    <details><summary>Reglas de evaluación</summary>${futures?fpPolicy():dlPolicy(c)}</details>
    </div>`,'dl-compare',btn('Cerrar','close','','primary'));
});
actions.dlExport=b=>pending(b,async()=>{
  const serial=dl.serial;
  const report=await dlApi('export',{id:dl.run.id});
  if(serial!==dl.serial) return;
  dialog('Informe guardado',`<div class="stack">${dlSource(dl.run.config)}
    <p>Se verificaron los detalles y se guardó un ZIP de ${bytes(report.bytes)}. Incluye el diario JSON, las operaciones y un resumen CSV.</p>
    <code class="path" id="dlSaved">${esc(report.path)}</code>
    ${note('El archivo contiene resultados privados de la campaña. Se guardó solo en este equipo.','shield')}</div>`,
    '',btn('Entendido','close','','primary'));
});
