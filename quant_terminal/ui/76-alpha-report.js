/* El informe se lee del diario cerrado. Los descartes solo tienen evaluación interior. */
const alphaContexts={any:'Sin filtro',trend:'Tendencia alineada',range:'Lateral',quiet:'Volatilidad baja',active:'Actividad alta',market:'Mercado alineado'};
const alphaSides={both:'Ambos sentidos',long:'Solo largos',short:'Solo cortos'};
const alphaRegimes={up:'Alcista',down:'Bajista',sideways:'Lateral',high_vol:'Volatilidad alta',normal_vol:'Volatilidad media',low_vol:'Volatilidad baja',
  active:'Actividad alta',inactive:'Actividad normal o baja',market_up:'Mercado al alza',market_down:'Mercado a la baja',unknown:'Desconocido'};
const alphaParts={score:'Puntaje',floor:'Menor media neta',drawdown:'Caída',dispersion:'Dispersión',complexity:'Complejidad'};
const alphaParams=r=>nightParams(r)+' · '+alphaContexts[r.context]+' · '+alphaSides[r.side];

async function alphaReport(item,keep){
  dlShow('alphaReport',loading('Abriendo el informe guardado…'));
  const serial=dl.serial;
  try{
    const s=await api('alpha_report',{id:item.id});
    if(serial!==dl.serial) return;
    s.alpha=true;
    alpha.run=fp.report=s;
    if(!keep) Object.assign(fp,{fold:0,tab:'summary',axis:'capital',inside:null,next:null});
    const cal=s.config.source==='calibration';
    const tabs={summary:'Resumen',rules:'Selección',explore:'Configuraciones',decisions:'Decisiones',funded:'Fondeo',calibration:'Calibración'};
    dlShow('alphaReport',`<section class="stack" id="alphaReport">
      ${heading(cal?'Calibración local':'Informe de la mañana','ASD-04 · '+alphaLabel(s)+' · #'+dlName(s),
        alphaHistoryButton()+btn('Nuevo plan','alphaSetup','plus')+btn('Exportar','alphaExports','download','primary'))}
      <div class="night-meta">
        <div class="row wrap">${dlBadge(s.state)}<b>${num(s.done,0)} ensayos · ${nightClock(s.usage.seconds)}</b>
          <span>${alphaPresets[s.budget.preset]}</span></div>
        <div class="row wrap">${!s.parent?btn('Reproducir campaña','alphaRepeat','restart','text'):''}
          ${btn('Ficha técnica','alphaVerify','verified','text')}${alphaHelp()}</div>
      </div>
      ${s.match==null?'':note(s.match?'Coincidieron las huellas de la réplica.':'La réplica difiere de la primaria. Conservá ambos diarios.','info',s.match?'':'warn')}
      ${cal?alphaCalibration(s)+dlCard('Recursos',alphaUsage(s)):`
      <div class="between wrap dl-tabs">${choices(tabs,fp.tab,'fpTab','Informe de ASD-04','tabs')}</div>
      <div class="between wrap" id="fpCuts">
        ${choices({0:'Corte 1',1:'Corte 2',2:'Corte 3'},String(fp.fold),'fpFold','Período exterior')}
        <span id="fpDates" class="small"></span>
      </div><div class="stack" id="fpPanel"></div>`}
      <div class="between wrap">${alphaFolder()}${documentLink('alpha-discovery-v2-user-guide.md','Cómo leer el informe')}</div>
      </section>`);
    if(!cal) await fpPanel();
  }catch(e){
    if(serial===dl.serial) dlShow('alphaHistory',empty('No se pudo verificar el informe',esc(e.message),alphaHistoryButton(),'info'));
  }
}
actions.alphaExports=()=>{
  const s=alpha.run;
  dialog('Exportar a este equipo',`<div class="stack">
    <p>El informe incluye receta, manifiesto, métricas de los ensayos y motivos de descarte. Revisalo antes de compartirlo.</p>
    ${btn('Exportar ZIP de informe para compartir','alphaExport','download','primary','data-value="report"')}
    <p>El archivo completo conserva más detalle local. La reconstrucción de descartes depende del código y de las entradas originales verificadas.</p>
    ${btn('Exportar archivo completo auditable','alphaExport','download','','data-value="full"')}
    <small>La cuota de ${alphaSize(s.budget.output)} incluye las exportaciones. La aplicación comprueba el espacio antes de escribir y no envía ningún archivo.</small>
    </div>`,'dl-help',alphaFolder()+btn('Volver','close','','ghost'));
};
actions.alphaExport=(b,v)=>pending(b,async()=>{
  const serial=dl.serial;
  const r=await alphaApi('export',{id:alpha.run.id,full:v==='full'});
  if(serial!==dl.serial) return;
  dialog('Exportación guardada',`<div class="stack">
    <p>ZIP local de ${bytes(r.bytes)}. Extraé el archivo y abrí informe.html o informe.md sin conexión.</p>
    <code class="path" id="alphaSaved">${esc(r.path)}</code>
    ${note('Conservá en privado los diarios, los originales y cualquier archivo con rutas personales.','shield')}
    </div>`,'dl-help',alphaFolder()+btn('Cerrar','close','','primary'));
});
actions.alphaRepeat=()=>{
  const s=alpha.run,b=s.budget;
  dialog('Reproducir la campaña',`<div class="stack">
    <p>Se usará la misma receta, semilla y entradas de #${dlName(s)} en otro diario con presupuesto propio. Repetir no agrega evidencia independiente.</p>
    ${fpFacts([['Perfil',alphaPresets[b.preset]],['Ensayos',num(s.total,0)],['CPU máxima',nightClock(b.cpu)],['Espacio con ZIP',alphaSize(b.output)]])}
    <p>Al confirmar aceptás esta cuota de espacio adicional. ${b.preset==='intensive'?'La réplica intensiva puede durar 24 horas.':''}</p></div>`,'',
    btn('Volver','close','','ghost')+btn(b.preset==='intensive'?'Confirmar réplica de 24 h':'Iniciar réplica','alphaReplicate','play','primary'));
};
actions.alphaReplicate=b=>alphaControl(b,'repeat',{id:alpha.run.id,accepted:true,confirmed:alpha.run.budget.preset==='intensive'});

function alphaBars(data,format=signed){
  const max=Math.max(.00001,...data.map(([,v])=>Math.abs(v)));
  return `<div class="alpha-bars">${data.map(([label,v])=>`<div>
    <span>${esc(label)}</span><div aria-hidden="true"><i class="${signClass(v)}" style="width:${Math.abs(v)*50/max}%"></i></div>
    <b>${format(v)}</b></div>`).join('')}</div>`;
}
function alphaSummary(s,w){
  const {failed,mean,candidate}=s.decision, m=w.metrics, p=w.prediction, f=s.stats.totals;
  const titles={cash:'Efectivo en los tres cortes',candidate:'Candidatura exploratoria',insufficient:'Ganancia insuficiente',loss:'Rechazo económico',flat:'Resultado sin margen'};
  const reasons=[0,1,2,null].map(i=>[i==null?'Conjunto':'Corte '+(i+1),failed.filter(r=>r[0]===i).map(r=>s.why[r[2]]).join(' · ')||'Cumple']);
  const status=candidate?'Proponé un protocolo independiente sobre datos nuevos antes de evaluar la ventaja.':'Revisá qué condiciones fallaron y conservá los descartes. La búsqueda queda cerrada.';
  const choicesRows=s.outer.map((a,i)=>[i+1,s.selected[i]?'Regla '+s.selected[i]:'Efectivo',num(10000*(1+a.net)),signed(a.net*10000),
    signed(a.adverse*10000),pc(a.drawdown),a.count,pc(a.exposure),signed(a.gross*10000),num(a.fees),num(a.spread),num(a.slippage),
    signed(a.funding),signed(a.reference*10000),signed(a.passive*10000),'0,00']);
  const band=v=>!v?'Sin datos':v.map(x=>signed(x*10000,2)).join(' a ')+(v[0]<=0&&v[1]>=0?' · incluye cero':'');
  const primary=s.rows.find(r=>r.key===fpWindowKey()).metrics;
  return `<section class="panel dl-card" id="fpVerdict">
    <div class="between wrap"><h2>${Number(candidate)} ${candidate?'candidatura exploratoria':'candidatos · '+titles[s.decision.outcome]}</h2>
      ${s.config.source==='asd04'?tag('Simulación histórica'):synthetic()}</div>
    <p>${esc(s.explanation)} ${s.favorable} de 3 cortes favorables por separado. ${num(f.eligible,0)} de ${num(f.inside,0)} ensayos interiores elegibles.</p>
    <div class="fp-band">${metric('Neto medio',pc(mean.net),'por cuenta · base',signClass(mean.net))}
      ${metric('Adverso medio',pc(mean.adverse),'con mayores costos',signClass(mean.adverse))}
      ${metric('Referencia',pc(mean.reference),'direccional')}
      ${metric('Efectivo','0,00 %','sin operaciones')}</div>
    <small>Cada cuenta virtual reinicia con 10.000 USDT. Las elecciones pueden cambiar entre cortes. El promedio incluye el efectivo.</small>
  </section>
  <div class="dl-layout">
    ${dlCard('Corte '+(fp.fold+1)+' · '+fpName(w.rule),`<div class="row wrap fp-key">
        <span>Cuenta <b id="fpValue"></b></span><span>Referencia <b id="fpRef"></b></span><small id="fpWhen"></small></div>
        ${fpChart('fpEquity','Capital o caída de cuenta y referencia')}
        <small>Cierres horarios UTC. La línea discontinua muestra la referencia direccional. El control de riesgo incluye el recorrido entre cierres.</small>`,
        choices({capital:'Capital',drop:'Caída'},fp.axis,'fpAxis','Medida de la curva'))}
    ${dlCard('Del bruto al neto',alphaBars([['Bruto',m.gross*10000],['Comisiones',-m.fees],['Spread',-m.spread],
      ['Deslizamiento',-m.slippage],['Financiación',m.funding],['Neto base',m.net*10000],['Neto adverso',m.adverse*10000],
      ['Referencia',m.reference*10000],['Pasiva',m.passive*10000]])+`<small>El escenario adverso sigue su propia trayectoria. Los costos ya están incluidos en el neto.</small>`,tag('USDT'))}
  </div>
  ${dlCard('Capital virtual por corte',fpTable('Resultados exteriores en USDT',
    ['Corte','Elección','Final','Neto','Adverso','Caída','Cierres','Exposición','Bruto','Comisión','Spread','Deslizamiento','Financiación','Referencia','Pasiva','Efectivo'],choicesRows),tag('USDT'))}
  ${dlCard('Por qué se conserva o se descarta',fpFacts(reasons)+`
    <p>${status}</p>
    ${note((s.config.source==='asd04'?'Se reutilizan cinco contratos supervivientes y fechas estudiadas. ':'Los precios de este ejercicio son ficticios. ')+
      'Calibración reducida e inconclusa. La confirmación independiente y la operación real siguen bloqueadas.','shield')}`)}
  ${fpEconomics(w)}${nightComparison(w)}
  <div class="fp-pair">
    ${dlCard('Concentración de ganancias',primary.concentration==null?'<p>Sin ganancias positivas para calcular una fracción.</p>':
      alphaBars([['Tres mejores cierres',primary.concentration],['Mejor día',primary.day_share]],v=>pc(v))+
      '<small>Sobre la suma de operaciones netas positivas. Ambos límites son del 60 %.</small>')}
    ${dlCard('Predicción frente a controles',p?fpFacts([['Error cuadrático medio · pb²',num(p.mse)],['Último cambio · pb²',num(p.recent)],['Pronóstico cero · pb²',num(p.zero)],
      ['Acierto sobre señales con dirección',pc(p.direction)],['Predicciones en cero',num(p.flat,0)+' / '+num(p.observations,0)]])+
      '<small>Se usa la etiqueta de salida temporal. La precisión de dirección excluye ceros. El pronóstico no es una probabilidad.</small>':'<p>En efectivo no se ajustó una señal exterior.</p>')}
  </div>
  ${dlCard('Incertidumbre por bloques',fpTable('Intervalos condicionales del 90 % en pb por día',
    ['Días','Neto','Exceso direccional','Frente a pasiva','Frente a regla sin contexto','Frente al control de familia'],
    Object.entries(w.blocks).map(([d,a])=>[d+(d==='5'?' · principal':''),...[a.net,a.excess,a.passive,a.ablation,a.mechanism].map(band)]))+
    '<small>Puntos básicos diarios sobre 10.000 USDT. Cada bloque mantiene juntos los cinco activos. Si el intervalo incluye cero, la comparación también admite ausencia de ventaja. Los intervalos condicionan en la elección ya hecha.</small>')}
  <div class="fp-pair">
    ${dlCard('Regímenes observados',p?nightBars(Object.entries(w.regimes).map(([k,v])=>[alphaRegimes[k],v]),p.observations)+
      '<small>Conteos por contrato y decisión. Las dimensiones se solapan. El volumen histórico no mide profundidad ejecutable.</small>':'<p>Sin regla elegida en este corte.</p>')}
    ${dlCard('Presupuesto consumido',alphaUsage(s),tag('Total local','local'))}
  </div>`;
}
function alphaMargins(f){
  return fpTable('Márgenes de fondeo hipotético en USDT',['Distancia al piso','En la evaluación','Mínimo probado','Mínimo posible'],
    [['Diario',signed(f.daily_margin),signed(f.minimum_daily_margin),signed(f.possible_daily_margin)],
     ['Estático',signed(f.total_margin),signed(f.minimum_total_margin),signed(f.possible_total_margin)]])+
    '<small>Los mínimos se calculan hasta el instante evaluado. La caída desde un máximo mide un riesgo distinto de la distancia al piso estático. El mínimo posible combina extremos que podrían no coincidir.</small>';
}
