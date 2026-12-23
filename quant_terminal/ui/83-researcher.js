/* Research Lab vive en una ruta propia. El borrador no abre diarios ni toca la reserva. */
const rl = {tab:'start',seq:0,mode:'visual',side:'long',filters:{},charts:[],basket:[],saved:[]};
const rlSource={historical:'Futuros reales',synthetic:'Simulación sintética',calibration:'Calibración científica'};
const rlStyle={day:'Day Trading',swing:'Swing Trading',scalp:'Scalping'};
const rlSide={long:'Long',short:'Short',both:'Ambos'};
const rlStep={1:'1 min',5:'5 min',15:'15 min',60:'1 h',240:'4 h',1440:'1 día'};
const rlModel={rule:'Sin modelo',logit:'Logística',ridge:'Ridge',tree:'Árbol',boost:'Gradient Boosting',hist:'Hist. Boosting'};
const rlRegime={any:'Sin filtro',up:'Alcista',down:'Bajista',flat:'Lateral',high:'Vol. alta',low:'Vol. baja',normal:'Vol. media',transition:'Transición',aligned:'Lado según tendencia',unknown:'Incierto'};
const rlBudget={local:'Local',economy:'Económico',balanced:'Equilibrado',deep:'Deep Research',custom:'Personalizado'};
const rlCalls={local:0,economy:5,balanced:12,deep:25,custom:25};
const rlPhases={created:'Registrada',preflight:'Verificando recursos',ready:'Procesos listos',requesting:'Consultando Codex',generating:'Generando variantes',
  backtesting:'Simulando',analyzing:'Comparando resultados',local_only:'Continúa localmente',quota_limit:'Cuota agotada',freezing:'Selección congelada',
  outer_validation:'Evaluación exterior',reporting:'Generando informe',completed:'Completada',limited:'Límite alcanzado',failed:'Falló',paused:'Pausada',
  interrupted:'Interrumpida',cancelled:'Cancelada',corrupt:'Diario inválido',incompatible:'Otra revisión'};
const rlClosed=s=>['completed','limited','cancelled','failed'].includes(s.state);
const rlApi=(name,p={})=>api('lab_'+name,p);
const rlGo=(tab,label,glyph='',cls='')=>btn(label,'rlGo',glyph,cls,`data-value="${tab}"`);
const rlArg=(v,extra='')=>`data-value="${esc(v)}" ${extra}`;
const rlField=(label,body)=>`<label class="field">${label}${body}</label>`;
const rlSelect=(label,vals,val,attrs)=>rlField(label,`<select ${attrs}>${options(vals,val)}</select>`);
const rlInput=(label,val,attrs)=>rlField(label,`<input value="${esc(val)}" ${attrs}>`);
const rlStat=(label,val,cls='')=>`<div class="rl-stat"><span>${label}</span><strong class="${cls}">${val}</strong></div>`;
const rlList=(headers,rows)=>`<div class="scroll-table"><table><thead><tr>${headers.map(k=>`<th>${k}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(row=>`<tr>${row.map(x=>`<td>${x}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const rlDuration=seconds=>[Math.floor(seconds/3600),Math.floor(seconds/60)%60,Math.floor(seconds)%60].map(n=>String(n).padStart(2,'0')).join(':');
const rlPanel=(title,html,extra='')=>`<section class="panel rl-card"><div class="between wrap"><h2>${title}</h2>${extra}</div>${html}</section>`;

function rlStop(){
  clearTimeout(rl.timer);
  rl.charts.forEach(x=>x.destroy());
  rl.charts=[];
  rl.seq++;
}
function rlCurrent(seq){return epoch===rl.epoch && view==='researcher' && seq===rl.seq;}
function rlFrame(content,reset=true) {
  if(!rlCurrent(rl.seq))return;
  const tabs={start:'Investigación',editor:'Crear estrategia',templates:'Biblioteca',mine:'Mis estrategias',science:'Diagnóstico',results:'Resultados',history:'Historial',cli:'Codex'};
  if(rl.live?.active || rl.tab==='run') tabs.run='Panel';
  const current=({detail:'results',pending:'mine'})[rl.tab]||rl.tab;
  rl.root.innerHTML=`<div class="rl-head between wrap"><div><h1>Autonomous AI Research Lab</h1><p>Discovery Lab · Perpetuos USDⓈ-M · Capital ficticio</p></div>
    <div class="row wrap"><button class="btn ghost" data-doc="guia-asd-06.md">${icon('research')}Guía</button>${rl.live?.active && rl.tab!=='run'?rlGo('run','En curso','live','primary'):''}
    ${rl.tab==='start'?rlGo('editor','Crear estrategia','plus'):rlGo('start','Nueva investigación','plus')}
    ${ibtn('Abrir carpeta de resultados','rlFolder','folder')}</div></div>
    <nav class="rl-nav" aria-label="Research Lab">${Object.entries(tabs).map(([k,v])=>`<button data-do="rlGo" data-value="${k}" ${current===k?'aria-current="page"':''}>${v}</button>`).join('')}</nav>
    <div class="rl-body stack">${content}</div>`;
  if(reset) main.scrollTop=0;
}
pages.researcher=async(el,extra,id)=>{
  rl.epoch=id;
  rl.root=el;
  el.className='rl';
  el.innerHTML=loading('Comprobando recursos y archivos locales…');
  release=rlStop;
  repaint=()=>rl.charts.forEach(c=>c.paint());
  const opt=await rlApi('options');
  if(id!==epoch)return;
  rl.opt=opt;
  rl.cfg??={...structuredClone(opt.defaults),source:'historical'};
  rl.live=opt.active||rl.live;
  rl.cli=null;
  await rlOpen(extra.resume?rl.tab:opt.active?'run':'start',false);
  if(id===epoch)rlProbe();
};
async function rlOpen(tab,reset=true){
  rlStop();
  rl.tab=tab;
  const seq=rl.seq;
  if(tab==='start') return rlStart(reset);
  if(tab==='editor') return rlEditor(reset);
  if(tab==='cli') return rlSettings(reset);
  if(tab==='templates') return rlLibrary(false);
  if(tab==='run') return rlRun(rl.live,seq);
  if(tab==='mine'||tab==='history'||tab==='results'||tab==='science'||tab==='pending') {
    rlFrame(loading('Comprobando el diario local…'),reset);
    if(tab==='mine'){
      const rows=await rlApi('library');
      if(rlCurrent(seq)){rl.saved=rows;rlLibrary(true);}
    } else if(tab==='pending'){
      const fields=await rlApi('pending');
      if(rlCurrent(seq))rlPending(fields);
    } else if(tab==='science'){
      const pub=await rlApi('published');
      if(rlCurrent(seq))rlScience(pub);
    } else if(tab==='results' && rl.sid) await rlResults(seq);
    else {
      const rows=await rlApi('history');
      if(rlCurrent(seq))rlHistory(rows,tab==='results');
    }
  } else if(tab==='detail') await rlDetail(seq);
}
actions.rlGo=(_,v)=>rlOpen(v);
actions.rlFolder=()=>rlApi('folder');
async function rlProbe(){
  const id=epoch;
  try{rl.cli=await rlApi('cli');}catch(e){rl.cli={reason:e.message,auth:'Sin verificar',flags:{}};}
  if(id!==epoch)return;
  if(rl.tab==='cli') rlSettings(false);
  const line=$('#rlCliLine');
  if(line) line.innerHTML=rlCliLine();
}
function rlCliLine(){
  return rl.cli ? `${esc(rl.cli.auth)} · ${rl.cli.ready?'compatible y aislado':rl.cli.installed?'IA bloqueada':'CLI ausente'}` : 'Comprobando CLI…';
}
function rlPick(group,items,values,action='rlPick'){
  return `<div class="rl-picks">${Object.entries(items).map(([k,v])=>`<button class="btn" data-do="${action}" data-group="${group}" data-value="${k}"
    aria-pressed="${values.map(String).includes(k)}">${group==='assets'?coin(k,true):''}${esc(v)}${icon('check',14)}</button>`).join('')}</div>`;
}
function rlChoice(group,items,active) {
  return `<div class="rl-choices">${items.map(([k,glyph,title,sub])=>`<button data-do="rlChoose" data-group="${group}" data-value="${k}" aria-pressed="${active===k}">
    ${icon(glyph,20)}<span><b>${title}</b><small>${sub}</small></span></button>`).join('')}</div>`;
}
function rlCoverage(c){
  const head=['Activo',...Object.values(rlStep)];
  return rlList(head,assets.map(asset=>[asset,...Object.keys(rlStep).map(step=>{
    const g=rl.opt.grids.find(x=>x.asset===asset && x.step==step);
    return !g?.available||!g.rows?'<span class="negative">Falta</span>':g.missing?
      `<span class="warn-text" title="${num(g.rows,0)} velas útiles">−${num(g.missing,0)}</span>`:'<span class="positive">Completa</span>';
  })]))+`<small>El signo − indica velas excluidas. Se reinician indicadores y posiciones entre tramos. Archivos por tamaño, huellas al leer. Horario UTC.</small>`;
}
function rlMaximum(c){
  return c.mode==='codex' && c.consent && rl.cli?.ready && !c.specific && c.source!=='calibration'?
    c.preset==='custom'?c.calls:rlCalls[c.preset]:0;
}
function rlNumber(k,label,min,max){
  return rlInput(label,rl.cfg[k],`type="number" data-setting="${k}" min="${min}" max="${max}" step="1" required`);
}
function rlAdvanced(c){
  return `<div class="rl-fields">
    ${rlNumber('seconds','Tiempo máximo (s)',10,28800)}${rlNumber('trials','Ensayos',1,120000)}
    ${rlNumber('workers','Procesos',1,2)}${rlNumber('cpu','CPU (s)',10,86400)}
    ${rlNumber('ram','RAM (MiB)',512,16384)}${rlNumber('storage','Disco (MiB)',32,8192)}
    </div>${c.source==='calibration'?'<p>El diagnóstico está limitado a 18 paneles de desarrollo, un proceso y 5.000 cargos.</p>':`
    <h3>Margen simulado y apalancamiento</h3>${rlPick('margins',{isolated:'Aislado',cross:'Cruzado'},c.margins)}
    ${rlPick('leverages',{1:'1×',2:'2×',3:'3×',5:'5×',10:'10×'},c.leverages)}
    <label class="row"><input type="checkbox" data-setting="variable" ${c.variable?'checked':''}>Comparar topes de exposición fijos y variables</label>
    <small>El riesgo, el volumen y el margen limitan el nominal. Dos perfiles pueden abrir la misma cantidad aunque reserven distinto margen.</small>
    <small>Primero se prueban reglas y combinaciones. Un presupuesto corto puede terminar antes de llegar a los especialistas por activo y dirección.</small>
    <h3>Filtros de entrada</h3>${rlPick('models',rlModel,c.models)}
    <small>Cada filtro se contrasta con la regla sin modelo. Los modelos ajustan solo con observaciones anteriores. Capital inicial de 10.000 USDT.</small>`}`;
}
function rlStart(reset=true){
  const c=rl.cfg, hw=rl.opt.hardware, hist=c.source==='historical', cal=c.source==='calibration';
  const missing=hist&&c.assets.some(a=>c.steps.some(s=>!rl.opt.grids.some(x=>x.asset===a&&x.step===s&&x.available&&x.rows)));
  const action=hist?'INICIAR INVESTIGACIÓN HISTÓRICA':cal?'Comprobar CAL-033':'Iniciar simulación';
  let basket=rl.basket.length?`<div class="rl-basket stack"><div class="between wrap"><b>Reglas elegidas · ${rl.basket.length}/10</b>
    ${btn('Vaciar lista','rlEmpty','','text')}</div>${rl.basket.map((r,i)=>`<div class="between"><span>${esc(r.name)} · v${r.version} · ${rlStep[r.step]}</span>
    ${ibtn('Quitar estrategia','rlRemove','close',rlArg(i))}</div>`).join('')}
    <label class="row"><input type="checkbox" data-setting="specific" ${c.specific?'checked':''}>Evaluar solo estas reglas y sus controles interiores</label>
    <small>Se conserva la configuración de cada regla. Se usa el primer margen y apalancamiento elegidos, con nominal fijo.</small></div>`:'';
  const form=rlChoice('source',[['historical','data','Futuros reales','ASD-06 · 2021–2024'],['synthetic','lab','Simulación sintética','Mercado ficticio'],
    ['calibration','verified','Calibración científica','CAL-033 · Desarrollo']],c.source);
  const choices=cal?note('Comprobación repetible sobre mercados ficticios de desarrollo. La evaluación formal ya se cerró.','verified'):`
    <div class="rl-line"><h3>Modo de investigación</h3>
      ${rlChoice('mode',[['local','screen','Procesamiento local','Sin consultas a Codex'],['codex','agent','Codex CLI automático',rl.cli?.ready?'Requiere consentimiento':'Ver compatibilidad'],
      ['manual','document','Intercambio manual','Importar o crear reglas']],c.mode)}</div>
    ${c.mode==='manual'?`<div class="row wrap">${rlGo('editor','Escribir o importar','document')}${rlGo('mine','Mis estrategias','star')}</div>`:''}
    ${c.mode==='codex'?note(rlMaximum(c)?'Consentimiento activo para este inicio. Los créditos disponibles podrían consumirse.':'Queda activo el procesamiento local hasta verificar aislamiento y consentimiento.','shield','warn'):''}
    ${basket}
    <div class="rl-line"><h3>Modalidades</h3>${rlPick('styles',rlStyle,c.styles)}</div>
    <div class="rl-line"><h3>Activos · USDT</h3>${rlPick('assets',Object.fromEntries(assets.map(a=>[a,a])),c.assets)}</div>
    <div class="rl-line"><h3>Direcciones</h3>${rlPick('directions',{long:'Long',short:'Short'},c.directions)}</div>
    <div class="rl-line"><h3>Temporalidades</h3>${rlPick('steps',rlStep,c.steps)}</div>
    ${c.styles.includes('scalp')?note('Scalping aproximado. Las velas no muestran la cola ni la trayectoria intravela.','info','warn'):''}`;
  const rail=`<div class="rl-rail stack">
    <section class="panel rl-card rl-launch">
      <div class="between wrap"><h2>Presupuesto</h2>${tag(rlMaximum(c)?'Suscripción':'Gasto adicional cero','local')}</div>
      <div class="rl-budget">${rlSelect('Perfil',rlBudget,c.preset,'data-setting="preset"')}<div><small>Duración máxima</small><strong id="rlTime">${rlDuration(c.seconds)}</strong></div></div>
      <div class="rl-summary">${rlStat('Consultas máximas',rlMaximum(c))}${rlStat('Tope de ensayos',`<span id="rlTrials">${num(cal?Math.min(c.trials,5000):c.trials,0)}</span>`)}
      ${rlStat('Procesos locales',`<span id="rlWorkers">${cal?1:c.workers}</span>`)}</div>
      ${missing?note('Faltan archivos para la selección. Revisá la cobertura.','info','warn'):''}
      ${rl.live?.active?rlGo('run','Ver investigación activa','live','primary'):btn(action,'rlLaunch','play','primary',missing?'disabled':'')}
      <small>${hist?'Exploratoria. La muestra ya fue estudiada. Solo las reglas congeladas pueden pasar a 2024.':'Sin operaciones financieras ni conexión a cuentas.'}</small>
    </section>
    ${rlPanel('Este equipo',`<div class="rl-summary">${rlStat('CPU',hw.physical+' núcleos · '+hw.logical+' hilos')}
      ${rlStat('RAM disponible',bytes(hw.available*1048576))}${rlStat('Disco libre',bytes(hw.free*1048576))}
      ${rlStat('Codex',`<span id="rlCliLine">${rlCliLine()}</span>`)}</div>
      <small>Reserva de 10 GiB de disco y 1 GiB de RAM. Windows puede suspender la sesión.</small>`,ibtn('Actualizar recursos','rlRefresh','restart'))}
    ${rlPanel('Accesos rápidos',`<div class="rl-links">${rlGo('templates','Biblioteca de estrategias','layers','ghost')}
      ${rlGo('mine','Mis estrategias','star','ghost')}${rlGo('cli','Investigador IA y cuota','agent','ghost')}
      ${rlGo('science','Diagnóstico científico','verified','ghost')}</div>`)}
  </div>`;
  rlFrame(`<div class="rl-layout"><div class="stack">
    ${rlPanel('Nueva investigación',form+choices,tag(cal?'CAL-033':'ASD-06',hist?'historical':'demo'))}
    <details class="panel rl-card" id="rlAdvanced" ${rl.expanded??advanced()?'open':''}><summary>Descubrimiento automático y recursos</summary>
      <div class="stack">${rlAdvanced(c)}</div></details>
    ${hist?rlPanel('Cobertura histórica',rlCoverage(c),btn('Ver criterios','rlLimits','shield','text')):''}
    </div>${rail}</div>`,reset);
  $('#rlAdvanced').ontoggle=e=>rl.expanded=e.target.open;
  $$('.rl [data-setting]').forEach(input=>{
    input.onchange=()=>{
      const k=input.dataset.setting;
      if(!input.reportValidity()) return;
      c[k]=input.type==='number'?input.valueAsNumber:input.type==='checkbox'?input.checked:input.value;
      if(k==='preset'){
        if(c.preset==='local'){c.mode='local';c.consent=false;}
        else if(c.preset==='custom'){$('#rlAdvanced').open=true;rl.expanded=true;}
        else{c.mode='codex';c.calls=rlCalls[c.preset];}
        rlStart(false);
      }
      if(k==='specific')rlStart(false);
      $('#rlTime').textContent=rlDuration(c.seconds);
      $('#rlWorkers').textContent=cal?1:c.workers;
      $('#rlTrials').textContent=num(cal?Math.min(c.trials,5000):c.trials,0);
    };
  });
}
actions.rlChoose=(b,k)=>{
  const c=rl.cfg;
  if(c[b.dataset.group]===k)return;
  c[b.dataset.group]=k;
  if(k==='calibration') {
    rl.beforeCal={seconds:c.seconds,trials:c.trials,cpu:c.cpu,storage:c.storage,workers:c.workers};
    Object.assign(c,{seconds:Math.min(c.seconds,3600),trials:Math.min(5000,c.trials),workers:1,
      cpu:Math.min(7200,c.cpu),storage:Math.min(1024,c.storage)});
  } else if(b.dataset.group==='source'&&rl.beforeCal){
    Object.assign(c,rl.beforeCal);rl.beforeCal=null;
  }
  if(k==='local'||k==='manual'||k==='calibration'){c.preset='local';c.consent=false;}
  if(k==='codex' && c.preset==='local'){c.preset='economy';c.calls=5;}
  rlStart(false);
};
actions.rlPick=(b,k)=>{
  const group=b.dataset.group, v=['leverages','steps'].includes(group)?+k:k;
  const list=rl.cfg[group];
  if(list.includes(v)){
    if(list.length===1||group==='models'&&v==='rule')return toast('Conservá al menos una opción y el control sin modelo.');
    list.splice(list.indexOf(v),1);
  }else list.push(v);
  if(group==='styles' && v==='scalp' && list.includes(v))rl.cfg.steps=[...new Set([...rl.cfg.steps,5,1])];
  rl.expanded=$('#rlAdvanced').open;
  rlStart(false);
};
actions.rlRefresh=async b=>pending(b,async()=>{rl.opt=await rlApi('options');if(view==='researcher'&&rl.tab==='start')rlStart(false);});
actions.rlEmpty=()=>{rl.basket=[];rl.cfg.specific=false;rlStart(false);};
actions.rlRemove=(_,i)=>{rl.basket.splice(+i,1);if(!rl.basket.length)rl.cfg.specific=false;rlStart(false);};
actions.rlLimits=()=>dialog('Calendario y límites',`<div class="stack">
  <p>2021 y 2022 se usan para desarrollo. En 2023 se validan dos semestres consecutivos, con ajuste anterior y purga por horizonte. Hasta tres reglas congeladas pasan una sola vez al exterior de 2024.</p>
  <p>Se omiten segmentos incompletos sin interpolar. La cartera común usa la intersección de fechas, una posición y un saldo. Cada especialista conserva el calendario de su activo.</p>
  <p>Órdenes en i+2. Se cobran comisión, spread, deslizamiento y funding. Se modelan costos adversos y riesgo de liquidación. OI, profundidad, otras fechas y confirmación permanecen cerrados.</p>
  ${note('El buscador conserva limitaciones científicas. Un cierre sin candidatas también es válido.','shield')}</div>`);
actions.rlLaunch=()=>{
  for(const el of $$('[data-setting]'))if(!el.reportValidity())return;
  const c=rl.cfg,h=c.source==='historical',cal=c.source==='calibration';
  if(c.mode==='manual'&&!rl.basket.length&&!cal)return rlOpen('editor');
  const calls=rlMaximum(c);
  rl.next=structuredClone({...c,rules:cal?[]:rl.basket,specific:!cal && rl.basket.length>0 && c.specific,
    mode:calls?'codex':c.mode==='manual'?'manual':'local',consent:!!calls,calls});
  dialog(h?'Confirmar investigación histórica':'Confirmar inicio',`<div class="stack">
    <p>${h?'ASD-06 utiliza perpetuos reales de 2021 a 2024. La evaluación exterior se habilita únicamente después de congelar la selección.':cal?'CAL-033 usa mercados de desarrollo ficticios.':'Todo el mercado es ficticio.'}</p>
    <div class="rl-summary">${rlStat('Modo',calls?'Codex CLI':'Local')}${rlStat('Consultas',calls)}${rlStat('Tiempo máximo',rlDuration(c.seconds))}
    ${cal?'':rlStat('Contratos',c.assets.join(' · '))+rlStat('Reglas',rl.next.specific?rl.basket.length+' y controles':'Descubrimiento automático')}</div>
    ${note(calls?'Se podrían consumir créditos existentes al agotarse tu cuota.':'Sin gasto adicional. No se modifica la energía de Windows. Evitá suspender el equipo.','shield',calls?'warn':'')}
    <small>Capital ficticio. Limitaciones conocidas de CAL-032 y CAL-033. Ningún resultado acredita rendimiento futuro.</small></div>`,'',
    btn('Volver','close')+btn(h?'Confirmar e iniciar ASD-06':'Confirmar e iniciar','rlConfirm','play','primary'));
};
actions.rlConfirm=b=>pending(b,async()=>{
  rl.live=await rlApi('start',{config:rl.next,confirm:'ASD-06'});
  rl.cfg.consent=false;
  closeDialog();
  return rlOpen('run');
});
