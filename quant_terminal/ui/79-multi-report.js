/* Solo datos de diarios cerrados. La selección ya está sellada al llegar aquí. */
const msView={};
const msFamilies={ema:'EMA8 / EMA21',rsi:'RSI',vwap:'Precio medio',donchian:'Donchian',pullback:'Retroceso',
  sweep:'Barrido',breakout:'Ruptura',fvg:'FVG',block:'Order block',reversion:'Reversión',expansion:'Expansión',flow:'Flujo y marca'};
const msFlowNames={setup:'Patrón',trigger:'Disparador',side:'Activo y sentido',context:'Contexto',confirm:'Confirmaciones',
  model:'Predicción alineada',costs:'Umbral de costos',secondary:'Segunda rama',opposed:'Conflictos',selected:'Enviadas al simulador'};
const msCount=n=>num(n,0);
const msAmount=n=>n==null?'—':num(Number(n));
const msRatio=n=>n==null?'—':num(n,3)+'×';
function msName(r){
  if(!r) return 'Efectivo';
  const scope=r.asset==='all'?'5 activos':esc(r.asset);
  const extra=r.meta==='pair'?(r.asset==='all'?' + cruce EMA':' + cruce EMA en 5 activos'):'';
  return msFamilies[r.family]+' · '+scope+extra+' · '+r.step+' min';
}
const msFolder=()=>btn('Abrir carpeta','msFolder','folder','ghost');
const msFacts=(counts,names={})=>fpFacts(Object.entries(counts||{}).map(([k,v])=>[esc(names[k]||k),msCount(v)]));
const msFold=()=>msView.report.folds[msView.fold];

actions.multiReport=(_,id)=>multiReport(id);
async function multiReport(id,keep=false){
  dlShow('multiReport',loading('Verificando el informe local…'));
  const serial=dl.serial;
  try{
    const s=await multiApi('report',{id});
    if(serial!==dl.serial) return;
    if(!keep||msView.report?.id!==id) Object.assign(msView,{fold:0,tab:s.decision?'summary':'evidence',index:0,offset:0,eligible:false,axis:'capital'});
    msView.report=s;
    msRender();
  }catch(e){
    if(serial===dl.serial||$('#multiReport')&&msView.report?.id===id)
      dlShow('multiReport',empty('No se pudo abrir el informe',esc(e.message),btn('Historial','multiHistory','clock'),'info'));
  }
}

function msRender(){
  const {report:s,tab,fold}=msView;
  const tabs={summary:'Resultado',rule:'Estrategia',trade:'Operaciones',trials:'Configuraciones',evidence:'Calibración y auditoría'};
  const title=s.decision?'Informe de investigación':'Calibración de especialistas';
  const origin=s.config.source==='asd05'?'Desarrollo histórico reutilizado · 2021–22':'Datos ficticios';
  const cut=s.decision&&tab!=='evidence';
  dlShow('multiReport',`<section class="stack" id="multiReport">
    ${heading(title,'ASD-05 · '+origin+' · #'+dlName(s),
      btn('Historial','multiHistory','clock')+(s.decision?calAuditButton(s.id):'')+btn('Nuevo plan','multiSetup','plus')+
      btn('Exportar informe ZIP','msExport','download','primary','id="msExport" data-value="report"'))}
    ${s.match==null?'':note(s.match?'Las huellas coinciden con el original.':'La réplica difiere del original. Conservá ambos diarios.','info',s.match?'':'warn')}
    ${s.decision?`<div class="between wrap dl-tabs">${choices(tabs,tab,'msTab','Secciones del informe','tabs')}</div>`:''}
    ${cut?`<div class="between wrap">${choices({0:'Corte 1',1:'Corte 2',2:'Corte 3'},String(fold),'msFold','Período exterior')}
      <span>${msDates(msFold())} · ${msName(msFold().rule)}</span></div>`:''}
    <div class="stack" id="msPanel"></div>
    <div class="between wrap">${documentLink('multi-strategy-user-guide.md','Cómo leer los resultados')}
      <div class="row wrap">${msFolder()}${btn('Exportación completa','msFull','download','ghost')}</div></div>
    </section>`,false);
  const panel=$('#msPanel');
  if(tab==='summary') msSummary(panel,s,msFold());
  if(tab==='rule') panel.innerHTML=msRule(msFold());
  if(tab==='trade') msTrades(panel);
  if(tab==='trials') msTrials(panel);
  if(tab==='evidence') panel.innerHTML=msEvidence(s);
}
function msDates(f){
  return day(f.curve[0][0]*1000)+' – '+day((f.curve.at(-1)[0]-1)*1000)+' UTC';
}
actions.msTab=(_,v)=>{msView.tab=v;dlRestore(msRender);};
actions.msFold=(_,v)=>{Object.assign(msView,{fold:Number(v),index:0,offset:0});dlRestore(msRender);};
actions.msFolder=()=>multiApi('folder',{id:msView.report.id});
actions.msFull=()=>dialog('Detalle privado',`<p>El archivo completo usa más espacio y contiene información del diario local. Guardalo en privado. La aplicación comprobará la cuota disponible.</p>`,'',
  btn('Volver','close','','ghost')+btn('Guardar ZIP completo','msExport','download','primary','data-value="full"'));
actions.msExport=(b,v)=>pending(b,async()=>{
  const serial=dl.serial;
  const out=await multiApi('export',{id:msView.report.id,full:v==='full'});
  if(serial!==dl.serial) return;
  dialog('Exportación guardada',`<div class="stack"><p>ZIP local · ${bytes(out.bytes)}. Revisá su contenido antes de compartirlo.</p>
    <code id="msSaved" class="path">${esc(out.path)}</code>
    ${note('La reproducción necesita los originales verificados y la versión registrada. Los datos de mercado quedan en este equipo.','shield')}</div>`,
    'dl-help',msFolder()+btn('Cerrar','close','','primary'));
});

function msSummary(panel,s,f){
  const d=s.decision,m=f.window.base;
  const result=d.candidate?'1 candidatura exploratoria':d.cash===3?'0 candidaturas · Tres decisiones en efectivo':'0 candidaturas';
  const next=d.candidate?'Solo cabe proponer una evaluación independiente con datos nuevos y autorización específica.':
    'Conservá los descartes. Los resultados de estos cortes no autorizan otra selección.';
  const tables=s.folds.map((a,i)=>{
    const w=a.window.base;
    return [i+1,msName(a.rule),msCount(w.count),msAmount(w.capital_end_usdt),signed(a.net*10000),signed(a.stress*10000),pc(w.drawdown),
      esc(d.failed[i].join(' · '))||'Cumple'];
  });
  const bars=[['Bruto',+m.gross_usdt],['Comisiones',-m.fees_usdt],['Spread',-m.spread_usdt],['Deslizamiento',-m.slippage_usdt],
    ['Financiación',+m.funding_usdt],['Liquidación',-m.liquidation_fee_usdt],['Neto base',+m.net_usdt],['Neto adverso',f.stress*10000]];
  panel.innerHTML=dlCard(result,`<div class="fp-band">
    ${metric('Neto medio',pc(d.mean),'sobre 10.000 USDT',signClass(d.mean))}
    ${metric('Adverso medio',pc(d.adverse),'con estrés',signClass(d.adverse))}
    ${metric('Cortes en efectivo',d.cash+' / 3','retorno nulo')}
    ${metric('Elegibles',msCount(s.stats.eligible),'de '+msCount(s.stats.done)+' ensayos interiores')}
    </div><small>Cada exterior reinicia su cuenta. Las elecciones pueden cambiar y los retornos se promedian sin encadenarlos.</small>`,
    s.config.source==='asd05'?tag('Exploratorio'):synthetic())+`
    <div class="dl-layout">
      ${dlCard('Cuenta del corte '+(f.fold+1),`<div class="between"><b id="msValue"></b><small id="msTime"></small></div>
        ${fpChart('msEquity','Patrimonio o caída al cierre de cada día')}
        <small>Cierres diarios UTC. El máximo de caída también considera el recorrido entre cierres.</small>`,
        choices({capital:'Capital',drop:'Caída'},msView.axis,'msAxis','Medida de cuenta'))}
      ${dlCard('Del bruto al neto',alphaBars(bars)+'<small>La suma incluye una sola vez cada costo. El adverso sigue su propio recorrido.</small>',tag('USDT'))}
    </div>
    ${dlCard('Tres cuentas independientes',fpTable('Resultados exteriores en USDT',
       ['Corte','Elección','Cierres','Capital final','Neto','Adverso','Caída máxima','Evaluación'],tables),tag('USDT'))}
    ${dlCard('Qué permite concluir',`<p>${next} ${d.adverse<=0?'La media adversa no superó al efectivo.':''}</p>
      ${note((s.config.source==='asd05'?'Cinco supervivientes y años estudiados. ':'Este ejercicio usa precios ficticios. ')+
        'Las velas y las reglas hipotéticas de margen no acreditan ejecuciones ni liquidaciones exactas. Calibración reducida. Confirmación y trading real bloqueados.','shield')}`)}
    ${msDiagnostics(f)}`;
  msDrawCurve();
}
function msDrawCurve(){
  const drop=msView.axis==='drop',fmt=v=>drop?pc(v):num(v,2);
  dl.charts.push(trend($('#msEquity'),msFold().curve,{get:r=>drop?-r[2]:r[1],axis:r=>day(r[0]*1000,false),format:fmt,
    baseline:drop?0:10000,onFocus:r=>{
      $('#msValue').textContent=fmt(drop?-r[2]:r[1])+(drop?'':' USDT');
      $('#msTime').textContent=when(r[0]*1000);
    }}));
}
actions.msAxis=(b,v)=>{
  msView.axis=v;
  $$('[data-do=msAxis]').forEach(el=>el.setAttribute('aria-pressed',el===b));
  dlClear();
  msDrawCurve();
};

function msDiagnostics(f){
  const w=f.window,u=f.funded,m=w.base;
  const states={pending:'Pendiente',indeterminate:'Indeterminado',breach:'Incumplimiento',met:'Cumplido en simulación'};
  const band=a=>a.map(v=>signed(v,3)).join(' a ');
  const scenarios=[['Base',m],['Adverso',w.adverse],['Sin fricción',w.free],['Demora',w.delay],['Control EMA',f.ema.base],['EMA adversa',f.ema.adverse]];
  return dlCard('Controles y sensibilidad',fpTable('Riesgo y escenarios de liquidación',
    ['Escenario','Neto','Cierres','Caída','Exposición bruta máx.','Liquidaciones','Inciertas','Saltos','Insolvencia'],
    scenarios.map(([k,v])=>[k,pc(v.net),msCount(v.count),pc(v.drawdown),msRatio(v.max_exposure),v.liquidations,v.indeterminate,v.gaps,v.insolvent?'Sí':'No']))+
    '<small>Efectivo rinde cero. Sin fricción y demora de una barra son diagnósticos posteriores. OHLC subhorario solo aproxima la ejecución.</small>')+`
    <div class="fp-pair">
      ${dlCard('Margen y riesgo base',fpFacts([['Exposición neta máxima',msRatio(m.max_net_exposure)],['Margen inicial máximo',msAmount(m.max_margin)],
        ['Mantenimiento máximo',msAmount(m.max_maintenance)],['Mínimo disponible',msAmount(m.min_available)],['Holgura mínima',msAmount(m.min_buffer)],
        ['Riesgo conjunto máximo',msAmount(m.max_risk_usdt)],['Minutos cerca del límite',msCount(m.near_minutes)],['Barras ambiguas',msCount(m.ambiguities)],
        ['Déficit aislado',msAmount(m.deficit_usdt)],['Pagos con marca aproximada',m.proxy_count+' / '+m.payments]]),tag('USDT'))}
      ${dlCard('Fondeo hipotético',fpFacts([['Estado',states[u.state]],['Evaluación',when(u.at*1000)],['Días operados',u.days],['Equidad',msAmount(u.equity)],
        ['Primera infracción',esc(u.breach)||'Sin infracción observada'],['Ambigüedad',u.ambiguous==null?'—':when(u.ambiguous*1000)]])+
        '<p>Objetivo 10.800 USDT, pérdida diaria máxima 400, piso 9.200 y al menos cinco días operados. Perfil ilustrativo ajeno a la selección. No estima probabilidades de fondeo.</p>')}
    </div>
    ${f.events.length?dlCard('Eventos de riesgo y liquidación',fpTable('Eventos del corte',
       ['Instante UTC','Contrato','Motivo','Marca','Holgura · USDT','Incierta'],f.events.map(e=>[when(e.at*1000),esc(e.asset)||'Cartera',
        esc(e.reason),e.mark==null?'—':price(+e.mark),msAmount(e.buffer),e.indeterminate==null?'—':e.indeterminate?'Sí':'No']))):''}
    ${dlCard('Incertidumbre por bloques',fpTable('Intervalos diarios de 90 %',
      ['Días por bloque','Neto diario · pb','Diferencia frente a EMA · pb'],
      Object.entries(f.intervals).map(([d,a])=>[d+(d==='5'?' · principal':''),band(a.net),band(a.excess)]))+
      '<small>Percentiles 5 y 95 de 399 remuestreos conjuntos. En esta cuenta un punto básico inicial equivale a un USDT. No corrigen por búsqueda múltiple.</small>')}`;
}

function msRule(f){
  const best=dlCard('Mejores puntajes interiores',fpTable('Primeras reglas por puntaje',
    ['Regla','Familia y alcance','Base','Adverso','Puntaje','Decisión'],
    f.best.map(a=>[esc(a.key),msName(a.rule),pc(a.net),pc(a.stress),fpBp(a.score),
      f.selected===a.key?'Elegida':a.eligible?'Elegible sin exterior':esc(a.reasons.join(' · '))])),
    btn('Ver configuraciones','msTab','right','text','data-value="trials"'));
  if(!f.rule) return note('Se eligió efectivo. Ninguna regla cumplió los criterios interiores. Las estrategias descartadas quedan sin evaluar en el exterior.','info')+best;
  const r=f.rule,m=f.window.base;
  const controls={generalist:'Cinco activos',both:'Ambos sentidos',context:'Sin contexto',trigger:'Sin disparador adicional',model:'Sin aprendizaje',meta:'Sin combinación',margin:'Aislado 1×',simple:'EMA simple'};
  const rows=Object.entries(f.controls).map(([name,v])=>[esc(controls[name]||name.replace('without_','Sin ')),pc(v.net),pc(v.stress),v.pruned?'Podado':'Completo']);
  const segments={asset:'Activo',side:'Dirección',regime:'Régimen',family:'Familia',step:'Minutos',profile:'Perfil',specialist:'Especialista'};
  return dlCard('Regla '+esc(f.selected),`<p>${esc(f.description)}</p>
    ${fpFacts([['Perfil',esc(r.profile)],['Exposición efectiva máxima',msRatio(m.max_exposure)],['Complejidad',r.complexity],
       ['Tres mejores / ganancias',pc(m.concentration)],['Señal especializada exploratoria',f.specialist?'Sí':'Sin evidencia suficiente']])}
    <small>Los pivotes requieren dos barras posteriores cerradas. Los patrones solo describen precios. No se presupone información sobre órdenes institucionales.</small>
    <details><summary>Configuración canónica</summary><pre>${esc(JSON.stringify(r,null,2))}</pre></details>`,btn('Ver operaciones','msTab','right','primary','data-value="trade"'))+
    `<div class="fp-pair">
    ${dlCard('Oportunidades exteriores',msFacts(f.window.info.funnel,msFlowNames)+
       '<small>Conteos por activo y vela. Una señal puede persistir varias barras. El selector resuelve conflictos antes de considerar riesgo y posiciones ocupadas.</small>')}
    ${dlCard('Filtros de ejecución',fpFacts([['Cierres base',m.count],['Long',m.long],['Short',m.short],['Días con actividad',m.days]])+
      msFacts(f.window.base_veto)+'<small>Los vetos pertenecen al escenario base. Los costos también se aplican al cerrar.</small>')}
    </div>${best}
    ${dlCard('Comparaciones interiores',fpTable('Controles interiores',['Cambio único o referencia','Neto medio','Adverso medio','Estado'],rows)+
       '<small>Solo el ganador llegó al exterior junto con la referencia EMA. Las ablaciones permiten analizar el aporte incremental sin cambiar la elección.</small>')}
    ${dlCard('Cierres de la elección exterior',fpTable('Desglose en USDT',['Dimensión','Grupo','Cierres','Participación','Neto · USDT'],
      Object.entries(f.breakdown).flatMap(([key,items])=>Object.entries(items).map(([k,a])=>[esc(segments[key]||key),esc(k),a.count,pc(a.count/m.count),msAmount(a.net)])))+
      '<small>Las dimensiones se solapan. Un desglose de operaciones no evalúa una estrategia independiente.</small>')}`;
}

async function msTrials(panel){
  const {report:s,fold,offset,eligible}=msView;
  panel.innerHTML=dlCard('Configuraciones interiores',`<div id="msTrials">${loading('Leyendo los ensayos…')}</div>
    <small>Orden por puntaje. Una poda conserva solo las ventanas observadas y no compite por selección. Cada retorno se calcula sobre el capital inicial virtual.</small>`,
    choices({all:'Todas',eligible:'Elegibles'},eligible?'eligible':'all','msFilter','Estado'));
  const root=$('#msTrials');
  try{
    const {items,total}=await multiApi('trials',{id:s.id,fold,offset,eligible});
    if(!root.isConnected) return;
    msView.items=items;
    const rows=items.map((item,i)=>{
      const chosen=item.key===msFold().selected;
      return [btn(esc(item.key),'msInspect','right','text',`data-value="${i}"`),msName(item.rule),alphaSides[item.rule.side],esc(item.rule.profile),
        pc(item.net),pc(item.stress),fpBp(item.score),chosen?'Elegida':item.eligible?'Elegible':item.score==null?'Poda':'Rechazada',
        chosen?pc(msFold().net):'Sin evaluar'];
    });
    root.innerHTML=total?fpTable('Ensayos por puntaje',['Regla','Familia','Dirección','Margen','Base','Adverso','Puntaje','Estado','Exterior'],rows)+`
      <div class="between night-pager">
      ${btn('Anteriores','msPage','left','ghost',`data-value="${offset-20}" ${offset?'':'disabled'}`)}
      <span>${offset+1}–${offset+items.length} de ${msCount(total)}</span>
      ${btn('Siguientes','msPage','right','ghost',`data-value="${offset+20}" ${offset+20>=total?'disabled':''}`)}
      </div>`:empty('Sin configuraciones para este filtro','Probá con todos los ensayos del corte.','','info');
  }catch(e){if(root.isConnected) root.innerHTML=note(esc(e.message),'info','warn');}
}
actions.msPage=async(_,v)=>{msView.offset=Number(v);await msTrials($('#msPanel'));$('#msTrials .scroll-table')?.focus();};
actions.msFilter=(_,v)=>{msView.eligible=v==='eligible';msView.offset=0;dlRestore(msRender);};
actions.msInspect=(_,v)=>{
  const a=msView.items[Number(v)], selected=a.key===msFold().selected;
  const summary=Array.isArray(a.periods)?fpTable('Ventanas interiores',['Ventana','Base','Adverso','Cierres','Caída máxima'],
      a.periods.map((w,i)=>[i+1,pc(w.base.net),pc(w.adverse.net),w.base.count,pc(w.base.drawdown)])):'';
  dialog('Regla '+esc(a.key),`<div class="stack"><p>${esc(a.description)}</p>${summary}
    ${fpFacts([['Base media',pc(a.net)],['Adverso medio',pc(a.stress)],['Puntaje',fpBp(a.score)],['Exterior',selected?pc(msFold().net):'Sin evaluar']])}
    ${note(esc(a.reasons.join(' · '))||(selected?'Selección congelada.':'Otra regla elegible quedó por delante.'))}
    </div>`,'dl-compare',btn('Cerrar','close','','primary'));
};

function msSignal(f,t,bars){
  const r=f.rule, current=bars.find(a=>a.at+r.step*60===t.signal);
  if(r.meta!=='pair') return 'Se activó la regla individual.';
  const long=Number(t.qty)>0;
  if(r.asset!=='all'&&r.asset+'USDT'!==t.asset) return 'Este contrato ingresó por la rama generalista de cruce EMA8/21.';
  if(current?.cross!==(long?1:-1)||t.regime!==(long?'alcista':'bajista'))
    return 'Se activó la regla principal sin un cruce adicional alineado.';
  return 'Hubo un cruce EMA8/21 alineado con el contexto. El selector conservó una sola exposición. El diario registra el pronóstico conjunto.';
}

async function msTrades(panel){
  const f=msFold(),{report:s,fold,index}=msView;
  if(!f.window.base.count){
    panel.innerHTML=empty('Sin operaciones en este corte','La política no registró cierres en el escenario base. Elegí otro corte o revisá las reglas interiores.',
      btn('Ver configuraciones','msTab','right','primary','data-value="trials"'),'info');
    return;
  }
  dlClear();
  panel.innerHTML=`<section class="stack" id="msTrades">${loading('Recuperando las velas y la decisión…')}</section>`;
  const root=$('#msTrades');
  try{
    const {trade:t,bars,context:x,expected,total}=await multiApi('trade',{id:s.id,fold,index});
    if(!root.isConnected) return;
    const side=+t.qty>0?'Long':'Short';
    const title=esc(t.asset)+' · '+side+' · '+signed(+t.net)+' USDT';
    const pager=`<div class="row wrap">
      ${ibtn('Operación anterior','msTrade','left',`data-value="${index-1}" ${index?'':'disabled'}`)}
      <label class="row">Operación <input id="msIndex" type="number" min="1" max="${total}" value="${index+1}"> de ${msCount(total)}</label>
      ${ibtn('Operación siguiente','msTrade','right',`data-value="${index+1}" ${index+1<total?'':'disabled'}`)}
      </div>`;
    const zone=f.rule.family;
    const initial=['fvg','block','breakout'].includes(zone)?zone:'fvg';
    root.innerHTML=dlCard(title,`<div class="between wrap">
      <span>${f.rule.step} min · ${when(t.entry*1000)} · ${esc(t.reason)}</span>
      <div class="row wrap">
      ${fpField('Indicadores','MsLine',{ema:'EMA8 y EMA21',fast:'EMA8 y VWAP20',slow:'EMA21 y VWAP diario',bands:'Bollinger 20',mark:'SMA20 y marca'},'ema')}
      ${fpField('Zona','MsZone',{fvg:'FVG',block:'Order block',breakout:'BOS',none:'Ocultar'},initial)}
      </div></div>
      <div class="row wrap ms-key"><span>▲/▼ Entrada</span><span>◆ Salida</span>
        <span id="msFirst"></span><span id="msSecond"></span>
        ${t.stop?'<span>Stop</span><span>Objetivo</span>':''}<span>Zona confirmada</span></div>
      ${fpChart('msChart','Precios y ejecución de la operación')}
      <div id="msBar" class="ms-bar"></div><small>Rueda para ampliar. Clic o flechas para recorrer velas. Los horarios del detalle indican el cierre UTC. Las zonas nacen al confirmarse y expiran tras seis barras o al primer contacto.</small>`,pager)+`
      <div class="fp-pair">
        ${dlCard('Por qué se abrió',fpFacts([['Señal disponible',when(t.signal*1000)],['Estimación neta con signo',fpBp(expected)],
          ['Régimen al decidir',esc(t.regime)],['EMA8 / EMA21 de contexto',price(x.ema8)+' / '+price(x.ema21)],['ATR14 de contexto',price(x.atr)]])+
          `<p>${msSignal(f,t,bars)}</p><p>${esc(f.description)}</p><small>El recorrido estimado no implica una probabilidad de acierto. Cada precio de ejecución es simulado.</small>`)}
        ${dlCard('Ejecución y garantía',fpFacts([['Cantidad firmada',num(+t.qty,8)],['Entrada',price(+t.entry_fill)],['Salida',price(+t.exit_fill)],
          ['Cierre',when(t.exit*1000)],['Stop',t.stop?price(+t.stop):'—'],['Objetivo',t.target?price(+t.target):'—'],['Margen inicial',msAmount(t.initial_margin)],
          ['Riesgo presupuestado',msAmount(t.risk_usdt)],['Holgura mínima',msAmount(t.min_buffer)],['Marca adversa',price(+t.adverse_mark)],
          ['Déficit',msAmount(t.deficit)],['Liquidación incierta',t.indeterminate?'Sí':'No'],['Salto',t.gap?'Sí':'No'],['Doble toque',t.ambiguous?'Sí':'No']]),tag('USDT'))}
      </div>
      ${dlCard('Conciliación de la operación',fpTable('Flujos de una operación',['Bruto','Comisión','Spread','Deslizamiento','Financiación','Liquidación','Neto'],
        [[+t.gross,-t.fees,-t.spread,-t.slippage,+t.funding,-t.liquidation_fee,+t.net].map(v=>signed(v,5))]),tag('USDT'))}`;
    $('#msIndex').onchange=e=>{
      const n=e.target.valueAsNumber;
      if(Number.isInteger(n)&&n>=1&&n<=total) actions.msTrade(null,n-1);
      else e.target.value=index+1;
    };
    const redraw=()=>{
      dlClear();
      const step=f.rule.step*60000;
      const kinds={ema:['ema8','ema21'],fast:['ema8','vwap'],slow:['ema21','session'],bands:['upper','lower'],mark:['sma20','mark_close']};
      const [a,b]=kinds[$('#fpMsLine').value], z=$('#fpMsZone').value;
      const labels={ema8:'EMA8',ema21:'EMA21',sma20:'SMA20',vwap:'VWAP20',session:'VWAP diario',upper:'Banda superior',lower:'Banda inferior',mark_close:'Marca'};
      $('#msFirst').textContent=labels[a];
      $('#msSecond').textContent=labels[b];
      const candles=bars.map(row=>({...row,t:row.at*1000,o:row.open,h:row.high,l:row.low,c:row.close,v:row.volume,ema:row[a],vwap:row[b]}));
      const levels=[];
      for(const [key,color] of [['stop','sell'],['target','buy']]){
        if(t[key]!=null) levels.push({start:t.entry*1000,end:t.exit*1000,price:+t[key],color});
      }
      if(z!=='none') for(const [i,row] of candles.entries()) for(const key of [z+'_lo',z+'_hi']){
        if(isNum(row[key])&&isNum(candles[i+1]?.[key]))
          levels.push({start:row.t+step,end:row.t+2*step,price:row[key],color:'violet'});
      }
      const markers=[{time:t.entry*1000,action:+t.qty>0?'ENTER_LONG':'ENTER_SHORT',price:+t.entry_fill},
        {time:t.exit*1000+1,action:'EXIT',price:+t.exit_fill}];
      const index=Math.max(0,candles.findIndex(r=>r.t+step===t.signal*1000));
      const chart=candleChart($('#msChart'),{data:{bars:candles,index,step_ms:step},count:candles.length,
        layers:['ema','vwap','v'],markers,levels,inspect:r=>{
          const events=['bos','choch','sweep','fvg','block','breakout_retest','fvg_retest','block_retest'].filter(k=>r[k]).map(k=>k.toUpperCase()+(r[k]>0?' ↑':' ↓'));
          if(r.t+step===t.signal*1000) events.unshift('Señal');
          const values=[['A',price(r.o)],['M',price(r.h)],['m',price(r.l)],['C',price(r.c)],[labels[a],price(r.ema)],[labels[b],price(r.vwap)],
            ['ATR14',price(r.atr)],['RSI14',num(r.rsi)],['MACD',num(r.macd,4)],['Histograma',num(r.histogram,4)],
            ['Vol. relativo',num(r.relative)],['Basis',pc(r.basis,4)],['Flujo',pc(r.flow)]];
          $('#msBar').textContent=[when(r.t+step),...values.map(([k,v])=>k+' '+v),...events].join(' · ');
        }});
      dl.charts.push(chart);
    };
    $('#fpMsLine').onchange=$('#fpMsZone').onchange=redraw;
    redraw();
  }catch(e){if(root.isConnected) root.innerHTML=note(esc(e.message),'info','warn');}
}
actions.msTrade=(_,v)=>{msView.index=Number(v);return msTrades($('#msPanel'));};

function msEvidence(s){
  const session=Object.keys(s.calibration).length>0;
  const evidence=session?s.calibration:s.publication_qa;
  const stats=s.stats,entries=Object.entries(evidence);
  const local=evidence.partial;
  const scenarios={...alphaScenarios,partial:'Señal localizada',both:'Ambos sentidos',rare:'Régimen escaso',interaction:'Interacción',
    redundant:'Redundancia',decay:'Degradación',small:'Efecto pequeño',stress:'Fricción alta',gap:'Salto'};
  const nulls=['iid','common','tails','dependence','friction'];
  const rows=entries.map(([k,a])=>[esc(scenarios[k]||k),nulls.includes(k)?'Nula':'Alternativa',
    a.candidates+' / '+a.n,a.legacy_n?a.legacy+' / '+a.legacy_n:'—',a.oracle+' / '+a.n,a.interval.map(v=>pc(v,1)).join(' a '),
    pc(a.upper95,1),a.cash+' / '+3*a.n,msCount(a.liquidations)]);
  return dlCard('Calibración reducida e inconclusa',`
    <p><b>${session?'Calibración de esta sesión':'Prueba técnica publicada con la versión'}</b> · ${session?'Se completaron '+msCount(entries.reduce((n,[,a])=>n+a.n,0))+' de hasta '+msCount(s.planned_calibration)+' campañas.':'Esta sesión no completó diagnósticos. Se muestra la evaluación previa de 34 campañas ficticias.'}</p>
    <p>Los mercados ficticios miden falsos positivos en las nulas y detección en las alternativas. Cada campaña evalúa 60 ensayos y tres exteriores. La comparación con ASD-04 usa los casos comunes. El oráculo conoce la deriva del generador.</p>
    ${rows.length?fpTable('Candidaturas completas por escenario',['Escenario','Tipo','ASD-05','ASD-04','Oráculo','Intervalo 95 %','Superior 95 %','Efectivo','Liquidaciones'],rows):'<p>Esta sesión no registra campañas de calibración completas.</p>'}
    <small>Intervalos binomiales exactos por escenario. El límite superior es unilateral. Estos ejercicios no estiman la potencia ni la tasa de falsos candidatos de toda la búsqueda nocturna.</small>`)+
    (local?dlCard('Dónde se pierde la señal localizada',`<p>Se rota de antemano el contrato con deriva. Se cuentan las reglas especializadas en ese contrato, incluidos los cortes que terminan en efectivo. Los motivos de descarte se solapan.</p>
      <div class="fp-pair">${msFacts(local.diagnostics,{proposed:'Propuestas únicas',eligible:'Elegibles',selected:'Elegidas',pruned:'Podadas',liquidations:'Liquidaciones interiores'})}${msFacts(local.rejected)}</div>
      <details><summary>Señales y filtros</summary>${msFacts(local.funnel,msFlowNames)}</details>
      ${fpTable('Candidaturas por contraste sintético',['Campañas','Selección completa','Solo generalistas','Simples','Perfil 1×','Sin penalización'],
        [[local.n,local.candidates,local.arms.generalist,local.arms.simple,local.arms.flat1,local.arms.raw]])}
      <small>Los controles restringen las opciones de las mismas campañas. El oráculo se informa según el neto positivo en base y adverso de los tres cortes.</small>`):'')+
    (s.decision?`<div class="fp-pair">
      ${dlCard('Cobertura por familia',msFacts(stats.families,msFamilies))}
      ${dlCard('Cobertura por especialista',msFacts(stats.assets,{all:'Cinco activos'})+msFacts(stats.steps,{5:'5 min',15:'15 min',60:'1 h',240:'4 h'})+msFacts(stats.sides,alphaSides))}
      ${dlCard('Margen y exposición',msFacts(stats.profiles))}
      ${dlCard('Motivos de rechazo',Object.keys(stats.veto).length?msFacts(stats.veto):'Sin rechazos')}
      </div>`:'')+
    dlCard('Trabajo local',fpFacts([['Tiempo activo',nightClock(s.usage.seconds)],['CPU agregada',nightClock(s.usage.cpu)],['Pico de RAM',alphaSize(s.usage.peak)],
       ['Semilla',s.config.seed],['Propuestas',msCount(stats.proposed)],['Ensayos',msCount(stats.done)],['Podas',msCount(stats.pruned)],
       ['Reglas distintas',msCount(stats.unique)],['Firmas distintas',msCount(stats.signatures)],
       ['Ajustes',msCount(stats.fits)],['Aciertos de caché',msCount(stats.hits)],['Predicciones calculadas',msCount(stats.predictions)],
       ['Simulaciones',msCount(stats.simulations)]])+alphaHash('Huella del resultado',s.result_hash));
}
