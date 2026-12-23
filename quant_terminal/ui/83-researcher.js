/* Research Lab vive en una ruta propia. El borrador no abre diarios ni toca la reserva. */
const rl = {tab:'start',seq:0,mode:'visual',side:'long',filters:{},charts:[],basket:[],saved:[]};
const rlSource={historical:'Futuros reales',synthetic:'Simulación sintética',calibration:'Calibración científica'};
const rlProfiles={quick:'Prueba rápida · 15 min',explore:'Exploración · 2 h',deep:'Deep Research · 8 h',intensive:'Intensivo · 24 h',custom:'Personalizado'};
const rlSeconds={quick:900,explore:7200,deep:28800,intensive:86400,custom:86400};
const rlStyle={day:'Day Trading',swing:'Swing Trading',scalp:'Scalping'};
const rlSide={long:'Long',short:'Short',both:'Ambos'};
const rlStep={1:'1 min',5:'5 min',15:'15 min',60:'1 h',240:'4 h',1440:'1 día'};
const rlModel={simple:'Predicción simple',rule:'Sin modelo',logit:'Logística',ridge:'Ridge',tree:'Árbol',boost:'Gradient Boosting',hist:'Hist. Boosting'};
const rlRegime={changed:'Cambio de estado',any:'Sin filtro',up:'Alcista',down:'Bajista',flat:'Lateral',high:'Vol. alta',low:'Vol. baja',normal:'Vol. media',transition:'Transición',aligned:'Lado según tendencia',unknown:'Incierto'};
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
  rl.root.innerHTML=`<div class="rl-head between wrap"><div><h1>Autonomous AI Research Lab</h1><p>Adaptive Alpha Research Engine · Perpetuos USDⓈ-M · Capital ficticio</p></div>
    <div class="row wrap"><button class="btn ghost" data-doc="guia-asd-07.md">${icon('research')}Guía</button>${rl.live?.active && rl.tab!=='run'?rlGo('run','En curso','live','primary'):''}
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
      const pub=await rlApi('published',{version:rl.legacyPilot?'0.33.0':'0.34.0'});
      if(rlCurrent(seq))rlScience(pub);
    } else if(tab==='results' && rl.sid) await rlResults(seq);
    else {
      const rows=await rlApi('history');
      if(rlCurrent(seq))rlHistory(rows,tab==='results');
    }
  } else if(tab==='detail') await rlDetail(seq);
}
actions.rlGo=(_,v)=>rlOpen(v);
actions.rlFolder=()=>{
  const id=rl.tab==='run'?rl.live?.id:['results','detail'].includes(rl.tab)?rl.sid:null;
  return rlApi('folder',id?{id}:{source:rl.cfg.source});
};
const rlVolume=cal=>esc(cal?rl.opt.localDrive:rl.opt.drive);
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
  const locked=k=>rl.cfg.source==='historical'&&(group==='steps'&&+k<15||group==='styles'&&k==='scalp');
  return `<div class="rl-picks">${Object.entries(items).map(([k,v])=>`<button class="btn" data-do="${action}" data-group="${group}" data-value="${k}"
    aria-pressed="${values.map(String).includes(k)}" ${locked(k)?'disabled title="Disponible en sintéticos"':''}>${group==='assets'?coin(k,true):''}${esc(v)}${icon('check',14)}</button>`).join('')}</div>`;
}
function rlChoice(group,items,active) {
  return `<div class="rl-choices rl-options-${group}">${items.map(([k,glyph,title,sub])=>`<button data-do="rlChoose" data-group="${group}" data-value="${k}" aria-pressed="${active===k}">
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
  const cal=c.source==='calibration';
  if(cal && c.stage==='evaluation')return note('Presupuesto fijo del registro CAL-034. Cada panel conserva su cargo aunque se interrumpa.','shield');
  return `<div class="rl-fields">
    ${rlNumber('seconds','Tiempo máximo (s)',10,cal?1800:rlSeconds[c.duration])}${rlNumber('trials','Ensayos',1,cal?3240:120000)}
    ${rlNumber('workers','Procesos',1,cal?1:4)}${rlNumber('cpu','CPU (s)',10,cal?1800:432000)}
    ${rlNumber('ram','RAM (MiB)',512,16384)}${rlNumber('storage','Disco (MiB)',32,cal?256:8192)}
    </div>${cal?'<p>Desarrollo repetible con 18 paneles de 180 ensayos y un solo proceso.</p>':`
    <h3>Porcentajes de las propuestas iniciales</h3>
    <div class="rl-fields">${['swing','day','scalp'].map(k=>rlInput(rlStyle[k]+' (%)',c.weights[k],`type="number" min="0" max="100" step="1" required data-weight="${k}"`)).join('')}</div>
    <small>La suma debe dar 100. El peso de Scalping pasa a Swing cuando falta información de ejecución, o a Day si solo está habilitado ese estilo.</small>
    <h3>Margen simulado y apalancamiento</h3>${rlPick('margins',{isolated:'Aislado',cross:'Cruzado'},c.margins)}
    ${rlPick('leverages',{1:'1×',2:'2×',3:'3×',5:'5×',10:'10×'},c.leverages)}
    <label class="row"><input type="checkbox" data-setting="variable" ${c.variable?'checked':''}>Comparar topes de exposición fijos y variables</label>
    <small>Se comparan generalista, especialistas y carteras con un solo saldo de 10.000 USDT. El riesgo, el volumen y el margen limitan cada entrada.</small>
    <h3>Filtros de entrada</h3>${rlPick('models',Object.fromEntries(Object.entries(rlModel).filter(([k])=>k!=='simple')),c.models)}
    <small>Cada filtro se contrasta con la regla sin modelo, una predicción simple y un control de contexto. Solo se ajusta con observaciones anteriores.</small>`}`;
}
function rlWeights(c){
  const w={...c.weights};
  if(!c.styles.includes('scalp'))w[c.styles.includes('swing')?'swing':'day']+=w.scalp;
  const total=c.styles.reduce((n,k)=>n+w[k],0);
  if(!total||Object.values(c.weights).reduce((n,k)=>n+k,0)!==100)return '<span class="negative">Revisá los porcentajes en recursos.</span>';
  return ['swing','day','scalp'].filter(k=>c.styles.includes(k)&&w[k]).map(k=>`${rlStyle[k]} ${num(w[k]*100/total,0)} %`).join(' · ');
}
function rlSetStage(stage){
  Object.assign(rl.cfg,stage==='evaluation'?
    {stage,mode:'local',workers:1,duration:'intensive',seconds:86400,trials:361440,cpu:86400,storage:4096}:
    {stage,mode:'local',workers:1,duration:'custom',seconds:1800,trials:3240,cpu:1800,storage:256});
}
function rlStart(reset=true){
  const c=rl.cfg, hist=c.source==='historical', cal=c.source==='calibration';
  const hw=cal?rl.opt.localHardware:rl.opt.hardware, blocked=!cal&&rl.opt.storageError;
  const missing=hist&&assets.some(a=>c.steps.some(s=>!rl.opt.grids.some(x=>x.asset===a&&x.step===s&&x.available&&x.rows)));
  const reserved=cal&&c.stage==='evaluation';
  const suggested=cal?1:rl.opt.defaults.workers, reference=rl.opt.drive===rl.opt.localDrive?'SSD local':'HDD secundario';
  const action=cal?reserved?'Revisar evaluación reservada':'Comprobar CAL-034':'INICIAR INVESTIGACIÓN ADAPTATIVA';
  let basket=rl.basket.length?`<div class="rl-basket stack"><div class="between wrap"><b>Reglas elegidas · ${rl.basket.length}/10</b>
    ${btn('Vaciar lista','rlEmpty','','text')}</div>${rl.basket.map((r,i)=>`<div class="between"><span>${esc(r.name)} · v${r.version} · ${rlStep[r.step]}</span>
    ${ibtn('Quitar estrategia','rlRemove','close',rlArg(i))}</div>`).join('')}
    <label class="row"><input type="checkbox" data-setting="specific" ${c.specific?'checked':''}>Evaluar solo estas reglas y sus controles interiores</label>
    <small>Se conserva la configuración de cada regla. Se usa el primer margen y apalancamiento elegidos, con nominal fijo.</small></div>`:'';
  const form=rlChoice('source',[['historical','data','Futuros reales','ASD-07 · 2021–2024'],['synthetic','lab','Simulación sintética','Mercado ficticio'],
    ['calibration','verified','Calibración','CAL-034 · Tres motores'],['human','document','Human Strategy Lab','Crear e importar']],c.source);
  const choices=cal?`
    <div class="rl-line"><h3>Etapa del diagnóstico</h3>
    ${rlChoice('stage',[['development','lab','Desarrollo repetible','18 paneles · 30 min'],['evaluation','shield','Evaluación reservada','2.008 paneles · Hasta 24 h']],c.stage)}</div>
    ${note(reserved?'Reserva única de mercados ficticios. Un cargo interrumpido queda incompleto. La verificación de 18 paneles ya está cerrada.':'Comprobación ficticia separada de ASD-07. La verificación publicada se puede consultar en Diagnóstico.', 'shield',reserved?'warn':'')}
    ${rlGo('science','Ver resultados de verificación','chart')}`:`
    <div class="rl-line"><h3>Modo de investigación</h3>
      ${rlChoice('mode',[['local','screen','Procesamiento local','Sin consultas a Codex'],['codex','agent','Codex CLI automático',rl.cli?.ready?'Requiere consentimiento':'Ver compatibilidad'],
      ['manual','document','Intercambio manual','Importar o crear reglas']],c.mode)}</div>
    ${c.mode==='manual'?`<div class="row wrap">${rlGo('editor','Escribir o importar','document')}${rlGo('mine','Mis estrategias','star')}</div>`:''}
    ${c.mode==='codex'?note(rlMaximum(c)?'Consentimiento activo para este inicio.':'El cálculo sigue local. Se requiere aislamiento, gasto adicional cero verificado y consentimiento.','shield','warn'):''}
    ${c.mode==='codex'?rlGo('cli','Revisar permisos y cuota','shield'):''}
    ${basket}
    <div class="rl-line"><div class="between wrap"><h3>Modalidades</h3>${c.specific?'':`<small id="rlWeights">${rlWeights(c)}</small>`}</div>${rlPick('styles',rlStyle,c.styles)}</div>
    <div class="rl-line"><h3>Activos · USDT</h3>${rlPick('assets',Object.fromEntries(assets.map(a=>[a,a])),c.assets)}</div>
    <div class="rl-line"><h3>Direcciones</h3>${rlPick('directions',{long:'Long',short:'Short'},c.directions)}</div>
    <div class="rl-line"><h3>Temporalidades</h3>${rlPick('steps',rlStep,c.steps)}</div>
    ${hist?'<small>Scalping, 1 min y 5 min quedan disponibles en simulación sintética. Faltan datos de ejecución para evaluarlos en históricos.</small>':c.styles.includes('scalp')?note('Scalping aproximado. Las velas no muestran la cola ni la trayectoria intravela.','info','warn'):''}`;
  const rail=`<div class="rl-rail stack">
    <section class="panel rl-card rl-launch">
      <div class="between wrap"><h2>Presupuesto</h2>${tag(rlMaximum(c)?'Suscripción':'Gasto adicional cero','local')}</div>
      <div class="rl-budget">${cal?`<div><small>Etapa</small><b>${reserved?'Reserva':'Desarrollo'}</b></div>`:rlSelect('Duración',rlProfiles,c.duration,'data-setting="duration"')} <div><small>Duración máxima</small><strong id="rlTime">${rlDuration(c.seconds)}</strong></div></div>
      <div class="rl-summary">${rlStat('Consultas máximas',rlMaximum(c))}${rlStat('Tope de ensayos',`<span id="rlTrials">${num(c.trials,0)}</span>`)}
      ${rlStat('Procesos locales',`<span id="rlWorkers">${cal?1:c.workers}</span>`)}
      ${rlStat('RAM · Disco '+rlVolume(cal),`<span id="rlLimits">${bytes(c.ram*1048576)} · ${bytes(c.storage*1048576)}</span>`)}
      ${rlStat('Datos',hist?missing?'Revisar archivos':'Disponibles · UTC':'Ficticios',missing?'negative':'positive')}</div>
      ${blocked?note(esc(blocked),'shield','warn'):''}
      ${missing?note('Faltan archivos para la selección. Revisá la cobertura.','info','warn'):''}
      ${rl.live?.active?rlGo('run','Ver investigación activa','live','primary'):btn(action,'rlLaunch','play','primary',missing||blocked?'disabled':'')}
      <small>${hist?'2024 ya fue evaluado en ASD-06. Solo se abre para las nuevas reglas congeladas. Resultado exploratorio.':'Sin operaciones financieras ni conexión a cuentas.'}</small>
    </section>
    ${rlPanel('Este equipo',`<div class="rl-summary">${rlStat('CPU',hw.physical+' núcleos · '+hw.logical+' hilos')}
      ${rlStat('Perfil sugerido',num(suggested,0)+(suggested===1?' proceso':' procesos')+' · 1 hilo c/u')}
      ${rlStat('RAM disponible',bytes(hw.available*1048576))}${rlStat('Disco libre '+rlVolume(cal),bytes(hw.free*1048576))}
      ${rlStat('Codex',`<span id="rlCliLine">${rlCliLine()}</span>`)}</div>
      <small>${cal?'CAL-034 usa un solo proceso y la cuota del perfil local.':
        `Referencia sintética en ${reference} · ${Object.entries(rl.opt.rates).map(([n,v])=>n+'× '+num(v,0)).join(' · ')} ensayos/min. El ritmo histórico puede variar.`}</small>
      <small>Reserva de 10 GiB de disco y 1 GiB de RAM. Windows puede suspender la sesión.</small>`,ibtn('Actualizar recursos','rlRefresh','restart'))}
    ${rlPanel('Accesos rápidos',`<div class="rl-links">${rlGo('templates','Biblioteca de estrategias','layers','ghost')}
      ${rlGo('mine','Mis estrategias','star','ghost')}${rlGo('cli','Investigador IA y cuota','agent','ghost')}
      ${rlGo('science','Diagnóstico científico','verified','ghost')}</div>`)}
  </div>`;
  rlFrame(`<div class="rl-layout"><div class="stack">
    ${rlPanel('Nueva investigación',form+choices,tag(cal?'CAL-034':hist?'ASD-07':'Sintética',hist?'historical':'demo'))}
    <details class="panel rl-card" id="rlAdvanced" ${rl.expanded??advanced()?'open':''}><summary>Presupuesto, recursos y filtros</summary>
      <div class="stack">${rlAdvanced(c)}</div></details>
    ${hist?rlPanel('Cobertura histórica',rlCoverage(c),btn('Ver criterios','rlLimits','shield','text')):''}
    </div>${rail}</div>`,reset);
  $('#rlAdvanced').ontoggle=e=>rl.expanded=e.target.open;
  $$('.rl [data-weight]').forEach(el=>el.onchange=()=>{
    if(!el.reportValidity())return;
    c.weights[el.dataset.weight]=el.valueAsNumber;
    if($('#rlWeights'))$('#rlWeights').innerHTML=rlWeights(c);
  });
  $$('.rl [data-setting]').forEach(input=>{
    input.onchange=()=>{
      const k=input.dataset.setting;
      if(!input.reportValidity()) return;
      c[k]=input.type==='number'?input.valueAsNumber:input.type==='checkbox'?input.checked:input.value;
      if(k==='duration'){
        if(c.duration==='custom')rl.expanded=true;
        else {
          c.seconds=rlSeconds[c.duration];
          c.trials={quick:1200,explore:18000,deep:120000,intensive:120000}[c.duration];
          c.cpu=(c.workers+1)*c.seconds;
        }
        return rlStart(false);
      }
      if(k==='specific')return rlStart(false);
      if(k==='seconds'||k==='workers'){
        c.cpu=cal?c.seconds:(c.workers+1)*c.seconds;
        $('[data-setting="cpu"]').value=c.cpu;
      }
      $('#rlTime').textContent=rlDuration(c.seconds);
      $('#rlWorkers').textContent=cal?1:c.workers;
      $('#rlTrials').textContent=num(c.trials,0);
      $('#rlLimits').textContent=bytes(c.ram*1048576)+' · '+bytes(c.storage*1048576);
    };
  });
}
actions.rlChoose=(b,k)=>{
  const c=rl.cfg, group=b.dataset.group;
  if(k==='historical'&&rl.basket.some(r=>r.style==='scalp'))return toast('Quitá las reglas de Scalping para usar históricos.');
  if(k==='human')return rlOpen('editor');
  if(c[group]===k)return;
  if(group==='source'){
    if(k==='calibration'){
      rl.beforeCal=structuredClone(c);
      rlSetStage('development');
    }else if(rl.beforeCal){
      Object.assign(c,rl.beforeCal,{consent:false});
      rl.beforeCal=null;
    }
    if(k==='historical'){
      c.steps=c.steps.filter(v=>v>=15);
      c.styles=c.styles.filter(v=>v!=='scalp');
      if(!c.styles.length)c.styles=['day','swing'];
      if(!c.steps.length||c.steps.every(v=>v===15))c.steps=[...c.steps,60];
    }
  }
  c[group]=k;
  if(group==='stage')rlSetStage(k);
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
  <p>Se interrumpe el cálculo ante un hueco. Las reglas generales permiten una posición por saldo. Las carteras comparten el saldo inicial entre especialistas sin prestarse garantías.</p>
  <p>Órdenes en i+2. Se cobran comisión, spread, deslizamiento y funding. Se modelan costos adversos y riesgo de liquidación. OI, profundidad, otras fechas y confirmación permanecen cerrados.</p>
  ${note('El buscador conserva limitaciones científicas. Un cierre sin candidatas también es válido.','shield')}</div>`);
function rlIntensive(c){
  return c.duration==='intensive'||c.seconds>28800;
}
function rlConsent(c){
  return !rlIntensive(c)?'':`<label class="row"><input type="checkbox" id="rlIntensive">Confirmo el presupuesto intensivo y sus límites de equipo.</label>`;
}
actions.rlLaunch=()=>{
  for(const el of $$('[data-setting],[data-weight]'))if(!el.checkValidity()){
    $('#rlAdvanced').open=true;
    return el.reportValidity();
  }
  const c=rl.cfg,h=c.source==='historical',cal=c.source==='calibration',reserved=cal&&c.stage==='evaluation';
  if(!cal&&rl.opt.storageError)return toast(rl.opt.storageError);
  if(c.mode==='manual'&&!rl.basket.length&&!cal)return rlOpen('editor');
  if(!cal&&!c.specific&&rlWeights(c).includes('negative')){
    $('#rlAdvanced').open=true;
    return toast('Asigná un total de 100 % y elegí una modalidad con presupuesto.');
  }
  const calls=rlMaximum(c);
  rl.next=structuredClone({...c,rules:cal?[]:rl.basket,specific:!cal && rl.basket.length>0 && c.specific,
    mode:calls?'codex':c.mode==='manual'?'manual':'local',consent:!!calls,calls});
  const purpose=h?'ASD-07 usa perpetuos de 2021 a 2024. La adaptación termina antes del exterior reutilizado de 2024.':
    reserved?'Esta acción consume la única evaluación final de CAL-034. Los paneles interrumpidos quedan sin resultado.':
    cal?'CAL-034 usa mercados ficticios de desarrollo.':'Todo el mercado es ficticio.';
  dialog(h?'Confirmar investigación histórica':reserved?'Abrir reserva de CAL-034':'Confirmar inicio',`<div class="stack">
    <p>${purpose}</p>
    <div class="rl-summary">${rlStat('Modo',calls?'Codex CLI':c.mode==='manual'?'Manual y local':'Local')}${rlStat('Consultas',calls)}
    ${rlStat('Tiempo máximo',rlDuration(c.seconds))}${rlStat('Tope de ensayos',num(c.trials,0))}
    ${rlStat('Procesos · CPU acumulada',c.workers+' · '+num(c.cpu,0)+' s')}
    ${rlStat('RAM · Disco '+rlVolume(cal),bytes(c.ram*1048576)+' · '+bytes(c.storage*1048576))}
    ${cal?'':rlStat('Contratos',c.assets.join(' · '))+rlStat('Reglas',rl.next.specific?rl.basket.length+' y controles':'Descubrimiento adaptativo')}</div>
    ${rlConsent(c)}
    ${note(calls?'Se aplican los límites acreditados del proveedor.':'Procesamiento local sin gasto adicional. Dejá el equipo encendido y evitá suspenderlo.','shield')}
    <small>Capital ficticio. Las pruebas técnicas no acreditan rentabilidad futura.</small></div>`,'',
    btn('Volver','close')+btn(h?'Confirmar e iniciar ASD-07':reserved?'Abrir evaluación final CAL-034':'Confirmar e iniciar','rlConfirm','play','primary'));
};
actions.rlConfirm=b=>pending(b,async()=>{
  rl.live=await rlApi('start',{config:rl.next,confirm:rl.next.source==='calibration'?'CAL-034':'ASD-07',intensive:!!$('#rlIntensive')?.checked});
  rl.cfg.consent=false;
  closeDialog();
  return rlOpen('run');
});
