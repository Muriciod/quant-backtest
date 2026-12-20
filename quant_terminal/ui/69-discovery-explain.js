/* La API devuelve solo las 24 horas conocidas hasta que se pide el desenlace. */
const fpVeto={context:'El contexto quedó fuera de la especialidad de la regla.',unknown:'No se pudo identificar el contexto.',
  side:'La dirección quedó fuera de la política registrada.',efectivo:'No hubo una regla admisible. Se decidió conservar el capital antes de abrir el período.',
  empate:'El modelo no indicó una dirección.',margen:'Después del costo previsto, ninguna dirección supera el margen mínimo.',
  liquidez:'El volumen fue insuficiente.',riesgo:'El freno de riesgo bloqueó la entrada.',
  ocupada:'El contrato ya tenía una posición.',capacidad:'No había capacidad libre para otra posición.',
  volatilidad:'La volatilidad observada era nula. No se autorizó tamaño.'};
const fpTermsX={log1:'Variación logarítmica de 1 h',log6:'Variación logarítmica de 6 h',abs1:'Variación absoluta de 1 h',
  range:'Rango de la vela',rms24:'Volatilidad de 24 h',volume24:'Volumen relativo',basis:'Distancia a la marca'};
async function fpDecisions(){
  const s=fp.report;
  if(!s.id){
    const examples=Object.fromEntries(Object.entries(s.examples).map(([id,x])=>{
      const asset=x.asset.replace(/USDT$/,'');
      return [id,x.key.startsWith('e')?'Exterior · '+asset:'Interior · '+asset+' '+time(x.signal*1000).slice(0,2)+' h'];
    }));
    fp.example=Object.keys(examples)[0];
    $('#fpPanel').innerHTML=`<div class="between wrap">
      ${choices(examples,fp.example,'fpExample','Ejemplos publicados')}
      <small>Corte 1 · Ejemplos en orden de muestreo</small></div><div class="stack" id="fpDecision"></div>`;
    return fpRead(false);
  }
  const number=fp.inside;
  fp.inside=null;
  if(s.alpha||nightConfig(s.config)) return nightDecisions(s,number);
  const initial=number?'i'+fp.fold+'-'+number:fpWindowKey();
  const available=Object.fromEntries([[fpWindowKey(),'Exterior · '+fpName(fp.w.rule)],
    ...s.grid.map(r=>['i'+fp.fold+'-'+r.number,'Interior · '+fpName(r)])]);
  const names=Object.fromEntries(fp.w.assets.map(k=>[k,k]));
  $('#fpPanel').innerHTML=`<section class="panel dl-card">
    <div class="fp-selectors">
      ${fpField('Ensayo','Key',available,initial)}
      ${fpField('Período','Period',{0:'Primero',1:'Segundo'},0)}
      ${fpField('Contrato','Asset',{'':'Todos',...names},'')}
      ${fpField('Decisión','Kind',{all:'Todas',trade:'Operaciones',cash:'Abstenciones'},'all')}
    </div><div class="row wrap" id="fpPager"></div>
    <small>Solo la elección exterior evalúa el procedimiento. Las operaciones interiores se usaron para comparar reglas.</small></section>
    <div class="stack" id="fpDecision"></div>`;
  for(const field of ['Key','Period','Asset','Kind']) $('#fp'+field).onchange=()=>fpList(0);
  return fpList(0);
}
actions.fpExample=(b,v)=>{
  fp.example=v;
  $$('[data-do=fpExample]').forEach(x=>x.setAttribute('aria-pressed',x===b));
  return fpRead(false);
};
async function fpList(offset,initial){
  dlClear();
  const serial=dl.serial, key=$('#fpKey').value;
  $('#fpPeriod').disabled=key===fpWindowKey()||$('#fpPeriod').options.length===1;
  if($('#fpPeriod').disabled) $('#fpPeriod').value='0';
  fp.query={id:fp.report.id,key,period:Number($('#fpPeriod').value)};
  const pager=$('#fpPager');
  pager.innerHTML=loading('Leyendo decisiones…');
  $('#fpDecision').innerHTML='';
  try{
    const {items,total}=await fpQuery('decisions',{...fp.query,offset,asset:$('#fpAsset').value||null,kind:$('#fpKind').value});
    if(serial!==dl.serial) return;
    if(!items.length){
      pager.innerHTML=note('No hay decisiones con esos filtros. Probá con Todas o con un ensayo interior.','info');
      return;
    }
    const list=Object.fromEntries(items.map(x=>[x.index,`${x.asset} · ${when(x.signal*1000)}`]));
    pager.innerHTML=fpField('Decisión observada','Pick',list,initial??items[0].index)+
      `<div class="row">${ibtn('Anteriores','fpPage','left',`data-value="${offset-40}" ${offset?'':'disabled'}`)}
      <span class="small">${offset+1}–${offset+items.length} de ${num(total,0)}</span>
      ${ibtn('Siguientes','fpPage','right',`data-value="${offset+40}" ${offset+40>=total?'disabled':''}`)}</div>`;
    $('#fpPick').onchange=()=>fpRead(false);
    await fpRead(false);
  }catch(e){
    if(serial===dl.serial) pager.innerHTML=note(esc(e.message),'info','warn');
  }
}
actions.fpPage=(_,v)=>fpList(Number(v));
actions.fpReveal=()=>fpRead(true);
actions.fpHide=()=>fpRead(false);
async function fpRead(reveal){
  dlClear();
  const serial=dl.serial, example=!fp.report.id, host=$('#fpDecision');
  const sample=example?fp.example:$('#fpPick').value;
  host.innerHTML=loading('Leyendo el instante de decisión…');
  delete host.dataset.sample;
  try{
    const d=example?await dlApi('example',{name:sample,reveal}):await fpQuery('decision',{...fp.query,index:Number(sample),reveal});
    if(serial!==dl.serial) return;
    const inside=/^[if]/.test(example?d.key:fp.query.key);
    const label=inside?'Selección interior':'Evaluación exterior';
    const proposal={long:'Propuesta de compra',short:'Propuesta de venta en corto',cash:'Conservar efectivo'}[d.proposed];
    const f=d.estimate_bp;
    const estimate=fpFacts([['Movimiento bruto',fpBp(d.forecast_bp)],['Margen largo',fpBp(d.long_bp)],['Margen corto',fpBp(d.short_bp)],
      ['Mínimo exigido',fpBp(d.threshold)]]);
    const adaptive=fp.report.alpha||nightConfig(fp.report.config);
    const features=adaptive?nightFeatures(d):Object.entries(d.features).map(([k,v])=>[fpTermsX[k],num(v,3)+(k==='volume24'?'×':' pb')]);
    const now=`<small>${label} · ${fpName(d.rule)} · ${when(d.signal*1000)}</small>`;
    const buttons=reveal?btn('Ocultar desenlace','fpHide','left'):btn('Revelar desenlace','fpReveal','arrow','primary','id="fpReveal"');
    const reason=fpVeto[d.veto]||'La entrada se intenta una hora más tarde, sujeta a posición, capacidad y riesgo.';
    host.innerHTML=`<div class="dl-layout">
      ${dlCard(esc(d.asset)+' · Precio en USDT',`${now}<div class="between wrap"><b id="fpQuote"></b><small id="fpPoint"></small></div>
        ${fpChart('fpPrice','Precio negociado')}
        <small>${reveal?'Cierres horarios y aperturas de referencia en los instantes señalados.':'Solo los últimos 24 cierres. El siguiente precio de apertura permitido todavía no se conoce.'}</small>`,buttons)}
      ${dlCard(proposal,`<p>${reason}</p>${d.rule?estimate+`<small>Por ida y vuelta se prevén ${f.fee} pb de comisión, ${f.spread} de spread, ${f.slippage} de deslizamiento y ${f.funding} de financiación. La provisión se reemplaza por los pagos efectivos.</small>`:
        '<p>No se ajustó un modelo para este período. No hay pronóstico ni operación.</p>'}`,tag('Estimación'))}
    </div>
    ${reveal?fpOutcome(d):''}
    ${dlCard('Información disponible al decidir',fpFacts([['Volumen de la vela · USDT',num(Number(d.quote))],...features])+
      (d.rule?`<small>${fp.report.alpha?alphaParams(d.rule):adaptive?nightParams(d.rule):dlParams(d.rule)} · Semilla ${fp.report.config.seed} · Versión ${esc(fp.report.version||'0.28.0')}</small>`:''),tag(label))}`;
    host.dataset.sample=sample;
    const rows=d.chart, marks=[{i:23,text:'Decisión',tone:'teal',level:0}];
    if(reveal){
      const end=adaptive?rows.length-1:d.trade?23+(d.trade.exit-d.signal)/3600:28;
      rows.length=end+1;
      rows[24][1]=Number(d.outcome.entry);
      rows[end][1]=Number(d.trade?.exit_ref??d.outcome.exit);
      marks.push({i:24,text:d.trade?'Entrada':'Inicio',tone:'blue',level:1},{i:end,text:d.trade?'Salida':'Fin',tone:'amber',level:2});
    }
    dl.charts.push(trend($('#fpPrice'),rows,{get:r=>r[1],format:price,axis:r=>time(r[0]*1000),marks,
      onFocus:r=>{$('#fpQuote').textContent=price(r[1]);$('#fpPoint').textContent=when(r[0]*1000);}}));
    if(reveal) $('#fpOutcome').focus();
  }catch(e){
    if(dl.serial===serial) host.innerHTML=note(esc(e.message),'info','warn');
  }
}
function fpOutcome(d){
  const t=d.trade, outcome=d.outcome;
  const detail=t?`<div class="fp-pair">${fpFacts([['Cantidad con signo',signed(Number(t.qty),8)],
    ['Entrada · '+when(t.entry*1000),num(Number(t.entry_fill),8)],['Salida · '+when(t.exit*1000),num(Number(t.exit_fill),8)],
    ['Cierre',esc(t.reason)],['Pagos de financiación',t.payments.length]])}
    ${fpFacts([['Bruto',fpAmounts(t.gross)],['Comisiones',signed(-Number(t.fees))],['Spread',signed(-Number(t.spread))],
      ['Deslizamiento',signed(-Number(t.slippage))],['Financiación',fpAmounts(t.funding)],['Neto',fpAmounts(t.net)]])}</div>`:
    `<p>${fpVeto[d.veto]} El precio de referencia se movió ${fpBp(outcome.movement_bp)} en ${outcome.hours||4} horas. La cuenta no tuvo una operación por esta decisión.</p>`;
  return `<div id="fpOutcome" tabindex="-1">${dlCard(t?'Resultado simulado · '+fpAmounts(t.net)+' USDT':'Sin operación',
    detail+(t&&outcome.hours?nightTrade(d):'')+`<small>Precios de referencia · ${price(Number(outcome.entry))} → ${price(Number(t?.exit_ref??outcome.exit))} USDT. Los precios de ejecución ya incluyen spread y deslizamiento.</small>`,
    tag('Desenlace'))}</div>`;
}

function fpFunding(f){
  const p=f.profile;
  const status={pending:'Objetivo pendiente',breach:'Incumplimiento probado',met:'Cumplimiento hipotético',indeterminate:'Indeterminado por resolución horaria'};
  const text={pending:'El período terminó sin alcanzar todos los requisitos.',met:'El objetivo y los días mínimos se comprobaron al cierre diario.',
    breach:'El valor probado tocó o atravesó el piso '+(f.breach==='total'?'total':'diario')+'.',
    indeterminate:'Las marcas permiten órdenes de eventos incompatibles. No se puede descartar una infracción dentro de la hora.'};
  const setup=fp.report.id?`<div class="fp-selectors">
    ${fpNumber('Objetivo · %','Target',p.target_pct,100)}${fpNumber('Pérdida diaria · %','Daily',p.daily_pct,100)}
    ${fpNumber('Piso total · %','Floor',p.floor_pct,100)}${fpNumber('Días mínimos','Days',p.days,365)}</div>
    <div class="row wrap">${btn('Aplicar al recorrido','fpApply','research','primary','id="fpApply"')}${btn('Restablecer ejemplo','fpDefault','restart','ghost')}</div>`:
    `<p>El informe publicado usa el perfil original. Desde el historial de una campaña local terminada podés aplicar otros límites al mismo recorrido.</p>`;
  $('#fpPanel').innerHTML=`<section class="panel dl-card" id="fpFunding" data-target="${p.target_pct}">
    <div class="between wrap"><h2>${status[f.state]}</h2>${tag('Cuenta hipotética')}</div><p>${text[f.state]}</p>
    <div class="fp-band">${metric('Capital al cierre',num(f.equity),'USDT con posiciones abiertas')}
      ${metric('Falta para el objetivo',num(f.distance),'USDT para +'+p.target_pct+' %')}
      ${metric('Días con ejecución',f.days+' / '+p.days,'Entradas o salidas')}
      ${metric('Margen total',signed(f.total_margin),'USDT hasta el piso')}</div>
    ${fpFacts([['Hora evaluada desde',when(f.at*1000)],['Primer incumplimiento probado',f.breach?esc(f.breach)+' · '+when(f.at*1000):'Ninguno'],
       ['Primera hora ambigua',f.ambiguous?when(f.ambiguous*1000):'Ninguna'],['Margen diario restante',signed(f.daily_margin)+' USDT'],
       ['Piso total sobre 10.000 USDT',p.floor_pct+' %'],['Pérdida diaria sobre capital inicial',p.daily_pct+' %']])}
    ${fp.report.alpha?alphaMargins(f):''}
    <small>Se incluye el resultado flotante y los costos. Tocar un piso ya incumple. El límite diario se resta al capital de las 00 UTC. Frente a una infracción se informan los márgenes del mínimo probado de esa hora. El objetivo se controla al final del día.</small>
  </section>
  ${dlCard('Perfil ilustrativo de una etapa',setup+note('Este diagnóstico no cambia el modelo ni las operaciones. No estima probabilidades, permisos de una firma ni retiros.','shield'))}`;
}
actions.fpDefault=()=>fpFunding(fp.w.funded);
actions.fpApply=b=>pending(b,async()=>{
  const serial=dl.serial, settings={};
  for(const [id,k] of Object.entries({Target:'target_pct',Daily:'daily_pct',Floor:'floor_pct',Days:'days'})){
    const input=$('#fp'+id);
    if(!input.reportValidity()) return;
    settings[k]=input.valueAsNumber;
  }
  const result=await fpQuery('funded',{id:fp.report.id,key:fpWindowKey(),settings});
  if(serial===dl.serial) dlRestore(()=>fpFunding(result));
});
