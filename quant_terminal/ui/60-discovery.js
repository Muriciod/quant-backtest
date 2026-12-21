/* Discovery Lab. Las vistas leen instantáneas y nunca deciden qué regla compite. */
Object.assign(glossary, {
  'Machine Learning':'Un modelo aprende una relación a partir de ejemplos. Puede aprender ruido y fallar en el período siguiente.',
  'Entrenamiento':'El modelo ajusta sus números mirando únicamente ejemplos anteriores al corte. Esos datos no miden su desempeño futuro.',
  'Validación':'Primero se comparan las reglas en períodos posteriores al ajuste. Solo la elegida llega al período exterior siguiente.',
  'Sobreajuste':'Una regla puede parecer buena por haberse adaptado a coincidencias del pasado. Probar muchas variantes aumenta ese riesgo.',
  'Hiperparámetros':'Son decisiones previas al ajuste, por ejemplo cuántos árboles se permiten. Solo se comparan en las ventanas internas.',
  'Rentabilidad bruta':'Cambio de valor de la simulación antes de comisiones y diferencias de ejecución, sobre el capital inicial.',
  'Rentabilidad neta':'Resultado que queda tras comisiones, spread y deslizamiento, sobre el capital inicial.',
  'Candidato':'En contado, una regla que supera los filtros de ambos interiores y del exterior de un corte. En ASD-02 y ASD-03, el procedimiento debe superar los filtros en los tres exteriores y tener un neto adverso medio positivo. Falta confirmación independiente.',
  'Evidencia independiente':'Requiere datos realmente nuevos y un plan congelado antes de conocerlos. Esta fase está bloqueada.',
  'Costos':'Se cobra al entrar y salir. El precio simulado incluye parte de la distancia entre puntas y un deslizamiento adicional.',
  'Riesgo':'La simulación puede perder capital. Si una cuenta cae un 8 % desde su máximo, deja de aceptar entradas en ese período.',
  'Importancia de variables':'Cuánto peso tuvo cada dato en un ajuste. Las variables relacionadas pueden repartirse el peso. No demuestra causa y efecto.',
  'Sharpe':'Resultado medio por barra dividido por su variación, expresado a escala de un año. Es inestable con períodos cortos o pocas operaciones.',
  'Semilla':'Número que permite generar otra vez los mismos datos ficticios para la misma configuración y versión.',
  'Discovery Lab':'Laboratorio local de reglas para contado y futuros perpetuos. Permite ejercicios ficticios y réplicas fijas. Nunca envía órdenes.',
});
const dl = {
  screen:'config', tab:'summary', charts:[], serial:0, offset:0, compare:[], filter:{},
  models:{logit:'Logística',boost:'Boosting',tree:'Árbol',ridge:'Ridge',boost_return:'Boosting de regresión'},
  groups:{price:'Precio',activity:'Actividad',structure:'Estructura',relative:'Entre activos',basis:'Precio y divergencia de marca'},
  variables:{log1:'Retorno de 1 vela',log6:'Retorno de 6 velas',range12:'Posición en el rango',rms24:'Volatilidad de 24 velas',
    volume24:'Volumen relativo',sin:'Hora UTC · seno',cos:'Hora UTC · coseno',body:'Cuerpo de vela',atr14:'Amplitud media',
    trend:'Tendencia confirmada',relative:'Fuerza relativa',dispersion:'Dispersión'},
  scenarios:{iid:'Ruido independiente',common:'Ruido compartido',tails:'Colas pesadas',volatility:'Cambio de volatilidad',
    ar:'Autocorrelación',drift:'Deriva persistente',signal:'Señal en todos',partial:'Señal en el primero',spot:'ASD-01'},
  targets:{up:'Probabilidad de subida',cost:'Superar el costo base',return:'Retorno futuro'},
  profiles:{saving:'Ahorro',balanced:'Equilibrado',intensive:'Intensivo',custom:'Personalizado'},
  states:{running:'En curso',pausing:'Pausando…',paused:'En pausa',stopping:'Deteniendo…',cancelled:'Detenida',
    failed:'Con error',completed:'Finalizada',limited:'Límite alcanzado',interrupted:'Interrumpida',corrupt:'Revisar diario'},
  widths:{...intervalNames,'30m':'30 min'},
  topics:['Machine Learning','Entrenamiento','Validación','Sobreajuste','Hiperparámetros','Rentabilidad bruta',
    'Rentabilidad neta','Candidato','Evidencia independiente','Costos','Riesgo','Importancia de variables'],
};
const dlApi = (action,p={})=>api('discovery_'+action,p);
const dlBusy = s=>['running','pausing','stopping'].includes(s?.state);
const dlPaused = s=>['paused','interrupted'].includes(s?.state);
const dlData = c=>c.source==='asd02'?tag('Perpetuos · 2021–22'):c.source==='asd'?tag('Contado · 2022'):synthetic();
const dlAssets = c=>c.assets.join(' · ');
const dlLabel = c=>fpConfig(c)?(c.source==='asd02'?'ASD-02 · Futuros perpetuos':'Futuros perpetuos · '+fpScenarios[c.scenario]):
  c.source==='asd'?'ASD-01 · Contado':dl.scenarios[c.scenario];
const dlPeriod = c=>dl.widths[c.interval]+' · '+c.horizon+' velas';
const dlTime = t=>!isNum(t)?'Calculando…':t<60?Math.floor(t)+' s':Math.floor(t/60)+' min'+(Math.floor(t%60)?' '+Math.floor(t%60)+' s':'');
const dlStage = r=>r.stage==='internal'?'Interior':'Exterior';
const dlID = r=>(r.stage==='internal'?'I':'E')+(r.fold+1)+(r.rule?'·'+String(r.rule.number).padStart(2,'0'):'');
const dlStatus = r=>r.joint_state||r.state;
const dlOption = (label,id,values,value,attr='')=>`<label class="field">${label}<select id="dl${id}" ${attr}>${options(values,value)}</select></label>`;
const dlBadge = state=>`<span class="dl-badge ${esc(state)}">${esc(dl.states[state])}</span>`;
const dlHeading = (intro,buttons='')=>heading('Laboratorio de descubrimiento',intro,buttons);
const dlNewButton = ()=>btn('Nueva investigación','dlNew','plus');
const dlHistoryButton = ()=>btn('Historial','dlHistory','clock');
const dlHow = ()=>btn('Cómo funciona','dlHelp','help','ghost');
const dlCard = (title,body,extra='',cls='')=>`<section class="panel dl-card ${cls}"><div class="between wrap"><h2>${title}</h2>${extra}</div>${body}</section>`;
const dlSource = c=>`<div class="row wrap">${dlData(c)}<span>${dlAssets(c)} · ${dlPeriod(c)}</span></div>`;
const dlTrials = c=>Math.min(c.trials,c.features.length*c.models.length*4);
const dlCash = c=>c.assets.length*5000;
const dlName = s=>esc(s.id.slice(0,8).toUpperCase());

function dlClear() {
  clearTimeout(dl.timer);
  dl.charts.forEach(c=>c.destroy());
  dl.charts=[];
  dl.serial++;
}
function dlReset() {
  dl.cfg=structuredClone(dl.opt.defaults);
  dl.budget={...dl.opt.profiles.balanced};
}
function dlShow(screen,content,reset=true) {
  dlClear();
  dl.screen=screen;
  dl.root.innerHTML=content;
  if(reset) {
    main.scrollTop=0;
    main.focus({preventScroll:true});
  }
}
function dlRestore(render) {
  const b=document.activeElement, key=b?.id;
  const selector=b?.dataset.do?`[data-do="${b.dataset.do}"][data-value="${CSS.escape(b.dataset.value||'')}"]`:'';
  const y=main.scrollTop;
  render();
  if(!b?.isConnected) (key?document.getElementById(key):selector?$(selector):null)?.focus({preventScroll:true});
  main.scrollTop=y;
}
function dlStartView(s,keep=false) {
  dl.run=s;
  if(fpConfig(s.config)) return fpRun(s,keep);
  if(!keep) {
    dl.tab='summary';
    dl.compare=[];
    dl.filter={stage:'internal',status:'all',model:'all',fold:'all',sort:'id',desc:false};
  }
  dlDashboard();
}
pages.discovery=async(el,extra,id)=>{
  el.classList.add('dl');
  el.innerHTML=loading('Leyendo recursos y campañas locales…');
  dl.root=el;
  release=dlClear;
  repaint=()=>dl.charts.forEach(c=>c.paint());
  if(extra.alpha) return alphaSetup();
  if(extra.resume && dl.screen.startsWith('cal')) return calRestore();
  if(extra.resume && dl.screen.startsWith('multi')) return multiRestore();
  if(extra.resume && dl.screen.startsWith('alpha')) return alphaRestore();
  const [opt,current]=await Promise.all([dlApi('options'),dlApi('status')]);
  if(id!==epoch) return;
  dl.opt=opt;
  if(!dl.cfg) dlReset();
  if(extra.night) return nightOpen(extra.night);
  if(extra.resume && dl.screen.startsWith('night')) return nightRestore();
  if(extra.resume && dl.screen==='fpSetup') return fpSetup();
  if(extra.resume && dl.screen==='fpStudy') return fpStudy(true);
  if(extra.resume && dl.screen==='history') return dlHistory(dl.offset);
  if(extra.resume && dl.screen==='detail' && dl.detail) return dlDetailView();
  if(extra.resume && dl.screen==='config') return dlConfigure();
  if(extra.resume && dl.run?.id && dl.run.id!==current.id) {
    const review=await dlApi('status',{id:dl.run.id});
    if(id===epoch) dlStartView(review,true);
    return;
  }
  if(current.id && (dl.screen!=='config'||dlBusy(current)||dlPaused(current))) {
    return dlStartView(current,dl.run?.id===current.id);
  }
  dlConfigure();
};
actions.dlHelp=()=>dialog('Cómo funciona Discovery Lab',`<div class="stack">
  <p>Elegí tus datos y recursos. El cálculo sigue mientras usás otras secciones. Si salís, podés continuar desde el historial.</p>
  ${dlTimeline(dl.run?.config||dl.cfg)}
  <p>Cada fila representa un corte en el tiempo. El modelo aprende del pasado, se comparan las reglas en dos períodos y se evalúa solo una elección en el siguiente. Si ninguna cumple los mínimos, se conserva el efectivo.</p>
  ${note('Todos los resultados son exploratorios. La confirmación independiente está bloqueada. No se conecta al agente ni a una cuenta.','shield')}
  <div class="search-list dl-terms">${dl.topics.map(k=>`<details><summary>${k}</summary><p>${glossary[k]}</p></details>`).join('')}</div>
  </div>`,'dl-help',btn('Entendido','close','','primary'));

actions.dlNew=async b=>pending(b,async()=>{
  if(fpConfig(dl.run?.config)) return fpNew();
  const id=epoch;
  const [opt,s]=await Promise.all([dlApi('options'),dlApi('status')]);
  if(id!==epoch) return;
  if(dlBusy(s)) {dlStartView(s);toast('Ya hay una campaña en curso. Podés pausarla para abrir otra.');return;}
  dl.opt=opt; dlReset(); dl.run=null; dlConfigure();
});
actions.dlReview=async (b,sid)=>pending(b,async()=>{
  const id=epoch;
  const s=await dlApi('status',{id:sid});
  if(id===epoch) dlStartView(s);
});
async function dlControl(b,action,p) {
  const id=epoch;
  const old=dl.serial;
  clearTimeout(dl.timer);
  await pending(b,async()=>{
    try {
      const s=await dlApi(action,p);
      if(id!==epoch || old!==dl.serial) return;
      closeDialog();
      dlStartView(s,action!=='start' && action!=='repeat');
    } catch(error) {
      if(id===epoch && old===dl.serial && dl.screen==='run') dlPoll();
      throw error;
    }
  });
}
actions.dlPause=b=>dlControl(b,'pause',{id:dl.run.id});
actions.dlResume=b=>dlControl(b,'resume',{id:dl.run.id});
actions.dlCancel=()=>dialog('Detener investigación',`<p>Se conservarán los ensayos guardados. Los trabajos pendientes se cancelarán y esta campaña quedará cerrada.</p><p>Si querés continuar más tarde, elegí Pausar.</p>`,'',
  btn('Volver','close','','ghost')+btn('Detener','dlStop','stop','danger',`data-value="${dl.run.id}"`));
actions.dlStop=(b,id)=>dlControl(b,'cancel',{id});
actions.dlRepeat=()=>dialog('Repetir investigación',`<div class="stack">${dlSource(dl.run.config)}
  <p>Se guardará otro diario vinculado a <b>${dlName(dl.run)}</b> con la misma semilla y presupuesto. Volver a probar la misma muestra no aporta evidencia independiente.</p>
  ${note(`Hasta ${dl.run.total} evaluaciones · ${dlTime(dl.run.budget.seconds)} · ${dl.run.budget.storage} MiB de disco`,'clock')}</div>`,'',
  btn('Volver','close','','ghost')+btn('Repetir','dlReplicate','restart','primary',`data-value="${dl.run.id}"`));
actions.dlReplicate=(b,id)=>dlControl(b,'repeat',{id});
