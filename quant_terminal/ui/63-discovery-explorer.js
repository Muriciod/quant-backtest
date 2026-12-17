const dlInspectButton = r=>btn(dlID(r),'dlInspect','','text mono',`data-value="${r.key}" aria-label="Abrir ${dlStage(r)} ${dlID(r)}"`);
const dlMean = (rows,k)=>rows.length?rows.reduce((a,r)=>a+r.metrics[k],0)/rows.length:null;
const dlRule = r=>r?dl.models[r.model]+' · '+dl.groups[r.group]:'Efectivo';
const dlReason = state=>state.startsWith('Descartado')?state.replace('Descartado por ',''):state;
function dlExplorer(s) {
  const f=dl.filter;
  const models=Object.fromEntries(s.config.models.map(m=>[m,dl.models[m]]));
  return `<section class="panel dl-results">
    <div class="panel-head wrap"><div class="row wrap"><h2>Explorador de candidatos</h2><span class="label" id="dlFound"></span></div>
      ${btn('Comparar','dlCompare','layers','sm','id="dlCompare" disabled')}</div>
    <div class="dl-filter">
      ${dlOption('Etapa','Stage',{internal:'Interiores',external:'Exteriores'},f.stage)}
      ${dlOption('Estado','Filter',{all:'Todos',rejected:'Descartados',qualified:'Sin descarte',selected:'Elegidos',candidate:'Candidatos',
        'riesgo':'Riesgo','datos':'Datos','costos':'Costos','inestabilidad':'Inestabilidad','sobreajuste':'Sobreajuste'},f.status)}
      ${dlOption('Modelo','Model',{all:'Todos',...models},f.model)}
      ${dlOption('Corte','Fold',{all:'Todos',c0:'Corte 1',c1:'Corte 2',c2:'Corte 3'},f.fold)}
      <div class="row">${dlOption('Ordenar por','Sort',{id:'ID',gross:'Bruto',net:'Neto',drawdown:'Caída',sharpe:'Sharpe',
         count:'Operaciones',costs:'Costos',stability:'Estabilidad',score:'Puntaje',model:'Modelo',state:'Estado'},f.sort)}
      ${ibtn('Invertir orden','dlDirection','down',`id="dlDirection" aria-pressed="${f.desc}"`)}</div>
    </div>
    <div class="dl-reading between wrap"><small id="dlReading"></small><small>Ordenar no cambia la elección.</small></div>
    <div class="dl-table scroll-table" id="dlTable" tabindex="0" role="region" aria-label="Tabla desplazable de resultados">
      <table><thead><tr><th><span class="sr">Comparar</span></th><th>ID</th><th>Modelo</th><th>Activos · vela</th>
      <th>Bruto</th><th>Neto</th><th>Caída</th><th>Sharpe</th><th>Oper.</th><th>Estab.</th><th>Costos</th>
      <th>Estado</th>${advanced()?'<th>Puntaje</th><th>Variables</th><th>K</th>':''}</tr></thead><tbody id="dlRows"></tbody></table>
    </div>
    <div id="dlEmpty"></div>
    <div class="dl-reading">${note('Abrí un ID para ver operaciones y motivos. Podés comparar dos reglas interiores del mismo corte. La confirmación independiente está bloqueada.','info')}</div>
  </section>`;
}
function dlRows() {
  const s=dl.run,c=s.config,f=dl.filter;
  const chosen=r=>Boolean(r.rule&&s.rows.some(o=>o.fold===r.fold&&o.stage==='external'&&o.rule?.number===r.rule.number));
  const show=r=>{
    const status=dlStatus(r);
    if(r.stage!==f.stage || f.model!=='all'&&f.model!==r.rule?.model || f.fold!=='all'&&f.fold!=='c'+r.fold) return false;
    if(f.status==='selected') return chosen(r);
    if(f.status==='candidate') return chosen(r)&&s.rows.some(o=>o.fold===r.fold&&o.joint_state==='Candidato exploratorio');
    if(f.status==='rejected') return status.startsWith('Descartado');
    if(f.status==='qualified') return r.rule&&!status.startsWith('Descartado');
    return f.status==='all'||dlReason(status)===f.status;
  };
  const field=r=>({id:dlID(r),model:dlRule(r.rule),state:dlStatus(r),score:r.score,...r.metrics})[f.sort];
  const rows=s.rows.filter(show).sort((a,b)=>{
    const x=field(a), y=field(b);
    if(x==null||y==null) return Number(x==null)-Number(y==null);
    return (f.desc?-1:1)*(typeof x==='string'?x.localeCompare(y,'es'):x-y)||dlID(a).localeCompare(dlID(b));
  });
  for(const [field,id] of Object.entries({stage:'Stage',status:'Filter',fold:'Fold',model:'Model',sort:'Sort'})) {
    $('#dl'+id).onchange=e=>{
      f[field]=e.target.value;
      if(field!=='sort') dl.compare=[];
      if(field==='sort') f.desc=!['id','model','state'].includes(f.sort);
      $('#dlTable').scrollTop=0;
      dlRows();
    };
  }
  $('#dlFound').textContent=rows.length+(rows.length===1?' fila':' filas');
  $('#dlCompare').hidden=f.stage!=='internal';
  $('#dlTable').classList.toggle('dl-exterior',f.stage==='external');
  $('#dlDirection').setAttribute('aria-pressed',f.desc);
  $('#dlDirection').title=f.desc?'Orden descendente. Invertir.':'Orden ascendente. Invertir.';
  $('#dlReading').textContent=f.stage==='internal'?'Media de dos períodos · Caída máxima · Operaciones totales · Estabilidad = proporción de períodos positivos':
    'Una elección por corte · Estabilidad del período = neto positivo o no · Confirmación bloqueada';
  dlRestore(()=>{
    $('#dlRows').innerHTML=rows.map(r=>{
      const m=r.metrics, k=r.key;
      return `<tr class="${dl.compare.includes(k)?'dl-marked':''}">
        <td><input type="checkbox" id="dl-${k}" aria-label="Comparar ${dlID(r)}" data-key="${k}" ${dl.compare.includes(k)?'checked':''}></td>
        <td>${dlInspectButton(r)}</td>
        <td>${r.rule?dl.models[r.rule.model]:'Efectivo'}${chosen(r)&&f.stage==='internal'?'<small class="dl-chosen">Elegida</small>':''}</td>
        <td>${dlAssets(c)} · ${dl.widths[c.interval]}</td>
        <td>${pc(m.gross)}</td><td class="${signClass(m.net)}">${pc(m.net)}</td>
        <td>${pc(m.drawdown)}</td><td>${num(m.sharpe)}</td><td>${m.count}</td><td>${pc(m.stability,0)}</td>
        <td>${pc(m.costs)}</td><td class="dl-state">${esc(dlStatus(r))}</td>
        ${advanced()?`<td>${num(r.score)}</td><td>${dl.groups[r.rule?.group]||'—'}</td><td>${r.rule?.complexity??'—'}</td>`:''}
      </tr>`;
    }).join('');
  });
  $('#dlRows').onchange=e=>{
    const key=e.target.dataset.key;
    const next=toggleList(dl.compare,key);
    const same=next.map(k=>s.rows.find(r=>r.key===k).fold);
    if(next.length>2||new Set(same).size>1) {
      e.target.checked=false;
      toast('Elegí dos reglas del mismo corte para comparar períodos iguales.');return;
    }
    dl.compare=next;
    dlRows();
  };
  $('#dlCompare').disabled=dl.compare.length!==2;
  $('#dlEmpty').innerHTML=rows.length?'':empty('Sin filas para mostrar',s.rows.some(r=>r.stage===f.stage)?
    'Probá con otro filtro.':'Esta etapa todavía no tiene resultados. Los ensayos se guardan al completarse.','','filter');
}
actions.dlDirection=()=>{dl.filter.desc=!dl.filter.desc;dlRows();};
actions.dlCompare=()=>{
  const records=dl.compare.map(k=>dl.run.rows.find(r=>r.key===k));
  const field=(label,fn)=>`<tr><td>${label}</td>${records.map(r=>`<td>${esc(fn(r))}</td>`).join('')}</tr>`;
  const columns={gross:'Bruto',net:'Neto',adverse:'Neto adverso',excess:'Exceso vs. pasiva',costs:'Costos',drawdown:'Caída máxima',stability:'Estabilidad',exposure:'Exposición'};
  dialog('Comparar reglas',`<div class="stack">${dlSource(dl.run.config)}<div class="scroll-table"><table>
    <thead><tr><th>Corte ${records[0].fold+1} · Interior</th>${records.map(r=>`<th>${dlID(r)}</th>`).join('')}</tr></thead>
    <tbody>${field('Regla',r=>dlRule(r.rule))}${field('Umbral',r=>num(r.rule.threshold))}
    ${field('RMS mínima',r=>r.rule.min_rms+' pb')}${field('Complejidad',r=>r.rule.complexity)}
    ${field('Puntaje',r=>num(r.score))}${Object.entries(columns).map(([k,t])=>field(t,r=>pc(r.metrics[k],3))).join('')}
    ${field('Operaciones',r=>r.metrics.count)}${field('Estado',dlStatus)}</tbody></table></div>
    ${note('Mismas ventanas internas. Las variantes pueden compartir información y operaciones. La selección ya está fijada por la regla de puntuación.')}</div>`,'dl-compare');
};
