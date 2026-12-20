/* El cliente solo elige el origen y los recursos. Cada inicio necesita una acción expresa. */
const night={source:'asd03',profile:'intensive',preset:'night',scenario:'positive',seed:2903,design:'demo',rev:0};
const nightApi=(action,p={})=>api('night_'+action,p);
const nightBusy=s=>s?.state==='queued'||dlBusy(s);
const nightReal=c=>c?.source==='asd03';
const nightConfig=c=>nightReal(c)||c?.source==='fictitious';
const nightTitle=c=>nightReal(c)?'Investigación con históricos':'Demostración ficticia';
const nightHistoryButton=(text='Historial')=>btn(text,'nightHistory','clock');
const nightSource=c=>tag(nightTitle(c),nightReal(c)?'historical':'demo');
const nightProfiles={saving:'Ahorro',balanced:'Equilibrado',intensive:'Intensivo'};
const nightPresets={test:'Prueba · 15 min',balanced:'Equilibrado · 2 h',night:'Nocturno · 8 h'};
const nightScenarios={...fpScenarios,dependence:'Volatilidad con memoria'};
const nightFamilies={continuation:'Continuación',reversion:'Reversión',expansion:'Compresión y ruptura',
  basis:'Actividad y marca',context:'Contexto de tendencia'};
Object.assign(dl.models,{hist:'Boosting por histogramas',rule:'Regla simple'});
dl.states.queued='Iniciando';
const nightClock=t=>t>=3600?`${Math.floor(t/3600)} h ${Math.floor(t%3600/60)} min`:dlTime(t);
const nightView=(s,title='Abrir')=>btn(title,'nightReview','right','text',`data-value="${esc(s.id)}"`);

function nightBadge(){
  const badge=$('#nightBadge'),s=night.latest;
  if(!badge) return;
  badge.hidden=!s || s.state==='corrupt' || !nightBusy(s)&&view!=='home';
  if(badge.hidden) return;
  const title=nightBusy(s)?`En curso · ${pc(s.progress,0)}`:s.state==='completed'?'Ver informe':dl.states[s.state];
  badge.innerHTML=btn(`<span>${esc(title)}</span>`,'nightGo','moon','text',`data-value="${s.id}" aria-label="Investigación nocturna · ${esc(title)}" title="Investigación nocturna · ${esc(title)}"`);
}
function nightUpdate(s){
  clearTimeout(night.timer);
  night.latest=s;
  nightBadge();
  if(nightBusy(s)) night.timer=setTimeout(()=>nightSync(s.id),4000);
}
async function nightSync(id){
  try{
    if(id && night.latest?.id!==id) return;
    if(id && dl.screen==='nightRun'&&view==='discovery'&&night.run?.id===id) return;
    if(id) nightUpdate(await nightApi('status',{id}));
    else{
      const {items}=await nightApi('history');
      nightUpdate(items.find(nightBusy)||items[0]);
    }
  }catch(e){toast(e.message,true);}
}
actions.nightGo=(_,id)=>navigate('discovery',{night:id});
actions.nightReview=(_,id)=>nightOpen(id);
actions.nightHistory=()=>nightHistory();
actions.nightSetup=()=>nightSetup();

function nightEntry(){
  return `<section class="night-entry panel"><div class="night-glyph">${icon('moon',23)}</div>
    <div><h2>Investigación nocturna</h2><p>ASD-03 · Hasta 8 horas de búsqueda local. Podés cerrar la ventana y volver al informe.</p></div>
    <div class="row wrap">${nightHistoryButton('Historial nocturno')}${btn('Investigación nocturna','nightSetup','arrow','primary','id="nightLaunch"')}</div></section>`;
}

async function nightRestore(){
  if(dl.screen==='nightSetup') return nightSetup();
  if(dl.screen==='nightHistory') return nightHistory();
  if(dl.screen==='nightReport'&&night.run?.id) return nightReport(night.run,true);
  return nightOpen(night.run?.id);
}

async function nightSetup(){
  dl.run=null;
  dlShow('nightSetup',loading('Revisando capacidad y diarios de ASD-03…'));
  const serial=dl.serial;
  const [opt,{items}]=await Promise.all([nightApi('options'),nightApi('history')]);
  if(serial!==dl.serial) return;
  const active=items.find(nightBusy);
  if(active) return nightTrack(active);
  night.opt=opt;
  night.primary=items.find(r=>nightReal(r.config)&&!r.parent);
  night.latest=items[0];
  nightForm();
}
function nightForm(){
  const real=nightReal(night), previous=real&&night.primary, o=night.opt;
  const budgets=real?{balanced:nightPresets.balanced,night:nightPresets.night}:nightPresets;
  const short=!real&&night.design==='demo', trials=short?120:720;
  const prep=previous?
    `${note('La primaria ya tiene un diario. Conservá su presupuesto acumulado desde el historial.','clock')}
    <div class="between wrap">${dlBadge(previous.state)}${nightView(previous,'Abrir primaria')}</div>`:
    `<div class="dl-group"><span class="label">Duración máxima</span>${choices(budgets,night.preset,'nightBudget','Presupuesto de ejecución')}</div>
    ${fpField('Uso del equipo','NightProfile',nightProfiles,night.profile)}
    <div id="nightCheck" role="status"></div>
    <div class="stack"><small>${night.preset==='balanced'?'Pausa al llegar a dos horas. Podés continuar hasta ocho horas acumuladas.':
    'Se detiene al terminar el plan o al agotar el presupuesto.'} Dejá la PC encendida y sin suspensión.</small>
    ${btn('Iniciar investigación','nightStart','play','primary dl-start','id="nightStart" disabled')}</div>`;
  dlShow('nightSetup',`${heading('Investigación nocturna','ASD-03 · Versión '+o.version+' · Futuros perpetuos lineales',fpBack()+nightHistoryButton())}
    <section id="nightSetup" class="dl-layout">
      <div class="stack">
        <section class="panel dl-card">
          <div class="between wrap"><h2>Datos del estudio</h2>${tag('Exploratorio','local')}</div>
          ${choices({asd03:'Investigación con históricos',fictitious:'Demostración ficticia'},night.source,'nightSource','Fuente de la investigación','night-source')}
          ${real?`<p>Binance USDⓈ-M · Enero de 2021 a diciembre de 2022 UTC. Se comprueban precio negociado, volumen, marca y financiación en este equipo.</p>`:
            `<div class="fp-fields">${fpField('Escenario','NightScenario',nightScenarios,night.scenario)}${fpNumber('Semilla','NightSeed',night.seed,2147483647,0)}</div>
            ${fpField('Calendario inventado','NightDesign',{demo:'Corto · 63 días en 2000',mirror:'Completo · 2001 y 2002'},night.design)}`}
          <div class="row wrap fp-coins">${fpCodes(o.assets)}</div>
          ${fpFacts([['Capital ficticio por corte','10.000 USDT'],['Señales y contexto','1 h y 4 h · UTC'],
            ['Operaciones','Largos, cortos o efectivo'],['Gastos por lado','7 pb base · 14 pb adverso'],
            ['Exposición de entrada','0,50× o 0,75× · Freno a 1×'],['Caída que congela entradas','8 % desde el máximo']])}
          <small>15 y 5 min quedan para factibilidad. Faltan puntas ejecutables y un reloj de recepción comprobado. ${real?'Los pagos de financiación no incluyen marca propia. Se usa la apertura horaria de marca.':'La financiación ficticia se aplica aparte.'}</small>
        </section>
        ${dlCard('Qué va a investigar',`<p>Explora cinco familias dentro de 5.600 configuraciones. En cada corte empieza por ${short?20:80} reglas variadas y propone ${short?'dos lotes de 10':'cuatro lotes de 40'} según lo observado en la validación interior.</p>
          <div class="night-steps">${[['Entrenamiento','Solo con datos anteriores'],['Validación interior','Tres ventanas por corte'],['Evaluación exterior','Una elección o efectivo']].map(([a,b],i)=>`<div><b>${i+1} · ${a}</b><small>${b}</small></div>`).join('')}</div>
          <p>Una elección supera el filtro si gana tras gastos y supera a la referencia en los tres cortes, respeta los límites y mantiene un promedio positivo con costos adversos.</p>`,
          '<div class="row wrap">'+documentLink('guia-investigacion-nocturna.md','Guía nocturna')+btn('Reglas y límites','nightLimits','info','text')+'</div>')}
      </div>
      <section class="panel dl-card dl-budget" id="nightResources">
        <div class="between wrap"><h2>${previous?'Primaria registrada':'Recursos'}</h2>${tag(trials+' ensayos','local')}</div>
        ${prep}
        <small class="night-path">Diarios y exportaciones<br><code>${esc(o.folder)}</code></small>
        ${note('Ganar en una simulación no garantiza ganancias reales. Calibración inconclusa. Confirmación independiente cerrada.','shield')}
      </section>
    </section>`);
  if(!real){
    $('#fpNightScenario').onchange=e=>{night.scenario=e.target.value;nightCheck();};
    $('#fpNightSeed').oninput=e=>{night.seed=e.target.valueAsNumber;nightCheck();};
    $('#fpNightDesign').onchange=e=>{night.design=e.target.value;dlRestore(nightForm);};
  }
  if(!previous){
    $('#fpNightProfile').onchange=e=>{night.profile=e.target.value;nightCheck();};
    nightCheck();
  }
}

const nightPayload=()=>({config:nightReal(night)?{source:'asd03'}:
  {source:'fictitious',scenario:night.scenario,design:night.design,seed:night.seed},
  budget:{profile:night.profile,preset:night.preset}});
actions.nightSource=(_,v)=>{
  if(v===night.source) return;
  night.source=v;
  night.preset=nightReal(night)?'night':'test';
  dlRestore(nightForm);
};
actions.nightBudget=(_,v)=>{night.preset=v;dlRestore(nightForm);};
actions.nightRetry=()=>nightCheck();

async function nightCheck(){
  const root=$('#nightCheck'), start=$('#nightStart'), rev=++night.rev;
  start.disabled=true;
  if($('#fpNightSeed')&&!$('#fpNightSeed').checkValidity()){
    root.innerHTML=note('Ingresá una semilla entera de 0 a 2.147.483.647.','info','warn');return;
  }
  root.innerHTML=loading(nightReal(night)?'Verificando archivos locales sin simular…':'Comprobando recursos…');
  try{
    // Los cambios de perfil pueden llegar mientras el preflight mantiene el bloqueo del laboratorio.
    if(night.checking) await night.checking.catch(()=>{});
    if(!root.isConnected||rev!==night.rev) return;
    night.checking=nightApi('check',nightPayload());
    const p=await night.checking;
    if(!root.isConnected||rev!==night.rev) return;
    const b=p.budget, h=p.hardware;
    const ready=nightReal(p.config)?p.proof.months+' registros mensuales verificados':'Se generarán precios ficticios';
    root.innerHTML=`<div class="stack"><div class="row positive">${icon('verified')}<b>${ready}</b></div>
      ${fpFacts([['Procesos de cálculo',b.workers+' × 1 hilo'],['Tope de RAM',num(b.ram,0)+' MiB'],
        ['Disco libre',bytes(h.free*2**20)],['Diario y exportaciones','Hasta 4 GiB'],['Reserva de seguridad','8 GiB'],
        ['CPU acumulada','Hasta 24 horas']])}
      <small>Diario de referencia con datos ficticios · ${p.trials===720?'650':'31'} MiB. El tamaño real depende de las operaciones. ${nightReal(p.config)?'También se reserva capacidad para una réplica. Datos de desarrollo ya estudiados.':'La señal simulada sirve para probar el buscador.'} Funciona sin Internet.</small></div>`;
    start.disabled=false;
  }catch(e){
    if(root.isConnected&&rev===night.rev) root.innerHTML=note('Bloqueada. '+esc(e.message),'info','warn')+btn('Volver a comprobar','nightRetry','restart','text');
  }
}
actions.nightStart=b=>nightControl(b,'start',nightPayload());
actions.nightLimits=()=>dialog('Reglas y límites de ASD-03',`<div class="stack">
  <p>${Object.values(nightFamilies).join(' · ')}. En cada familia compiten una regla simple, Ridge y dos métodos de árboles. El orden de respuesta de los procesos no cambia el siguiente lote.</p>
  ${fpFacts([['Ventanas de observación','12 o 24 velas cerradas'],['Horizontes desde 1 h','2, 4 u 8 h'],['Horizontes desde 4 h','12 o 24 h'],
    ['Demora','Entrada una hora después de decidir'],['Comisión, medio spread y deslizamiento','5 + 1 + 1 pb o 8 + 2 + 4 pb por lado'],
    ['Provisión de financiación','2 pb al decidir. Luego se contabilizan los pagos.'],['Riesgo al entrar','0,10 % o 0,25 % por operación · 1 % conjunto'],
    ['Salidas','Por tiempo o con stop y objetivo de volatilidad'],['Actividad mínima','6 cierres en 3 días por ventana'],
    ['Concentración','Hasta 60 % de las ganancias en un cierre'],['Topes por corte','300 propuestas y 300 intentos, incluidos reintentos']])}
  <p>Un punto básico equivale a 0,01 %. Se simulan aperturas con impacto. Un salto de precio puede superar el freno. Si ambas barreras son posibles en una vela, se aplica la pérdida primero.</p>
  <p>Si la primera validación falla por riesgo, actividad o concentración, la regla se descarta sin puntuar. Entre las restantes se priorizan el margen neto y la ventaja frente a la referencia, con penalizaciones por caídas, rotación, variabilidad y complejidad.</p>
  ${note('No hay órdenes reales, modelos en vivo ni cambios de energía. La prueba de 15 minutos es solo ficticia.','shield')}</div>`,
  'dl-help',btn('Entendido','close','','primary'));
