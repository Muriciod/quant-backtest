function dlTimeline(c) {
  const real=c.source==='asd', prefix=real?140:15, period=real?45:8;
  const labels=['Ajuste','Interior 1','Interior 2','Exterior'];
  return `<div class="dl-timeline" role="img" aria-label="Tres cortes. El ajuste se amplía con datos anteriores. Cada corte tiene dos validaciones y un exterior.">
    ${[0,1,2].map(i=>`<div><span>C${i+1}</span><div>
      ${[prefix+i*period,period,period,period,(2-i)*period].map((v,j)=>v?`<i class="dl-part-${j}" style="flex:${v}"></i>`:'').join('')}
      </div></div>`).join('')}
    <div class="dl-key">${labels.map((s,i)=>`<span><i class="dl-part-${i}"></i>${s}</span>`).join('')}</div></div>`;
}
function dlNumber(label,id,value,min,max,extra='') {
  return `<label class="field">${label}<input id="dl${id}" type="number" step="1" min="${min}" max="${max}" value="${value}" required ${extra}></label>`;
}
function dlPick(group,items,c,lock=false) {
  const labels={assets:'Activos de contado simulados',features:'Familias de variables',models:'Modelos'};
  return `<div class="dl-picks" role="group" aria-label="${labels[group]}">${Object.entries(items).map(([id,text])=>
    `<button type="button" class="btn" data-do="dlPick" data-group="${group}" data-value="${id}" aria-pressed="${c[group].includes(id)}" ${lock?'disabled':''}>
    ${group==='assets'?coin(id,true):''}${text}<span>${icon('check',14)}</span></button>`).join('')}</div>`;
}
function dlUniverse(c) {
  const real=c.source==='asd';
  const source=choices({synthetic:'Sintético',asd:'ASD-01 · Contado'},c.source,'dlSource','Tipo de campaña');
  const availability=dl.opt.local?note('Archivos detectados. Se comprobarán ambas huellas antes de ajustar los modelos.','verified'):
    `<div class="between wrap">${note('Faltan los dos CSV originales o la raíz del proyecto.','info','warn')}${link('Localizar datos','data','folder','text')}</div>`;
  if(real) return `<div class="between wrap"><h2>Datos y objetivo</h2>${source}</div>
    <div class="dl-fixed"><div class="between wrap"><h3>Réplica de ASD-01</h3>${dlData(c)}</div>
    <p>Estudia si el precio sube durante las cuatro horas siguientes a la entrada. Los datos de desarrollo ya fueron estudiados.</p>
    <div class="row wrap">${coin('BTC',true)}BTCUSDT ${coin('ETH',true)}ETHUSDT <span class="spacer"></span><b>1 h · 2022 UTC</b></div>
    ${availability}</div>
    <hr><h2>Protocolo fijo</h2>
    <div class="dl-facts">
      <div><span>Modelos</span><b>Logística L2 y boosting de árboles</b></div>
      <div><span>Variables</span><b>Precio, volatilidad, volumen y hora UTC</b></div>
      <div><span>Reglas</span><b>16 por corte · Semilla 2701</b></div>
      <div><span>Ventanas</span><b>3 exteriores de 45 días</b></div>
    </div>
    ${note('Se repite la misma especificación. Los dos primeros exteriores del piloto quedaron en efectivo y el tercero tuvo pérdidas. Ningún candidato superó el filtro.','research')}`;
  const intervals=Object.fromEntries(dl.opt.intervals.map(k=>[k,dl.widths[k]]));
  const noise=Object.fromEntries(dl.opt.scenarios.map(k=>[k,dl.scenarios[k]]));
  const features=Object.fromEntries(Object.keys(dl.opt.features).map(k=>[k,dl.groups[k]]));
  const models=c.target==='return'?{ridge:'Regresión Ridge'}:{logit:'Logística',boost:'Boosting',tree:'Árbol'};
  return `<div class="between wrap"><h2>Datos y objetivo</h2>${source}</div>
    <div class="dl-group"><div class="between wrap"><span class="label">Activos · USDT</span>${synthetic()}</div>
    ${dlPick('assets',Object.fromEntries(dl.opt.assets.map(a=>[a,a])),c)}</div>
    <div class="dl-grid3">${dlOption('Escenario','Scenario',noise,c.scenario)}
      ${dlOption('Temporalidad','Interval',intervals,c.interval)}
      ${dlNumber('Semilla','Seed',c.seed,0,2147483647)}</div>
    <div class="form-grid">${dlOption('Qué predecir','Target',dl.targets,c.target)}
      ${dlOption('Mantener la posición','Horizon',{2:'2 velas',4:'4 velas',6:'6 velas'},c.horizon)}</div>
    <hr>
    <div class="between wrap"><h2>Modelos y variables</h2>${term('Machine Learning','¿Cómo aprenden?')}</div>
    <div class="dl-group"><span class="label">Modelos a comparar</span>${dlPick('models',models,c,c.target==='return')}</div>
    <div class="dl-group"><span class="label">Familias de variables</span>${dlPick('features',features,c)}</div>
    <div id="dlFields" class="dl-guidance"></div>`;
}
function dlResources(c,b) {
  const hw=dl.opt.hardware, real=c.source==='asd';
  const settings=b.profile==='custom'?`<div class="form-grid">
    ${dlNumber('Procesos','Workers',b.workers,1,dl.opt.capacity)}
    ${dlNumber('Hilos por modelo','Threads',b.threads,1,Math.min(4,dl.opt.capacity))}
    ${dlNumber('Memoria · MiB','Ram',b.ram,512,Math.min(16384,Math.floor(hw.ram/2)))}
    ${dlNumber('Disco · MiB','Storage',b.storage,8,real?256:1024)}
  </div><small>Procesos × hilos ≤ ${dl.opt.capacity}. Reservá al menos 512 MiB por proceso.</small>`:
    `<div class="dl-specs">${metric('Procesos',b.workers)}${metric('RAM límite',bytes(b.ram*2**20))}${metric('Disco límite',bytes(b.storage*2**20))}</div>`;
  return `<div class="between wrap"><h2>Presupuesto</h2>${tag('Equipo local','local')}</div>
    ${dlOption('Perfil de rendimiento','Profile',dl.profiles,b.profile)}
    ${settings}
    <div class="form-grid">
      ${dlNumber('Máx. reglas por corte','Trials',c.trials,1,100,real?'disabled':'')}
      ${dlNumber('Tiempo máximo · s','Seconds',b.seconds,10,real?1800:7200)}
    </div>
    <small>${hw.physical} núcleos · ${hw.logical} hilos · ${num(hw.available/1024,1)} GiB de RAM disponibles</small>
    <hr>
    <div class="between"><h3>Validación cronológica</h3>${ibtn('Cómo se eligen las reglas','dlHelp','info')}</div>
    ${dlTimeline(c)}
    <div class="dl-estimate" id="dlEstimate" aria-live="polite"></div>
    <div id="dlWarning" hidden role="alert"></div>
    ${btn('Iniciar investigación','dlStart','play','primary dl-start','id="dlStart"')}`;
}

function dlConfigure() {
  const c=dl.cfg,b=dl.budget;
  dlShow('config',`${dlHeading('Elegí el mercado para investigar con capital ficticio.',dlMarkets('spot')+dlHow()+dlHistoryButton())}
    <section class="panel rl-legacy between wrap"><div><h2>Autonomous AI Research Lab</h2><p>ASD-06 · Perpetuos reales de 2021 a 2024, editor de reglas y diagnóstico CAL-033.</p></div>
      ${link('Abrir Research Lab','researcher','researcher','primary')}</section>
    ${calEntry()}
    ${multiEntry()}
    ${alphaEntry()}
    <form id="dlConfig" class="dl-layout">
      <section class="panel dl-card dl-controls">${dlUniverse(c)}</section>
      <section class="panel dl-card dl-budget">${dlResources(c,b)}</section>
    </form>
    <div class="dl-boundary between wrap">${note('Solo compras de contado · 5.000 USDT ficticios por activo · Entradas de 1.000 · Costos base y adversos','shield')}
      ${btn('Ver reglas y límites','dlRules','layers','text')}</div>`);
  const form=$('#dlConfig');
  form.onsubmit=e=>e.preventDefault();
  form.oninput=e=>{
    const x=e.target,k=x.id.slice(2).toLowerCase();
    if(x.type==='number') {
      (['seed','trials'].includes(k)?c:b)[k]=x.valueAsNumber;
    } else if(k==='profile') {
      dl.budget={...dl.opt.profiles[x.value],seconds:b.seconds};
      return dlRestore(dlConfigure);
    } else if(k==='target') {
      if(x.value==='return') c.models=['ridge'];
      else if(c.target==='return') c.models=['logit','boost'];
      c.target=x.value;
      return dlRestore(dlConfigure);
    } else c[k]=k==='horizon'?Number(x.value):x.value;
    dlEstimate();
  };
  dlEstimate();
}
function dlEstimate() {
  const c=dl.cfg,b=dl.budget,n=dlTrials(c), real=c.source==='asd',o=dl.opt;
  const fields=[...new Set(c.features.flatMap(k=>o.features[k]))];
  if($('#dlFields')) $('#dlFields').innerHTML=`<b>${fields.length} variables disponibles</b>
    <span>${fields.map(k=>dl.variables[k]).join(' · ')}</span>`;
  let warning='';
  if(!$('#dlConfig').checkValidity()) warning='Completá los campos con enteros dentro de los límites.';
  else if(c.features.includes('relative')&&c.assets.length<2) warning='Entre activos requiere al menos dos monedas.';
  else if(['signal','partial'].includes(c.scenario)&&c.interval==='1d') warning='La señal horaria requiere velas intradiarias.';
  else if(c.scenario==='partial'&&c.assets.length<2) warning='La señal parcial requiere al menos dos activos.';
  else if(b.workers*b.threads>o.capacity) warning=`El producto de procesos e hilos no puede superar ${o.capacity}.`;
  else if(b.ram<b.workers*512) warning='Reservá 512 MiB o más por proceso.';
  else if(b.ram+512>o.hardware.available||b.storage+512>o.hardware.free) warning='No hay memoria o disco para conservar la reserva de seguridad.';
  $('#dlWarning').innerHTML=warning?note(warning,'info','warn'):'';
  $('#dlWarning').hidden=!warning;
  $('#dlStart').disabled=Boolean(warning || (real&&!o.local) || $('#dlStart').hasAttribute('aria-busy'));
  $('#dlEstimate').innerHTML=isNum(n)&&n>0&&n<=100?`<strong>${n*3} ensayos internos</strong> y 3 evaluaciones exteriores.
    <small>${n} reglas por corte · ${dlTime(b.seconds)} como máximo</small>`:'';
}
actions.dlSource=(_,source)=>{
  if(dl.cfg.source===source) return;
  dl.cfg=structuredClone(source==='asd'?dl.opt.asd:dl.opt.defaults);
  dl.budget.seconds=Math.min(dl.budget.seconds,1800);
  dl.budget.storage=Math.min(dl.budget.storage,256);
  dlRestore(dlConfigure);
};
actions.dlPick=(b,v)=>{
  const k=b.dataset.group;
  const next=toggleList(dl.cfg[k],v);
  if(!next.length) { toast('Elegí al menos una opción de este grupo.');return; }
  dl.cfg[k]=next;
  b.setAttribute('aria-pressed',next.includes(v));
  dlEstimate();
};
actions.dlStart=b=>{
  const {profile,seconds}=dl.budget;
  const budget=profile==='custom'?dl.budget:{profile,seconds};
  return dlControl(b,'start',{config:dl.cfg,budget});
};
