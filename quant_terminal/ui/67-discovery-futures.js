/* Perpetuos. El mismo coordinador admite una sola investigación activa. */
const fp={profile:'balanced',scenario:'positive',seed:2802,assets:['BTC','ETH'],tab:'summary',fold:0};
const fpConfig=c=>['perpetual','asd02'].includes(c?.source);
const fpScenarios={positive:'Señal positiva fuerte',negative:'Señal negativa fuerte',partial:'Señal solo en BTC',
  friction:'Señal débil frente a costos',iid:'Ruido independiente',common:'Ruido compartido',
  tails:'Colas pesadas',volatility:'Volatilidad cambiante'};
const fpTerms={
  'Futuro perpetuo':'Contrato sin vencimiento que sigue el precio de un activo. El ejercicio usa contratos lineales liquidados en USDT.',
  'Largo · long':'La posición gana si sube el precio lo suficiente para pagar los costos.',
  'Corto · short':'La posición gana si el precio baja lo suficiente para pagar los costos.',
  'Financiación · funding':'Pago entre posiciones abiertas. Con tasa positiva paga el largo y cobra el corto. Con tasa negativa ocurre lo contrario.',
  'Puntos básicos · pb':'100 pb equivalen al 1 %. Una previsión de 20 pb es un movimiento estimado del 0,20 %.',
  'Caída · drawdown':'Pérdida desde el mayor valor que alcanzó la cuenta, incluyendo el resultado de posiciones abiertas.',
  'Incertidumbre':'Otros períodos o selecciones pueden dar resultados distintos. Los intervalos del informe describen la regla ya elegida.',
  'Sobreajuste':'Se produce cuando una regla aprende coincidencias que dejan de servir en el período siguiente.',
  'Precio de marca':'Valor usado para medir el riesgo de una posición abierta. Para entrar y salir se simula el precio negociado, con impacto.',
  'Referencia':'Apuesta por la dirección del último movimiento horario cuando alcanza a cubrir el costo estimado. Usa los mismos límites.',
  'Interior y exterior':'Se comparan dos períodos en ASD-02 y tres en ASD-03. Se guarda una regla o efectivo y se prueba esa decisión en el período siguiente.',
  'Cuenta de fondeo':'Ejemplo de objetivo y pisos de pérdida aplicado a una cuenta simulada. Es independiente del pago de financiación de los contratos.'
};
Object.assign(glossary,fpTerms);
const dlMarkets=value=>choices({spot:'Contado',futures:'Futuros perpetuos'},value,'dlMarket','Mercado de investigación','fp-market');
const fpHelp=()=>btn('Glosario','fpHelp','help','ghost');
const fpBack=()=>btn('Futuros perpetuos','fpNew','left');
const fpFacts=items=>`<div class="dl-facts">${items.map(([k,v])=>`<div><span>${k}</span><b>${v}</b></div>`).join('')}</div>`;
const fpField=(label,id,values,value)=>`<label class="field">${label}<select id="fp${id}">${options(values,value)}</select></label>`;
const fpNumber=(label,id,value,max,min=1)=>`<label class="field">${label}<input type="number" id="fp${id}" value="${value}" min="${min}" max="${max}" step="1" required></label>`;
const fpCodes=coins=>coins.map(k=>`<span class="row">${coin(k,true)}${k}</span>`).join('');
actions.fpHelp=()=>dialog('Futuros perpetuos · Glosario',`<div class="stack">
  <p>ASD-02 ensaya 16 reglas por corte. La investigación nocturna de ASD-03 explora hasta 240. Se elige por puntuación y riesgo. Los tres cortes miden el procedimiento completo, incluyendo las veces que se queda en efectivo.</p>
  <div class="search-list dl-terms">${Object.entries(fpTerms).map(([k,v])=>`<details><summary>${k}</summary><p>${v}</p></details>`).join('')}</div>
  ${note('Investigación exploratoria. No habilita señales actuales, cuentas, órdenes ni confirmación científica.','shield')}</div>`,
  'dl-help',btn('Entendido','close','','primary'));

actions.dlMarket=(_,v)=>v==='futures'?fpSetup():dlConfigure();
async function fpNew(){
  const serial=dl.serial, id=epoch;
  const [opt,now]=await Promise.all([dlApi('options'),dlApi('status')]);
  if(id!==epoch||serial!==dl.serial) return;
  dl.opt=opt;
  if(dlBusy(now)) return dlStartView(now);
  dl.run=null;
  fpSetup();
}
actions.fpNew=b=>pending(b,fpNew);

function fpSetup(){
  const f=dl.opt.futures, h=f.history;
  const profiles={saving:dl.profiles.saving,balanced:dl.profiles.balanced,intensive:dl.profiles.intensive};
  const ready=f.available?note('Archivos locales detectados. Se verificará cada huella antes de entrenar.','verified'):
    note('Faltan originales o cambió el manifiesto. Podés leer el informe sin los archivos de mercado.','info','warn');
  const selector=assets.map(k=>btn(coin(k,true)+k+`<span>${icon('check',14)}</span>`,'fpAsset','','',
    `data-value="${k}" aria-pressed="${fp.assets.includes(k)}"`)).join('');
  dlShow('fpSetup',`${dlHeading('Investigación local con contratos perpetuos y capital ficticio.',dlMarkets('futures')+fpHelp()+dlHistoryButton())}
    <div id="fpSetup" class="stack">
    ${calEntry()}
    ${multiEntry()}
    ${alphaEntry()}
    ${nightEntry()}
    <h2>ASD-02 · Predicciones a cuatro horas</h2>
    <div class="fp-band panel">${metric('Cuenta compartida','10.000 USDT','Capital virtual por período')}
      ${metric('Exposición máxima','1×','Hasta 20 % por contrato')}
      ${metric('Freno por caída','8 %','Desde el máximo observado')}
      ${metric('Búsqueda automática','16 reglas','3 cortes posteriores')}</div>
    <div class="fp-pair">
      <section class="panel dl-card">
        <div class="between wrap"><h2>Ejercicio local</h2>${synthetic()}</div>
        <p>Entrená con precios inventados. El programa decide entre comprar, vender en corto o quedarse en efectivo.</p>
        <div class="dl-group"><span class="label">Perpetuos en USDT · 1 ene – 24 feb 2000 UTC</span>
          <div class="dl-picks" role="group" aria-label="Contratos ficticios">${selector}</div></div>
        <div class="fp-fields">${fpField('Escenario','Scenario',fpScenarios,fp.scenario)}${fpNumber('Semilla','Seed',fp.seed,2147483647,0)}</div>
        <p class="small" id="fpHint" aria-live="polite"></p>
        ${btn('Probar con datos ficticios','fpTrial','play','primary dl-start fp-bottom','id="fpTrial"')}
      </section>
      <section class="panel dl-card">
        <div class="between wrap"><h2>Investigación ASD-02</h2>${tag('Histórico cerrado')}</div>
        <p>El estudio de Binance USDⓈ-M terminó en efectivo en los tres cortes. Podés revisar cada descarte sin iniciar otro cálculo.</p>
        <div class="row wrap fp-coins">${fpCodes(h.assets)}</div>
        ${fpFacts([['Datos de desarrollo','2021 y 2022 · 1 h UTC'],['Evaluación interna','Tres períodos de 2022'],['Diseño','Ridge y árboles pequeños']])}
        ${ready}
        <div class="fp-actions fp-bottom">${btn('Ver investigación ASD-02','fpStudy','research','','id="fpStudy"')}
          ${btn('Reproducir estudio registrado','fpReplay','restart','ghost',`id="fpReplay" ${f.available?'':'disabled'}`)}</div>
      </section>
    </div>
    <section class="panel fp-resources">
      ${fpField('Perfil de recursos','Profile',profiles,fp.profile)}
      <div id="fpLimits"></div>
      <button type="button" class="btn text" data-do="fpLimits">Reglas y límites ${icon('info',16)}</button>
    </section>
    ${note('Cálculo local y finito. Podés minimizar, pausar y reanudar. Sin órdenes reales ni confirmación científica.','shield')}
    </div>`);
  $('#fpScenario').onchange=e=>{fp.scenario=e.target.value;fpChange();};
  $('#fpSeed').oninput=e=>{fp.seed=e.target.valueAsNumber;fpChange();};
  $('#fpProfile').onchange=e=>{fp.profile=e.target.value;fpChange();};
  fpChange();
}
function fpChange(){
  const hw=dl.opt.profiles[fp.profile], c=fp.scenario;
  const invalid=!fp.assets.length?'Elegí al menos un activo.':!$('#fpSeed').checkValidity()?'Ingresá una semilla entera entre 0 y 2147483647.':
    c==='partial'&&(!fp.assets.includes('BTC')||fp.assets.length<2)?'La señal parcial requiere BTC y otro activo.':'';
  $('#fpTrial').disabled=!!invalid;
  $('#fpHint').textContent=invalid||(['positive','negative','partial'].includes(c)?'La señal se creó a propósito para practicar. No demuestra rentabilidad.':
    c==='friction'?'La señal es menor que el costo estimado. El ruido puede ocultar esa diferencia.':'Este ejemplo no tiene una señal programada. El resultado puede deberse al azar.');
  $('#fpHint').classList.toggle('warn-text',!!invalid);
  $('#fpLimits').innerHTML=`<b>${hw.workers} proceso${hw.workers===1?'':'s'} · ${num(hw.ram,0)} MiB de RAM · 1 hilo por proceso</b>
    <small>Con 2 procesos y valores iniciales · Ejercicio ≈ 6 s · Histórico ≈ 38 s</small>
    <small>Máximos acumulados · Ejercicio 30 min y 256 MiB · Histórico 60 min y 768 MiB · CPU 6.600 s</small>`;
}
actions.fpAsset=(b,k)=>{
  fp.assets=toggleList(fp.assets,k);
  b.setAttribute('aria-pressed',fp.assets.includes(k));
  fpChange();
};
function fpPolicy(){
  return `<div class="stack">
  <p>Una cuenta de 10.000 USDT por período puede abrir largos y cortos. Cada contrato toma como máximo el 20 %. El lote de nuevas entradas tiene un tope preventivo del 98 %.</p>
  <p>La vela que empieza a las 10 UTC se conoce al cierre de las 11. La entrada se intenta a las 12 y la salida a las 16. Cada ajuste usa solo etiquetas maduras.</p>
  ${fpFacts([['Variables','Precio, rango, volatilidad, actividad y marca'],['Modelo','Ridge o boosting de árboles pequeños'],
    ['Costo estimado de ida y vuelta','16 pb, con 2 pb de provisión de financiación'],['Comisión, spread y deslizamiento por lado','5 + 1 + 1 pb · Adverso 8 + 2 + 4 pb'],
    ['Actividad mínima','6 cierres en 3 días por período'],['Concentración máxima de ganancias','60 % en una operación'],
    ['Volumen de la señal','Mínimo 2.000.000 USDT'],['Capacidad','0,1 % del volumen y hasta 20 % del capital'],
    ['Presupuesto','48 ensayos interiores y 3 exteriores'],['Disco libre reservado en histórico','8 GiB']])}
  <p>Se suman largos y cortos en valor absoluto. Al superar 1× o caer un 8 % se bloquean nuevas entradas y se ordena cerrar en la próxima apertura. Los pisos de fondeo se estudian después.</p>
  ${note('En cada exterior se exige actividad, riesgo admisible, neto y exceso positivos. El neto adverso medio también debe ser positivo.','shield')}
  </div>`;
}
actions.fpLimits=()=>dialog('Reglas y límites',fpPolicy(),'dl-help',btn('Entendido','close','','primary'));
actions.fpTrial=b=>dlControl(b,'start',{config:{source:'perpetual',assets:fp.assets,seed:fp.seed,scenario:fp.scenario},budget:{profile:fp.profile}});
actions.fpReplay=()=>dialog('Reproducir estudio registrado',`<div class="stack">
  <p>Se abrirá otro diario con los cinco contratos de 2021 y 2022, los mismos precios, financiación, cortes, 16 reglas y semilla 2802. No se descargarán archivos.</p>
  ${fpFacts([['Perfil',dl.profiles[fp.profile]],['Presupuesto','60 min activos · 6.600 s CPU · 768 MiB'],
    ['Medición local de referencia','38 s con dos procesos']])}
  ${note('La reproducción comprueba la misma investigación. No suma evidencia independiente.','shield')}</div>`,'',
  btn('Volver','close','','ghost')+btn('Iniciar reproducción','fpConfirm','play','primary'));
actions.fpConfirm=b=>dlControl(b,'start',{config:{source:'asd02'},budget:{profile:fp.profile}});
