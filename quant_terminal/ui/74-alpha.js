/* El presupuesto mostrado pertenece al perfil verificado. El cliente nunca modifica la receta. */
const alpha={source:'asd04',preset:'night',scenario:'positive',rev:0};
const alphaApi=(action,p={})=>api('alpha_'+action,p);
const alphaSources={asd04:'Investigación histórica exploratoria ASD-04',synthetic:'Demostración sintética',calibration:'Calibración estadística local'};
const alphaPresets={test:'Prueba rápida · 15 min',balanced:'Equilibrado · 2 h',night:'Deep Research nocturno · 8 h',intensive:'Intensivo · 24 h'};
const alphaScenarios={...nightScenarios,partial:'Señal de contexto en un contrato',break:'Cambio de régimen'};
const alphaHistoryButton=(label='Historial')=>btn(label,'alphaHistory','clock');
const alphaSize=mib=>bytes(mib*2**20);
const alphaLabel=s=>s.parent?'Réplica · '+alphaSources[s.config.source]:alphaSources[s.config.source];
const alphaHash=(k,v)=>`<div class="dl-hash"><small>${esc(k)}</small><code>${esc(v)}</code></div>`;
const alphaView=(s,title='Abrir')=>btn(title,'alphaReview','right','text',`data-value="${esc(s.id)}"`);
const alphaBack=()=>link('Discovery Lab','discovery','left');
const alphaHelp=()=>btn('¿Cómo funciona?','alphaHelp','help','ghost');
const alphaEntry=()=>`<section class="night-entry panel" id="alphaEntry">
  <div class="night-glyph">${icon('moon',23)}</div>
  <div><h2>Alpha Discovery V2</h2><p>ASD-04 · Deep Research nocturno de hasta 8 h en cinco futuros perpetuos. Todo se simula en este equipo.</p></div>
  <div class="row wrap">${alphaHistoryButton('Historial V2')}${btn('Alpha Discovery V2','alphaSetup','arrow','primary')}</div></section>`;

actions.alphaSetup=()=>alphaSetup();
actions.alphaHistory=()=>alphaHistory();
actions.alphaReview=(_,id)=>alphaOpen(id);
actions.alphaRetry=()=>alphaCheck();
actions.alphaHelp=()=>dialog('Cómo funciona Alpha Discovery V2',`<div class="stack">
  <p>El investigador prueba reglas de continuación, reversión, compresión y expansión, precio con volumen y marca, y especialistas por régimen. Compara reglas directas, regresión y árboles con los mismos costos y límites.</p>
  <p>En tres ventanas interiores compara largos, cortos y abstenciones. Solo elige una regla con margen neto y adverso positivos y puntaje mayor que cero. Si ninguna cumple, guarda efectivo. Cada corte exterior mide la decisión ya congelada.</p>
  <p>Una candidatura necesita tres exteriores válidos con ganancia neta en cada uno, media adversa positiva, actividad suficiente, ganancias distribuidas y riesgo controlado. Se evalúa el procedimiento completo. Las reglas elegidas pueden variar entre cortes.</p>
  <p>La calibración usa precios ficticios con ruido y señales conocidas. Hay pocas repeticiones y menos ensayos que en Deep Research. La probabilidad de confundir azar con ventaja sigue sin establecerse.</p>
  <div class="search-list dl-terms">${['Sharpe','Drawdown','Profit Factor','Punto básico','Slippage','Exposición','Funding','Sobreajuste'].map(k=>`<details><summary>${k}</summary><p>${glossary[k]}</p></details>`).join('')}</div>
  ${note('La PC debe quedar encendida y sin suspensión. La aplicación trabaja sin conexión y no modifica la energía de Windows.','moon')}
  </div>`,'dl-help',documentLink('alpha-discovery-v2-user-guide.md','Leer guía completa')+btn('Entendido','close','','primary'));

async function alphaRestore(){
  if(dl.screen==='alphaSetup') return alphaSetup();
  if(dl.screen==='alphaHistory') return alphaHistory();
  return alphaOpen(alpha.run.id,true);
}
async function alphaSetup(){
  dl.run=null;
  dlShow('alphaSetup',loading('Revisando diarios y plan de investigación…'));
  const serial=dl.serial;
  try{
    const [opt,{items}]=await Promise.all([alphaApi('options'),alphaApi('history')]);
    if(serial!==dl.serial) return;
    const active=items.find(nightBusy);
    if(active) return alphaTrack(active);
    alpha.opt=opt;
    alpha.primary=items.find(s=>s.config?.source==='asd04'&&!s.parent);
    alpha.canRepeat=items.some(s=>s.state==='completed'&&!s.parent);
    alphaForm();
  }catch(e){
    if(serial===dl.serial) dlShow('alphaSetup',empty('Preparación bloqueada',esc(e.message),alphaBack()+alphaHistoryButton(),'info'));
  }
}
function alphaForm(){
  const {source,preset,scenario,opt:o}=alpha;
  const real=source==='asd04', cal=source==='calibration', previous=real&&alpha.primary;
  const modes=Object.fromEntries(Object.entries(alphaPresets).filter(([k])=>real?['night','intensive'].includes(k):!cal||k!=='intensive'));
  const scenarios=Object.fromEntries(o.scenarios.map(k=>[k,alphaScenarios[k]||k]));
  const description=real?'Enero de 2021 a diciembre de 2022 UTC · Entradas de Binance USDⓈ-M ya estudiadas. Los cinco contratos son supervivientes conocidos.':
    cal?'Campañas ficticias con ruido y señales conocidas. Miden la respuesta del procedimiento a escala reducida. La calibración completa de la búsqueda profunda sigue pendiente.':
    'Series generadas localmente. Podés comprobar la búsqueda y practicar la recuperación sin consumir la primaria histórica.';
  const advancedPlan=advanced()?dlCard('Receta registrada',`
    <p>El puntaje parte de la menor media neta entre base y adverso. Descuenta caída, dispersión y complejidad en puntos básicos. Las referencias direccional, pasiva y de efectivo se comparan aparte.</p>
    ${alphaHash('SHA-256 de la receta',o.recipe)}
    <details><summary>Ver parámetros, semillas, filtros y presupuestos</summary><pre>${esc(JSON.stringify(o.recipe_data,null,2))}</pre></details>`):'';
  dlShow('alphaSetup',`${heading('Alpha Discovery V2','ASD-04 · Busca y evalúa reglas de trading mediante simulaciones locales.',alphaBack()+alphaHelp()+alphaHistoryButton())}
    <section class="dl-layout" id="alphaSetup">
      <div class="stack">
        ${dlCard('Plan de investigación',`<div class="alpha-fields">
          ${fpField('Modalidad','AlphaMode',alphaSources,source)}
          ${fpField('Perfil de trabajo','AlphaPreset',modes,preset)}
          ${source==='synthetic'?fpField('Escenario ficticio','AlphaScenario',scenarios,scenario):''}
        </div>
        <p>${description}</p>
        <div class="row wrap fp-coins">${fpCodes(o.assets)}</div>
        <div class="night-steps">
          <div><b>Exploración</b><small>5 familias · 1 h y 4 h</small></div>
          <div><b>Selección</b><small>3 ventanas interiores</small></div>
          <div><b>Evaluación</b><small>3 cuentas separadas</small></div>
        </div>
        ${fpFacts([['Capital simulado por corte','10.000 USDT'],['Gastos por lado','7 pb base · 14 pb adverso'],['Configuraciones válidas',num(o.grammar,0)],['Techo histórico global','120.000 ensayos']])}
        <small>Incluye financiación aparte. Cada intento cuenta por configuración y corte. Las podas y los reintentos consumen presupuesto.</small>`,tag('v'+esc(o.version),'local'))}
        ${dlCard('Alcance exploratorio',`<p>${esc(o.calibration)} Ninguna estrategia está confirmada. La investigación puede terminar con cero candidatos. Todas las operaciones son simuladas.</p>
          <div class="between wrap">${documentLink('alpha-discovery-v2-user-guide.md','Guía de uso')}${alpha.canRepeat?alphaHistoryButton('Reproducir campaña'):''}</div>`)}
        ${advancedPlan}
      </div>
      ${dlCard(previous?'Primaria registrada':'Antes de iniciar',previous?`
        ${note('Esta investigación ya tiene un diario. Abrilo para revisar el estado y recuperar una pausa.','clock')}
        <div class="between wrap">${dlBadge(previous.state)}${alphaView(previous,'Abrir primaria')}</div>`:`
        <div id="alphaCheck" role="status"></div>
        <div id="alphaApproval"></div>
        ${btn(real?'Iniciar Deep Research':cal?'Iniciar calibración':'Iniciar demostración','alphaStart','play','primary dl-start','id="alphaStart" disabled')}
        <small>Dejá la PC encendida y sin suspensión. El plan puede terminar antes de agotar el tiempo.</small>
        ${alphaHash('Diarios y exportaciones privadas',o.folder)}`,tag(real?'Histórico':'Ficticio',real?'historical':'demo'),'alpha-preflight')}
    </section>`);
  $('#fpAlphaMode').onchange=e=>{
    alpha.source=e.target.value;
    alpha.preset=alpha.source==='asd04'?'night':'test';
    dlRestore(alphaForm);
  };
  $('#fpAlphaPreset').onchange=e=>{alpha.preset=e.target.value;dlRestore(alphaForm);};
  if(previous) $('#fpAlphaPreset').disabled=true;
  if($('#fpAlphaScenario')) $('#fpAlphaScenario').onchange=e=>{alpha.scenario=e.target.value;alphaCheck();};
  if(!previous) alphaCheck();
}

async function alphaCheck(){
  const root=$('#alphaCheck'), start=$('#alphaStart'), approval=$('#alphaApproval'),rev=++alpha.rev;
  const {source,scenario,preset}=alpha, config=source==='synthetic'?{source,scenario}:{source};
  const payload={config,budget:{preset}};
  start.disabled=true;
  approval.innerHTML='';
  alpha.prepared=null;
  root.innerHTML=loading(source==='asd04'?'Verificando los originales locales sin simular…':'Comprobando recursos…');
  try{
    if(alpha.checking) await alpha.checking.catch(()=>{});
    if(!root.isConnected||rev!==alpha.rev) return;
    alpha.checking=alphaApi('check',payload);
    const check=await alpha.checking;
    if(!root.isConnected||rev!==alpha.rev) return;
    const b=check.budget, h=check.hardware;
    const ready=source==='asd04'?check.proof.months+' registros mensuales verificados':'Datos ficticios · Equipo preparado';
    root.innerHTML=`<div class="stack">
      <div class="row positive">${icon('verified')}<b>${ready}</b></div>
      <div class="alpha-target">${metric('Objetivo registrado',num(check.trials,0),'ensayos en total')}${metric('Proyección prudente',num(check.projection,0),'según recursos')}</div>
      ${check.projection<check.trials?'<small>La proyección deja margen para verificar y cerrar. Si se agota el presupuesto antes de cumplir el plan, el intento queda incompleto.</small>':''}
      ${fpFacts([['Tiempo activo · CPU',nightClock(b.seconds)+' · '+nightClock(b.cpu)],['Trabajadores',b.workers+' × 1 hilo'],
        ['Tope de RAM',alphaSize(b.ram)],['Disco libre',alphaSize(h.free)],['Diario, temporales y ZIP',alphaSize(b.output)],['Reserva adicional',alphaSize(b.reserve)]])}
      </div>`;
    approval.innerHTML=b.output>4096?`<label class="row"><input type="checkbox" id="alphaDisk">Acepto ampliar la cuota a ${alphaSize(b.output)} con las exportaciones.</label>`:
      `<small>Al iniciar aceptás usar hasta ${alphaSize(b.output)} de espacio local, incluidos los ZIP.</small>`;
    const disk=$('#alphaDisk');
    if(disk) disk.onchange=()=>{start.disabled=!disk.checked;};
    alpha.prepared={payload,b};
    start.disabled=Boolean(disk);
  }catch(e){
    if(root.isConnected&&rev===alpha.rev) root.innerHTML=note('Inicio bloqueado. '+esc(e.message),'info','warn')+btn('Volver a comprobar','alphaRetry','restart','text');
  }
}
actions.alphaStart=b=>{
  if(!alpha.prepared||$('#alphaDisk')&&!$('#alphaDisk').checked) return;
  if(alpha.prepared.b.preset==='intensive'){
    dialog('Confirmar el perfil Intensivo',`<p>Esta sesión independiente puede consumir hasta 24 horas activas y 72 horas de CPU. Mantiene el tope histórico de 120.000 ensayos y no extiende una campaña previa.</p>
      <p>Cuota aceptada con exportaciones · ${alphaSize(alpha.prepared.b.output)}</p>`,'',
      btn('Volver','close','','ghost')+btn('Confirmar e iniciar 24 h','alphaConfirm','play','primary'));
    return;
  }
  return alphaLaunch(b,false);
};
actions.alphaConfirm=b=>alphaLaunch(b,true);
async function alphaLaunch(button,confirmed){
  const {payload:{config,budget},b}=alpha.prepared;
  const inputs=$$('#alphaSetup select,#alphaDisk,#alphaStart').filter(el=>el!==button);
  inputs.forEach(el=>el.disabled=true);
  try{
    await alphaControl(button,'start',{config,budget:{...budget,accepted:true,confirmed,trials:b.trials}});
  }catch(e){
    closeDialog();
    inputs.forEach(el=>el.disabled=false);
    if($('#alphaCheck')) alphaCheck();
    throw e;
  }
}
