const glossary = {
  'Agente IA':'La simulación admite una regla determinista y un modelo estadístico local. Solo el segundo aprende de ejemplos sintéticos. Ambos respetan los mismos límites.',
  'Stop':'Límite para intentar salir si el precio se mueve en contra. Un salto o la falta de liquidez pueden aumentar la pérdida.',
  'Objetivo':'Nivel previsto para intentar salir a favor. El beneficio potencial supone alcanzarlo y poder ejecutar.',
  'ATR':'Media del rango verdadero de 14 minutos cerrados. Incluye la distancia al cierre anterior.',
  'Long':'Posición larga. Gana en bruto si el precio sube desde la entrada.',
  'Short':'Posición corta. Gana en bruto si el precio baja desde la entrada.',
  'Exposición':'Importe de las posiciones simuladas al precio de marca. Se suman ambos sentidos sin compensarlos.',
  'Brier':'Error cuadrático medio entre la probabilidad de subida y lo que sucedió. Un valor menor indica menos error para ese evento y esa muestra.',
  'Vela':'Resume un período con cuatro precios. La mecha marca el mínimo y el máximo. El cuerpo une la apertura y el cierre.',
  'Perpetuo':'Contrato que sigue a un activo y no tiene fecha de vencimiento. Su precio puede diferir del de contado.',
  'Contado':'Mercado del activo en sí. Las series de contado se registran por separado de los contratos perpetuos.',
  'Volumen':'Cantidad del activo negociada en un intervalo. Una misma unidad puede cambiar de manos muchas veces.',
  'EMA':'Promedio móvil que da más importancia a los precios recientes. EMA 20 usa un factor de 2/21 por vela.',
  'VWAP':'Precio medio ponderado por el volumen negociado. Aquí empieza de nuevo cada día a las 00:00 UTC.',
  'Open Interest':'Cantidad de contratos que permanecen abiertos. Aquí se expresa en unidades del activo. Por sí sola no indica una dirección.',
  'Funding':'Pago periódico entre los dos lados de un contrato perpetuo. Una tasa positiva implica que el lado largo paga al corto.',
  'Delta':'Compras agresoras menos ventas agresoras en un intervalo. Se cuenta el lado que inició cada transacción.',
  'CVD':'Suma del delta desde el inicio de la sesión. Refleja operaciones ejecutadas y puede subir aunque baje el precio.',
  'Footprint':'Huella del volumen ejecutado en cada precio. Distingue si quien inició la operación compró o vendió.',
  'POC':'Punto de control. Es el nivel de precio donde más unidades se negociaron durante la vela seleccionada.',
  'Libro de órdenes':'Muestra las órdenes de compra y venta que siguen visibles. Pueden cambiar o retirarse sin llegar a ejecutarse.',
  'Liquidez':'En este visor es la cantidad visible cerca del precio medio. Estar en el libro no garantiza una ejecución futura.',
  'OBI':'Desequilibrio del libro. Compara las cantidades de compra y venta visibles a 10 puntos básicos. Va de −1 a +1 y requiere cobertura en ambos lados.',
  'Spread':'Distancia entre la mejor compra y la mejor venta. Se expresa aquí en puntos básicos respecto del precio medio.',
  'Punto básico':'Un punto básico (pb) equivale a 0,01 %. Por ejemplo, 10 pb son 0,10 %.',
  'Backtesting':'Reproduce reglas sobre una secuencia de precios ya conocida para estudiar qué habría sucedido. La sección Backtesting usa ejemplos sintéticos. Research Lab también permite probar reglas en históricos de futuros.',
  'Equity':'Valor del capital simulado en cada momento. Incluye el efectivo y la posición abierta valorada al precio de la simulación.',
  'PnL':'Ganancia o pérdida de la simulación. El resultado bruto precede a los costos. El neto ya descuenta comisiones y deslizamiento.',
  'Drawdown':'Caída del capital simulado desde el máximo alcanzado hasta ese momento. Una caída máxima mayor implica un descenso más profundo.',
  'Slippage':'Diferencia entre el precio esperado y el precio al que se simula la ejecución. Aquí el costo se aplica a cada lado.',
  'Win Rate':'Porcentaje de operaciones cerradas con resultado neto positivo.',
  'Profit Factor':'Suma de ganancias netas dividida por el valor absoluto de las pérdidas netas. No se calcula si no hay pérdidas.',
  'Expectancy':'Resultado neto medio de una operación cerrada. Con pocas operaciones puede ser muy inestable.',
  'Ventaja económica':'Evidencia fiable de que una regla supera su referencia después de costos. Quant Backtest aún no confirmó ninguna.',
  'Preflight':'Comprobaciones previas para decidir si una pregunta puede evaluarse con los datos y la precisión disponibles.',
  'Replay causal':'Revela el mercado de una vela cerrada a la siguiente y mantiene ocultas las posteriores. Este modo no prueba causalidad.',
  'UTC':'Hora universal coordinada. Las fechas y los horarios de los gráficos se muestran en UTC para poder comparar fuentes.',
  'Integridad':'Verificación de que los archivos coinciden con las fuentes registradas. Una huella SHA-256 permite detectar cambios de contenido.',
};
function term(word, label=word) {
  return `<button class="term" type="button" title="${esc(glossary[word])}" data-do="meaning" data-value="${esc(word)}">${esc(label)}</button>`;
}
actions.meaning = (_,word)=>dialog(esc(word),`<p class="dim">${esc(glossary[word])}</p>`,'',btn('Ver glosario','glossary','research','ghost')+btn('Entendido','close','','primary'));
const norm = s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
function searchPanel(glossaryOnly=false) {
  const entries = [];
  if (!glossaryOnly) {
    for (const [key,label] of Object.entries(names)) entries.push([label, link(label,key,key,'ghost search-item')]);
    for (const a of assets) entries.push([a+' '+symbols[a], btn(coin(a,true)+a+' · '+symbols[a],'asset','','ghost search-item',`data-value="${a}"`)]);
  }
  for (const [key,value] of Object.entries(glossary).sort()) entries.push([key+' '+value,`<details><summary>${key}</summary><p>${value}</p></details>`]);
  dialog(glossaryOnly?'Glosario':'Buscar en Quant Terminal',`<label class="finder">${icon('search')}<input id="searchBox" aria-label="Buscar" type="search" placeholder="${glossaryOnly?'Buscar un concepto':'Sección, moneda o concepto'}" autocomplete="off"></label><div id="searchList" class="search-list"></div>`,'search-dialog');
  const input = $('#searchBox');
  input.oninput = ()=>{
    const query = norm(input.value.trim());
    $('#searchList').innerHTML = entries.filter(([text])=>norm(text).includes(query)).map(x=>x[1]).join('') || '<p>Sin coincidencias. Probá con otra palabra.</p>';
  };
  input.onkeydown = e=>{
    if(e.key==='Enter') $('#searchList button, #searchList summary')?.click();
    if(e.key==='Escape') {e.preventDefault();closeDialog();}
  };
  input.oninput();
  input.focus();
}
actions.glossary = ()=>searchPanel(true);
actions.find = ()=>searchPanel();
actions.asset = (_,asset)=>navigate('market',{asset});
actions.theme = async ()=>{
  await save({theme:prefs.theme==='dark'?'light':'dark'});
  repaint?.();
  if(view==='settings') navigate('settings');
};
actions.mode = async (b,mode)=>{
  if (mode===prefs.mode) return;
  await save({mode});
  navigate(view,{resume:true});
};
function syncBarPreferences() {
  // Mantener los botones durante un guardado asíncrono conserva el foco del teclado.
  const button = $('#bar [data-do=theme]');
  const dark = prefs.theme==='dark';
  button.title = dark?'Tema claro':'Tema oscuro';
  button.setAttribute('aria-label',button.title);
  button.innerHTML = icon(dark?'sun':'moon');
  $$('#bar [data-do=mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.value===prefs.mode));
}
function chromeUI() {
  const item = key=>`<button class="nav-item" aria-label="${names[key]}" title="${names[key]}" data-go="${key}" ${view===key?'aria-current="page"':''}>${icon(key,20)}<span>${names[key]}</span></button>`;
  $('#sidebar').innerHTML = `<button class="brand" aria-label="Quant Terminal · Inicio" data-go="home">${logo}<span>Quant <b>Terminal</b></span></button>
    <nav aria-label="Principal">
      ${item('home')}${item('researcher')}${item('agent')}${item('discovery')}${item('market')}${item('flow')}${item('lab')}${item('research')}${item('data')}
      <hr>${item('live')}
    </nav>
    <div class="side-foot">
      ${item('settings')}
      <button type="button" data-go="live" id="service" class="service" title="Estado de la conexión pública">${icon('screen',18)}<span id="serviceLabel">Modo local</span></button>
      <small>Quant Backtest · ${esc(state.version)}</small>
    </div>`;
  $('#bar').innerHTML = `<span class="breadcrumb">${names[view]}</span>
    <button type="button" class="find" data-do="find" title="Buscar · Ctrl+K" aria-label="Buscar en Quant Terminal">${icon('search',16)}<span>Buscar</span><kbd>Ctrl K</kbd></button>
    <span class="spacer"></span><div hidden id="nightBadge"></div><div hidden class="row" id="aiBadge"></div>
    ${choices({simple:'Simple',advanced:'Avanzado'},prefs.mode,'mode','Nivel de experiencia')}
    <div class="vline"></div>${ibtn('Cambiar tema','theme','')}
    ${btn('<span>Ayuda</span>','glossary','help','ghost help','aria-label="Abrir glosario" title="Glosario · F1"')}`;
  syncBarPreferences();
  updateService(view==='agent'&&ai.mode==='observer'&&ai.data?.rows?ai.data:activeStatus);
  aiBadge();
  nightBadge();
}
function updateService(status=activeStatus) {
  if (!status || !$('#service')) return;
  const active = ['running','stopping','starting'].includes(status.state);
  const ok = status.state==='running' && (status.rows?
    ['BTC','ETH'].every(a=>status.rows[a].quality==='ok'):
    !status.stale && status.assets.every(a=>a.synced) && status.clock_ok);
  const text = ok?'En vivo':active?(status.state==='stopping'?'Cerrando…':'Sin sincronía'):status.state==='error'?'Error de captura':'Modo local';
  $('#service').innerHTML = icon(active?'live':'screen')+`<span>${text}</span>`;
  $('#service').title = text+' · '+status.message;
  $('#service').className = 'service '+(ok?'positive':(active||status.state==='error')?'warn-text':'');
  if ($('#homeService')) $('#homeService').textContent = active?text:'Captura detenida';
}
function favorites(list, action) {
  return `<div class="coins" role="group" aria-label="Activos favoritos">${assets.map(a=>`<button type="button" title="${symbols[a]}" aria-pressed="${list.includes(a)}" class="btn favorite" data-do="${action}" data-value="${a}">${coin(a,true)}${a}${icon('check',14)}</button>`).join('')}</div>`;
}
const toggleList = (list,k)=>list.includes(k)?list.filter(item=>item!==k):[...list,k];
let welcomePrefs;
function welcome() {
  welcomePrefs={mode:prefs.mode,favorites:prefs.favorites};
  dialog('Bienvenido a Quant Terminal',`<div class="intro">
     <div class="intro-copy">${logo}<h2>Explorá el mercado<br>paso a paso.</h2><p>Leé gráficos, probá reglas con datos ficticios y descubrí qué aprendimos en cada investigación.</p>
     <svg class="cover" viewBox="0 0 340 162" aria-hidden="true">
       <path stroke="currentColor" opacity=".14" fill="none" d="M0 32h340M0 72h340M0 112h340M0 152h340M50 0v162M130 0v162M210 0v162M290 0v162"/>
       ${[[10,82,41,1],[37,103,30,0],[64,75,40,1],[91,42,36,1],[118,37,28,0],[145,64,26,0],[172,57,22,1],[199,39,19,1],[226,34,16,0],[253,42,27,0],[280,19,51,1],[307,35,22,1]].map(([x,y,h,b])=>`<g opacity="${b?.86:.6}" fill="${b?'#6bdac3':'#739698'}"><rect x="${x}" y="${y}" width="13" height="${h}" rx="2"/><rect x="${x+5.5}" y="${y-12}" width="2" height="${h+27}"/></g>`).join('')}
       <path stroke="#e0fbf2" fill="none" opacity=".58" stroke-width="2" d="M0 131C75 173 64 89 129 97S191 129 244 96 289 104 340 67"/>
     </svg><div class="row">${icon('verified')}Sin cuenta ni dinero real</div>
     </div>
     <div class="intro-options stack">
      <h2>¿Cómo querés empezar?</h2><p>Podés cambiar estas opciones más adelante.</p>
      <div class="level-pick">${[['simple','Simple','Guías breves y controles esenciales.'],['advanced','Avanzado','Parámetros, estadísticas y diagnósticos.']].map(([k,t,d])=>`<button type="button" data-do="welcomeMode" data-value="${k}" aria-pressed="${prefs.mode===k}"><span><b>${t}</b><small>${d}</small></span>${icon('check')}</button>`).join('')}</div>
      <div><h3>Tus monedas favoritas</h3>${favorites(prefs.favorites,'welcomeAsset')}</div>
      <div class="between wrap intro-path">${btn('Localizar proyecto','welcomeFolder','folder','text')}<small id="located">${datasetHint()}</small></div>
     </div></div>`,'welcome',btn('Omitir','finishWelcome','','ghost')+'<span class="spacer"></span>'+btn('Backtesting','finishWelcome','lab','','data-value="lab"')+btn('Agente IA','finishWelcome','agent','','data-value="agent"')+btn('Ir al inicio','finishWelcome','arrow','primary','data-value="home"'));
}
function datasetHint() {
  return !currentData?'Buscando datos locales…':currentData.some(r=>r.id==='um-hourly' && r.available)?'Histórico detectado':'Ejemplos incluidos';
}
actions.welcomeFolder = b=>pending(b,async()=>{
  const previous=state.folders.project;
  install(await api('choose',{key:'project'}));
  if(state.folders.project!==previous) {prices=null;homePrices=null;}
  await loadInventory(true);
  if($('#located')) $('#located').textContent=datasetHint();
});
actions.welcomeMode = (_,mode)=>{
  welcomePrefs.mode=mode;
  $$('[data-do=welcomeMode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.value===mode));
};
actions.welcomeAsset = (b,a)=>{
  welcomePrefs.favorites=toggleList(welcomePrefs.favorites,a);
  b.setAttribute('aria-pressed',welcomePrefs.favorites.includes(a));
};
actions.finishWelcome = async (b,route)=>{
  await save({...(route?welcomePrefs:{}),welcomed:true});
  navigate(route||'home');
};
modal.addEventListener('cancel',e=>{
  if (modal.classList.contains('welcome')) {
    e.preventDefault();
    actions.finishWelcome().catch(err=>{closeDialog();toast(err.message,true);});
  } else if(modal.classList.contains('confirm-live')) {
    api('stop').catch(()=>{});
  }
});
document.addEventListener('keydown',e=>{
  if (e.key==='Escape' && !modal.open) document.body.classList.remove('fullscreen');
  if (modal.open) return;
  if (e.ctrlKey && e.key.toLowerCase()==='k') { e.preventDefault(); searchPanel(); }
  if (e.key==='F1') { e.preventDefault(); searchPanel(true); }
});
