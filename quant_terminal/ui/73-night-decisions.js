const nightTerms={log1:'Cambio en una vela',log6:'Cambio en seis velas',abs1:'Cambio absoluto',trend:'Tendencia',
  range:'Amplitud de la vela',rms:'Volatilidad',atr:'Rango verdadero medio',slope:'Pendiente de la media',
  deviation:'Distancia a la media',vwap:'Distancia al precio ponderado por volumen',position:'Posición en el rango previo',
  relative:'Volumen relativo',compression:'Compresión del rango',basis:'Divergencia de marca',
  flow:'Desequilibrio comprador',context:'Últimas seis velas completas de 4 h'};
function nightFeatures(d){
  const ratios={relative:'×',compression:'×',position:'',flow:''};
  const items=Object.entries(d.features).map(([k,v])=>[nightTerms[k],num(v,3)+(ratios[k]??' pb')]);
  if(d.rms_limit!=null) items.push(['Tope de volatilidad aprendido',fpBp(d.rms_limit)]);
  return items;
}
function nightTrade({trade:t,outcome:o}){
  return `${fpFacts([['Riesgo inicial presupuestado',num(Number(t.risk_usdt),4)+' USDT'],
    ['Cantidad máxima autorizada',num(Number(t.authorized),8)],['Distancia de riesgo',fpBp(Number(t.distance_bp))],
    ['Stop de referencia',t.stop?price(Number(t.stop)):'Sin barrera'],['Objetivo',t.target?price(Number(t.target)):'Sin barrera'],
    ['Ambas barreras posibles',t.ambiguous?'Sí · prioridad al stop':'No'],['Recorrido favorable · MFE',fpBp(o.mfe_bp)],
    ['Recorrido adverso · MAE',fpBp(o.mae_bp)]])}
    <small>MFE y MAE se miden después, con máximos y mínimos de las horas en posición respecto de la apertura de entrada. No prueban que se pudiera ejecutar a esos precios.</small>
    ${t.payments.length?fpTable('Pagos efectivos',['Fecha UTC','Tasa','Marca','Origen','USDT'],t.payments.map(p=>[
      esc(p.at),pc(Number(p.rate),5),price(Number(p.mark)),p.proxy?'Apertura aproximada':'Pago',signed(Number(p.cash),6)])):''}`;
}

async function nightDecisions(s,inside){
  const candidates=s.rows.filter(r=>r.stage==='internal'&&r.fold===fp.fold);
  const available=Object.fromEntries([[fpWindowKey(),'Exterior · '+(fp.w.rule?'Regla '+fp.w.rule.number:'Efectivo')],
    ...candidates.map(r=>[r.key,'Interior · Regla '+r.rule.number])]);
  const examples=s.samples||[];
  const next=fp.next;
  fp.next=null;
  const key=next?.key||inside||fpWindowKey();
  $('#fpPanel').innerHTML=`<section class="panel dl-card">
    <div class="between wrap"><h2>Reproducción causal</h2>
      <div class="row wrap" id="nightExamples">${s.alpha?'':examples.length?
        examples.map((r,i)=>btn('Caso '+(i+1),'nightExample','clock','',`data-value="${i}"`)).join(''):
        btn('Buscar casos registrados','nightSamples','search','ghost')}</div></div>
    <small>${s.alpha?'Solo se muestran la elección exterior y el interior finalista guardado. Las variables se conocen al cierre. Las velas de cuatro horas requieren cuatro cierres completos.':'Se eligen la primera ganancia, la primera pérdida y la primera abstención disponibles. Se recorre primero el exterior y después los interiores. Los casos se muestran por corte y ensayo sin indicar el resultado.'}</small>
    <div class="fp-selectors">
      ${fpField('Ensayo','Key',available,key)}
      <label class="field">Período<select id="fpPeriod"></select></label>
      ${fpField('Contrato','Asset',Object.fromEntries([['','Todos'],...fp.w.assets.map(k=>[k,k])]),'')}
      ${s.alpha?fpField('Decisiones','Kind',{all:'Todas',trade:'Operaciones',cash:'Abstenciones'},'all'):'<input id="fpKind" type="hidden" value="all">'}
      <div class="night-detail"><small id="nightWindowInfo"></small>${btn('Ver ajuste','nightFit','info','text')}</div>
    </div>
    <div class="row wrap" id="fpPager"></div></section><div class="stack" id="fpDecision"></div>`;
  const setPeriod=(value=0)=>{
    const r=s.rows.find(r=>r.key===$('#fpKey').value);
    const periods=Array.from({length:r.periods},(_,i)=>'Ventana '+(i+1));
    $('#fpPeriod').innerHTML=options(Object.fromEntries(periods.map((v,i)=>[i,v])),value);
    $('#nightWindowInfo').textContent=r.stage==='external'?'Evaluación exterior':'Validación interior';
  };
  setPeriod(next?.period||0);
  $('#fpKey').onchange=()=>{setPeriod();fpList(0);};
  for(const id of ['Period','Asset','Kind']) $('#fp'+id).onchange=()=>fpList(0);
  const from=next?Math.floor(next.index/40)*40:0;
  return fpList(from,next?.index);
}
actions.nightSamples=b=>pending(b,async()=>{
  const serial=dl.serial;
  const values=await nightApi('samples',{id:fp.report.id});
  if(serial!==dl.serial) return;
  fp.report.samples=values.sort((a,b)=>Number(a.key[1])-Number(b.key[1])||a.key.localeCompare(b.key,undefined,{numeric:true})||a.period-b.period||a.index-b.index);
  if(values.length) return actions.nightExample(b,0);
  toast('No hay decisiones en este diario.');
});
actions.nightExample=(_,i)=>{
  fp.next=fp.report.samples[Number(i)];
  fp.fold=Number(fp.next.key[1]);
  return fpPanel();
};
actions.nightFit=b=>pending(b,async()=>{
  const serial=dl.serial;
  const w=await fpQuery('window',fp.query);
  if(serial!==dl.serial) return;
  const f=w.fit,p=w.prediction;
  if(!f){
    dialog('Elección en efectivo','<p>Este período no tuvo una regla elegida ni un ajuste para operar.</p>');
    return;
  }
  const names=w.rule.columns;
  const rows=names.map((name,i)=>[nightTerms[name],num(f.mean?.[i],4),num(f.scale?.[i],4),num(f.weights?.[i],5),num(f.importance?.[i],5)]);
  dialog('Entrenamiento y predicción',`<div class="stack"><p>${fp.report.alpha?alphaParams(w.rule):nightParams(w.rule)}</p>
    ${f.vol_limits?'<p>Cuartiles de volatilidad aprendidos · '+f.vol_limits.map(fpBp).join(' y ')+'</p>':''}
    ${fpFacts([['Filas anteriores disponibles',num(f.samples,0)],['Última salida de entrenamiento','Hora '+num(f.last_exit,0)],
      ['Comienzo de la evaluación','Hora '+num(w.bounds[0],0)],['Predicciones',num(p.observations,0)]])}
    ${f.trained?fpTable('Transformación y ajuste',['Variable','Media','Escala','Peso','Importancia'],rows):
      '<p>La regla opera con valores observados. No se entrenó un estimador.</p>'}
    <small>Horas desde el inicio del panel. Cada ajuste usa solo etiquetas maduras. Un guion indica que el estimador no aporta esa medida. La importancia no prueba causalidad.</small>
    </div>`,'dl-compare',btn('Cerrar','close','','primary'));
});
