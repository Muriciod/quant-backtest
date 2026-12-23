const rlFilter={inner:'Mejores interiores',outer:'Mejores exteriores',all:'Todas las evaluaciones',gross:'Bruto positivo',
  positive:'Neto positivo',stable:'Superan filtros',risk:'Descartadas por riesgo',cost:'Descartadas por costos',
  sample:'Muestra insuficiente',skipped:'Sin evaluar exteriormente',controls:'Controles interiores'};
const rlSort={score:'Criterio registrado',rate:'Mayor neto',gross_rate:'Mayor bruto',stress:'Mayor neto adverso',drawdown:'Menor caída',
  count:'Más cierres',per_day:'Mayor frecuencia',ordinal:'Orden de registro'};
const rlAxes={asset:'Activo',side:'Lado operado',direction:'Dirección de la política',style:'Modalidad',step:'Temporalidad',leverage:'Apalancamiento',regime:'Filtro de régimen',model:'Modelo',origin:'Origen'};
const rlOrigins={human:'Humana',codex:'Codex',local:'Local'};
function rlPeriod(phase){
  const year=rl.summary.source==='historical';
  return phase==='inner'?(year?'Interior 2023':'Interior ficticio'):(year?'Exterior 2024':'Exterior ficticio');
}
function rlVerdict(r){
  if(!r.candidate&&r.phase==='inner')return 'Control';
  if(r.indeterminate||r.adverse_indeterminate)return 'Ejecución incierta';
  if(!r.eligible)return r.reasons.includes('muestra insuficiente')?'Evidencia insuficiente':'Descartada';
  if(r.phase==='outer')return rl.summary.status==='completed'?'Candidata exploratoria':'Cierre parcial';
  return rl.summary.replay?'Reproducción interior':rl.summary.selected.includes(r.ordinal)?'Congelada':'Supera el interior';
}
const rlRate=n=>`<span class="${signClass(n)}">${pc(n)}</span>`;
const rlInspect=(row,label)=>btn(esc(label),'rlDetail','','text',rlArg(row.phase+'-'+row.ordinal));
function rlBars(items,format=pc){
  const peak=Math.max(1e-9,...items.map(x=>Math.abs(x[1])));
  return `<div class="rl-bars">${items.map(([label,value,info])=>`<button type="button" class="${value?'':'zero'}"
    data-do="rlBar" data-value="${esc(label)}" title="${esc(format(value)+' · '+info)}"><span>${esc(label)}</span>
    <i><b class="${signClass(value)}" style="width:${100*Math.abs(value)/peak}%"></b></i>
    <span class="${signClass(value)}">${esc(format(value))}</span></button>`).join('')}</div>`;
}
actions.rlBar=(b,k)=>dialog(esc(k),`<p>${esc(b.title)}</p>`);
function rlPlotAxis(axis){
  const labels={style:rlStyle,step:rlStep,model:rlModel,direction:rlSide,side:rlSide,origin:rlOrigins,regime:rlRegime};
  const items=rl.summary.axes[axis].map(r=>[labels[axis]?.[r.label]??r.label+(axis==='leverage'?'×':''),r.median,`${r.positive} positivos de ${r.count} casos`]);
  return rlBars(items)+`<small>${['asset','side'].includes(axis)?'Mediana de la contribución al capital inicial, incluidas las reglas sin actividad.':'Mediana del retorno neto por configuración.'} Comparación interior descriptiva. Grupos con distinta composición.</small>`;
}
function rlSearch(){
  const f=rl.filters;
  const filter=(key,label,values,all='Todos')=>rlSelect(label,{'':all,...values},f[key]||'',`data-filter="${key}"`);
  const thresholds=[['min','Neto mínimo (%)'],['dd','Caída máxima (%)'],['frequency','Cierres/día mín.']];
  return `<div class="rl-fields">
    ${rlSelect('Sección',rlFilter,f.filter||'inner','data-filter="filter"')}
    ${rlSelect('Orden',rlSort,f.sort||'score','data-filter="sort"')}
    ${rlInput('Estrategia',f.query||'','data-filter="query" maxlength="100" placeholder="Buscar por nombre"')}
    ${filter('asset','Activo',Object.fromEntries(assets.map(a=>[a,a])))}
    ${filter('direction','Dirección',rlSide)}${filter('style','Modalidad',rlStyle)}
    ${filter('step','Temporalidad',rlStep)}${filter('model','Modelo',rlModel)}</div>
    <details id="rlFilters" ${rl.more?'open':''}><summary>Estado científico, indicadores, apalancamiento y riesgo</summary>
    <div class="rl-fields">${filter('indicator','Indicador',Object.fromEntries(Object.keys(rl.opt.units).map(k=>[k,k])))}
    ${filter('leverage','Apalancamiento',{1:'1×',2:'2×',3:'3×',5:'5×',10:'10×'})}${filter('regime','Régimen',rlRegime)}
    ${filter('origin','Procedencia',rlOrigins)}
    ${filter('status','Estado científico',{candidate:'Candidata exploratoria',frozen:'Congelada',stable:'Superó el interior',
      rejected:'Descartada',uncertain:'Ejecución incierta',insufficient:'Evidencia insuficiente',control:'Control'})}
    ${thresholds.map(([k,t])=>rlInput(t,f[k]??'',`data-filter="${k}" type="number" step="any"`)).join('')}</div></details>
    <div class="row wrap">${btn('Aplicar filtros','rlFilter','filter','sm')+btn('Restablecer','rlReset','','text')}
    <span class="spacer"></span>${btn('Comparar selección','rlContrast','layers','sm')}</div>
    <div id="rlRows" class="stack">${loading()}</div>`;
}
function rlExportButtons(){
  return `<div class="row wrap">${btn('ZIP compacto','rlExport','download','primary sm',rlArg('compact'))}
    ${btn('ZIP privado','rlExport','shield','sm',rlArg('full'))}
    ${btn('Carpeta','rlFolder','folder','sm')}</div>`;
}
async function rlResults(seq){
  const rep=await rlApi('report',{id:rl.sid});
  if(!rlCurrent(seq))return;
  const s=rl.summary=rep.summary;
  const intro=rlPanel(esc(s.study)+' · '+rlSource[s.source]+' · '+rlPhases[s.status],`<div class="metrics">
      ${metric('Ensayos',num(s.trials,0),num(s.unprocessed,0)+' sin resultado')}
      ${metric('Configuraciones',num(s.tested,0),num(s.controls,0)+' controles')}
      ${metric('Bruto positivo',num(s.gross,0),'Interior')+metric('Neto positivo',num(s.net,0),'Interior')}
      ${metric('Superan filtros',num(s.stable,0),'Interior')}
      ${metric('Exteriores',num(s.outer.length,0),s.status==='completed'?s.outer.filter(r=>r.eligible).length+' candidatas':'Sin promoción')}</div>
      ${s.stop?note(esc(s.stop),'info'):''}
      ${s.dual_role?`<small>${num(s.dual_role,0)} configuraciones sirven también de control. El diario registra un único cargo por resultado.</small>`:''}
      ${s.indeterminate?note(num(s.indeterminate,0)+' configuraciones con ejecuciones inciertas. Se excluyen de la selección.','shield','warn'):''}
      ${s.automatic&&!s.specialists&&s.source!=='calibration'?note('Esta sesión no llegó a evaluar variantes especializadas por símbolo y dirección.','info'):''}
      <details><summary>Leer informe y limitaciones</summary><pre>${esc(rep.markdown)}</pre></details>
      <small>Variantes dependientes · ${num(s.duplicates,0)} duplicados · ${num(s.inactive,0)} inactivas · ${num(s.calls,0)} consultas de IA · ${rlDuration(s.spent.seconds||0)} activos. Ambos ZIP contienen CSV, JSON, Markdown y HTML.</small>`,rlExportButtons());
  if(s.source==='calibration'){
    rlFrame(rlPanel(esc(s.study)+' · '+(s.stage==='evaluation'?'Evaluación reservada':'Desarrollo ficticio')+' · '+rlPhases[s.status],`<pre>${esc(rep.markdown)}</pre>`,rlExportButtons()));
    return;
  }
  const best=s.leaders.slice(0,6);
  const size=s.exposure;
  const sizing=size?.peak!=null?rlPanel('Tamaño de las posiciones',`<div class="metrics">
      ${metric('Exposición máxima',pc(size.peak),'Nominal / saldo a la entrada')}
      ${metric('Entradas idénticas',size.compared?num(size.same,0)+' / '+num(size.compared,0):'—','Perfiles frente a su base')}
      ${metric('Mediana del cambio neto',size.median_delta==null?'—':num(100*size.median_delta,4)+' pp','Diferencia respecto de la base')}
      </div><div class="rl-fields">${Object.entries(size.binding).map(([k,n])=>rlStat('Límite de '+esc(k),num(n,0))).join('')}</div>
      <small>Se comparan perfiles con actividad. El apalancamiento cambia el margen reservado. Si manda el riesgo o el volumen, la cantidad puede coincidir.</small>`):'';
  const axes=s.tested?`<div class="rl-plots">${rlPanel('Resultado por grupo',`<div id="rlGroup" class="stack">${rlPlotAxis('asset')}</div>`,
    '<select id="rlAxis" aria-label="Agrupar por">'+options(rlAxes,'asset')+'</select>')}
    ${rlPanel('Primeras por criterio interior',rlList(['Regla','Neto','Adverso','Cierres'],best.map(r=>[rlInspect(r,'#'+r.ordinal+' · '+r.name),rlRate(r.rate),rlRate(r.stress),num(r.count,0)])))}</div>`:'';
  const evidence=s.study==='ASD-07'?rlPanel('Evidencia económica',`
    <div class="rl-fields">
      ${metric('Trayectorias repetidas',num(s.repeated_trajectories,0),'Entre reglas activas')}
      ${metric('Ajustes inviables',num(s.fits.fits_failed,0),'Controles incluidos')}
      ${metric('Reglas adaptadas',num(s.adaptive,0),s.batches+' lotes completos')}
    </div>
    ${s.activity.length?rlList(['Modalidad','Reglas','Cierres','Tiempo expuesto','Bloques de 7 días','Trayectorias distintas'],s.activity.map(a=>
      [rlStyle[a.label],num(a.count,0),num(a.closures,1),pc(a.exposure),num(a.blocks,1),num(a.signatures,0)])):''}
    <small>Medianas por regla para cierres, tiempo y bloques. Los bloques comparten mercados y fechas.</small>
    <details><summary>Descarte por causa y comparación de componentes</summary>
      <div class="stack">${Object.entries(s.causes).map(([k,n])=>rlStat(esc(k+' · '+rlCauses[k]),num(n,0))).join('')}
        ${s.increments.length?rlList(['Variable retirada','Pares','Δ neto mediano','Mejora'],s.increments.map(x=>
          [esc(x.label),x.count,rlRate(x.median),x.positive])):'<small>Sin pares completos con retiro de una sola variable.</small>'}
        <small>Los motivos se pueden superponer. La diferencia es el neto de cada propuesta menos el de su control interior. Las comparaciones comparten datos y pueden cambiar la exposición.</small>
        ${Object.entries(s.training_reasons).map(([k,n])=>rlStat(esc(k),num(n,0))).join('')}
      </div>
    </details>`,btn('Paquete manual','rlInteriorPacket','document','sm')):'';
  rlFrame(intro+note(s.replay?'Reproducción interior aislada. No abre el exterior.':s.outer.length?'Exploración histórica o ficticia sin confirmación independiente. La lista exterior contiene solo las reglas congeladas.':
    'Sin evaluación exterior. Las estrategias no seleccionadas conservan sus resultados interiores.','shield')+
    rlPanel('Explorador de resultados',rlSearch(),rlGo('history','Otros diarios','clock','text'))+evidence+axes+sizing);
  if($('#rlAxis'))$('#rlAxis').onchange=e=>$('#rlGroup').innerHTML=rlPlotAxis(e.target.value);
  $('#rlFilters').ontoggle=e=>rl.more=e.target.open;
  $$('[data-filter]').forEach(el=>{
    if(el.tagName==='SELECT')el.onchange=()=>actions.rlFilter().catch(e=>toast(e.message,true));
    else el.onkeydown=e=>{if(e.key==='Enter')actions.rlFilter().catch(e=>toast(e.message,true));};
  });
  await rlTable(seq);
}
async function rlTable(seq=rl.seq){
  const key=rl.request=(rl.request||0)+1;
  const page=await rlApi('results',{...rl.filters,id:rl.sid});
  if(!rlCurrent(seq)||rl.request!==key)return;
  rl.rows=page.rows;
  const offset=rl.filters.offset||0;
  const prev=btn('Anterior','rlPage','left','sm',rlArg(offset-40,!offset?'disabled':''));
  const next=btn('Siguiente','rlPage','right','sm',rlArg(offset+40,offset+40>=page.total?'disabled':''));
  const rows=rlList(['Estrategia','Período','Neto','Adverso','Caída','Cierres','Estado','Exterior','Bruto','Modelo','Paso','Margen','Motivos'],
    page.rows.map((r,i)=>[`<div class="row"><input type="checkbox" aria-label="Comparar #${r.ordinal}" data-compare="${i}" ${rl.compare?.some(x=>x.ordinal===r.ordinal&&x.phase===r.phase)?'checked':''}>
    ${rlInspect(r,'#'+r.ordinal+' · '+r.name)}</div>`,rlPeriod(r.phase),rlRate(r.rate),rlRate(r.stress),pc(r.drawdown),num(r.count,0),
    rlVerdict(r),r.tested?'Evaluada':'Sin evaluar',rlRate(r.gross_rate),rlModel[r.model],rlStep[r.step],
    r.profile.leverage+'× '+(r.profile.margin==='cross'?'cruzado':'aislado'),esc(r.reasons.join(' · ')||'—')]));
  $('#rlRows').innerHTML=page.total?`<div class="between wrap"><small>${num(offset+1,0)}–${num(offset+page.rows.length,0)} de ${num(page.total,0)} resultados</small>
    <div class="row">${prev}${next}</div></div>${rows}`:empty('Sin coincidencias','Ninguna fila cumple esta selección. No se calculan exteriores adicionales.');
  $$('[data-compare]').forEach(x=>x.onchange=()=>{
    const row=rl.rows[+x.dataset.compare];
    rl.compare=rl.compare.filter(r=>r.ordinal!==row.ordinal||row.phase!==r.phase);
    if(x.checked){
      if(rl.compare.length>=8){x.checked=false;return toast('Comparación limitada a ocho filas.');}
      rl.compare.push(row);
    }
  });
}
actions.rlFilter=async()=>{
  const f={};
  for(const x of $$('[data-filter]')){
    if(!x.reportValidity())return;
    if(x.value!=='')f[x.dataset.filter]=x.value;
  }
  rl.filters=f;
  return rlTable();
};
actions.rlPage=(_,n)=>{rl.filters.offset=+n;return rlTable();};
actions.rlReset=()=>{rl.filters={};rl.more=false;return rlOpen('results');};
actions.rlContrast=()=>{
  if(rl.compare.length<2)return toast('Marcá entre dos y ocho filas para comparar.');
  const rows=rl.compare;
  dialog('Comparación descriptiva',`<div class="stack">
    ${rlBars(rows.map(r=>['#'+r.ordinal+' · '+rlPeriod(r.phase),r.rate,r.name]))}
    ${rlList(['Estrategia','Neto','Adverso','Caída','Cierres','Tiempo expuesto','Exposición media','Apalancamiento'],rows.map(r=>[esc(r.name),rlRate(r.rate),rlRate(r.stress),pc(r.drawdown),r.count,pc(r.exposure),pc(r.effective_exposure),r.profile.leverage+'×']))}
    ${note('Se comparan retornos sobre 10.000 USDT. Revisá calendario, dirección, actividad y costos antes de interpretar diferencias.','info')}</div>`,'rl-wide');
};
actions.rlExport=(b,kind)=>pending(b,async()=>{
  const full=kind==='full',file=await rlApi('export',{id:rl.sid,full});
  dialog('ZIP verificado',`<div class="stack"><p class="path" id="rlExportName">${esc(file)}</p>
    ${note(full?'Paquete privado con el detalle de todas las operaciones y propuestas. Conservá este archivo localmente.':
      'Este es el resumen para compartir con ChatGPT. Incluye el informe, los contrastes y el inventario SHA-256.','verified')}</div>`,'',
    btn('Cerrar','close')+btn('Abrir carpeta','rlFolder','folder','primary'));
});
actions.rlDetail=(_,key)=>{const [phase,n]=key.split('-');rl.detail={phase,ordinal:+n};rl.tradeOffset=0;return rlOpen('detail');};
actions.rlInteriorPacket=b=>pending(b,async()=>{
  const packet=await rlApi('packet',{id:rl.sid});
  dialog('Intercambio manual',`<div class="stack"><p>Revisá el resumen de desarrollo antes de copiarlo. No contiene datos exteriores ni diarios. Podés validar la respuesta JSON en el editor.</p>
    ${rlField('Paquete de investigación',`<textarea class="mono" readonly rows="12" id="rlTransfer">${esc(packet)}</textarea>`)}</div>`,'rl-wide');
  $('#rlTransfer').select();
});
